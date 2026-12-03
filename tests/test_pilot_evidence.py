import copy
import hashlib
import json

import pytest

from vpp.cli import build_parser
from vpp.pilot_evidence import evaluate_pilot, read_manifest, render_report


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def manifest(count=10, kind="measured"):
    def arm(index, label, provider):
        return {"provider_cents": provider, "compute_cents": 100, "labor_cents": 200,
                "other_cents": 50, "human_seconds": 60 if label == "base" else 30,
                "attempts": 3 if label == "base" else 1, "critical_errors": 0,
                "accepted": True, "independent_review": True,
                "evidence_sha256": digest(f"{index}-{label}")}
    return {"schema_version": 1, "currency": "USD", "evidence_kind": kind,
            "rubric_sha256": digest("shared-rubric"), "pilot_fee_cents": 1000,
            "pairs": [{"task_sha256": digest(str(i)), "baseline": arm(i, "base", 1000),
                       "vpp": arm(i, "vpp", 500)} for i in range(count)]}


def test_paired_economics_includes_all_costs_and_fee():
    result = evaluate_pilot(manifest())
    assert result["decision"] == "reviewable_measurement"
    assert result["baseline"]["total_cents"] == 13500
    assert result["vpp"]["total_cents"] == 8500
    assert result["gross_savings_cents"] == 5000
    assert result["net_savings_cents"] == 4000
    assert result["net_cost_reduction_percent"] == 29.63
    assert result["human_seconds_saved"] == 300
    assert result["generation_attempts_avoided"] == 20
    assert not result["verified_claim"] and not result["publication_approved"]
    assert result["evidence_provenance"] == "declared_not_verified"
    assert "task_sha256" not in json.dumps(result)
    assert "evidence_sha256" not in json.dumps(result)


def test_failed_quality_retained_but_no_savings_claim():
    m = manifest()
    m["pairs"][0]["vpp"].update(accepted=False, critical_errors=1)
    result = evaluate_pilot(m)
    assert result["decision"] == "quality_not_comparable"
    assert result["vpp"]["accepted"] == 9
    assert result["vpp"]["total_cents"] == 8500
    assert result["gross_savings_cents"] is None
    assert result["net_savings_cents"] is None
    assert result["human_seconds_saved"] is None


def test_synthetic_small_sample_and_missing_review():
    assert evaluate_pilot(manifest(2, "synthetic"))["decision"] == "synthetic_demo"
    assert evaluate_pilot(manifest(2))["decision"] == "insufficient_measured_pairs"
    m = manifest()
    m["pairs"][0]["baseline"]["independent_review"] = False
    assert evaluate_pilot(m)["decision"] == "quality_not_comparable"


def test_negative_net_and_zero_denominator():
    m = manifest()
    m["pilot_fee_cents"] = 6000
    assert evaluate_pilot(m)["net_savings_cents"] == -1000
    for pair in m["pairs"]:
        for key in ("provider_cents", "compute_cents", "labor_cents", "other_cents"):
            pair["baseline"][key] = 0
    result = evaluate_pilot(m)
    assert result["decision"] == "zero_baseline_cost"
    assert result["net_cost_reduction_percent"] is None


@pytest.mark.parametrize("field,value", [
    ("provider_cents", -1), ("compute_cents", True), ("labor_cents", float("nan")),
    ("attempts", 1.2), ("accepted", 1), ("evidence_sha256", "invalid"),
    ("critical_errors", 1), ("human_seconds", 1_000_000_001),
])
def test_invalid_metrics_rejected(field, value):
    m = manifest()
    m["pairs"][0]["vpp"][field] = value
    with pytest.raises(ValueError):
        evaluate_pilot(m)


def test_duplicate_tasks_and_evidence_rejected():
    m = manifest()
    m["pairs"][1] = copy.deepcopy(m["pairs"][0])
    with pytest.raises(ValueError, match="Duplicate pilot task"):
        evaluate_pilot(m)
    m = manifest()
    m["pairs"][0]["vpp"]["evidence_sha256"] = m["pairs"][0]["baseline"]["evidence_sha256"]
    with pytest.raises(ValueError, match="Duplicate arm evidence"):
        evaluate_pilot(m)


def test_strict_json(tmp_path):
    path = tmp_path / "input.json"
    path.write_text('{"currency":"USD","currency":"EUR"}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON"):
        read_manifest(path)
    path.write_text('{"x":NaN}', encoding="utf-8")
    with pytest.raises(ValueError, match="Nonfinite"):
        read_manifest(path)
    path.write_bytes(b" " * 1_048_577)
    with pytest.raises(ValueError, match="1 MiB"):
        read_manifest(path)


def test_html_escaped_no_claim_and_no_overwrite(tmp_path, capsys):
    source = tmp_path / "pilot.json"
    source.write_text(json.dumps(manifest(2, "synthetic")), encoding="utf-8")
    target = tmp_path / "report.html"
    args = build_parser().parse_args(["pilot-report", str(source), "--html", str(target)])
    assert args.func(args) == 3
    assert json.loads(capsys.readouterr().out)["decision"] == "synthetic_demo"
    page = target.read_text(encoding="utf-8")
    assert "REVIEW ONLY" in page and "synthetic_demo" in page
    assert "<script" not in page and "default-src" in page
    with pytest.raises(FileExistsError):
        args.func(args)
    result = evaluate_pilot(manifest())
    result["limitations"] = "<script>alert(1)</script>"
    assert "&lt;script&gt;" in render_report(result)
    assert "<script>" not in render_report(result)


@pytest.mark.parametrize("count", [1, 9, 10, 100, 300])
@pytest.mark.parametrize("fee", [0, 1000, 100000])
@pytest.mark.parametrize("cost_pattern", ["mixed", "zero_baseline", "large", "more_expensive"])
def test_economics_matches_independent_integer_oracle(count, fee, cost_pattern):
    from fractions import Fraction

    m = manifest(count, "synthetic")
    m["pilot_fee_cents"] = fee
    fields = ("provider_cents", "compute_cents", "labor_cents", "other_cents")
    for i, pair in enumerate(m["pairs"]):
        for j, field in enumerate(fields):
            a = (i+1)*(j+3)
            b = (count-i)*(j+1)
            if cost_pattern == "zero_baseline":
                a = 0
            elif cost_pattern == "large":
                a, b = 1_000_000_000-i-j, 1_000_000_000-2*i-j
            elif cost_pattern == "more_expensive":
                b = a*3
            pair["baseline"][field] = a
            pair["vpp"][field] = b
    baseline = sum(sum(p["baseline"][k] for k in fields) for p in m["pairs"])
    assisted = sum(sum(p["vpp"][k] for k in fields) for p in m["pairs"])
    net = baseline-assisted-fee
    report = evaluate_pilot(m)
    assert report["baseline"]["total_cents"] == baseline
    assert report["vpp"]["total_cents"] == assisted
    assert report["net_savings_cents"] == net
    percent = round(float(Fraction(100*net, baseline)), 2) if baseline else None
    assert report["net_cost_reduction_percent"] == percent
    assert report["decision"] == "synthetic_demo"
    assert not report["verified_claim"] and not report["publication_approved"]
    m["pairs"].reverse()
    assert evaluate_pilot(m) == report


@pytest.mark.parametrize("arm", ["baseline", "vpp"])
@pytest.mark.parametrize("position", [0, 4, 9])
@pytest.mark.parametrize("fault", ["unreviewed", "rejected", "critical"])
def test_any_unaccepted_or_unreviewed_arm_blocks_all_savings(arm, position, fault):
    m = manifest()
    target = m["pairs"][position][arm]
    if fault == "unreviewed":
        target["independent_review"] = False
    elif fault == "rejected":
        target["accepted"] = False
    else:
        target.update(accepted=False, critical_errors=2)
    report = evaluate_pilot(m)
    assert report["matched_pairs"] == 10
    assert report["decision"] == "quality_not_comparable"
    assert report["baseline"]["total_cents"] == 13500
    assert report["vpp"]["total_cents"] == 8500
    for key in ("gross_savings_cents", "net_savings_cents", "net_cost_reduction_percent",
                "human_seconds_saved", "generation_attempts_avoided"):
        assert report[key] is None
    assert not report["verified_claim"] and not report["publication_approved"]
