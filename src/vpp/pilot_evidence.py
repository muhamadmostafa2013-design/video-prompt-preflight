"""Local paired pilot evidence: descriptive economics, never a certified claim."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

MAX_MANIFEST_BYTES = 1_048_576
MIN_MEASURED_PAIRS = 10
COST_FIELDS = ("provider_cents", "compute_cents", "labor_cents", "other_cents")
COUNT_FIELDS = ("human_seconds", "attempts", "critical_errors")
ARM_FIELDS = {*COST_FIELDS, *COUNT_FIELDS, "accepted", "independent_review", "evidence_sha256"}


def _fields(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError("Unexpected or missing pilot manifest fields.")


def _integer(value, limit=1_000_000_000):
    if type(value) is not int or not 0 <= value <= limit:
        raise ValueError("Pilot metrics must be bounded nonnegative integers.")
    return value


def _hash(value):
    if not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ValueError("Expected a lowercase SHA-256 evidence identifier.")
    return value


def _arm(value, seen):
    _fields(value, ARM_FIELDS)
    for field in (*COST_FIELDS, *COUNT_FIELDS):
        _integer(value[field])
    for field in ("accepted", "independent_review"):
        if type(value[field]) is not bool:
            raise ValueError("Review decisions must be explicit booleans.")
    if value["accepted"] and value["critical_errors"]:
        raise ValueError("Accepted output cannot contain declared critical errors.")
    fingerprint = _hash(value["evidence_sha256"])
    if fingerprint in seen:
        raise ValueError("Duplicate arm evidence identifier.")
    seen.add(fingerprint)
    return value


def _totals(arms):
    result = {key: sum(a[key] for a in arms) for key in (*COST_FIELDS, *COUNT_FIELDS)}
    result["total_cents"] = sum(result[key] for key in COST_FIELDS)
    result["accepted"] = sum(a["accepted"] for a in arms)
    result["independently_reviewed"] = sum(a["independent_review"] for a in arms)
    return result


def evaluate_pilot(manifest):
    """Compare the same declared tasks under two workflows, including failures."""
    _fields(manifest, {"schema_version", "currency", "evidence_kind",
                       "rubric_sha256", "pilot_fee_cents", "pairs"})
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ValueError("Unsupported pilot schema.")
    currency = manifest["currency"]
    if not isinstance(currency, str) or re.fullmatch(r"[A-Z]{3}", currency) is None:
        raise ValueError("Use one three-letter currency code for every amount.")
    kind = manifest["evidence_kind"]
    if kind not in ("synthetic", "measured"):
        raise ValueError("Label evidence as synthetic or measured.")
    _hash(manifest["rubric_sha256"])
    fee = _integer(manifest["pilot_fee_cents"])
    pairs = manifest["pairs"]
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 300:
        raise ValueError("Provide 1..300 matched tasks, including failed tasks.")
    tasks, evidence = set(), set()
    baseline, assisted = [], []
    for pair in pairs:
        _fields(pair, {"task_sha256", "baseline", "vpp"})
        task = _hash(pair["task_sha256"])
        if task in tasks:
            raise ValueError("Duplicate pilot task.")
        tasks.add(task)
        baseline.append(_arm(pair["baseline"], evidence))
        assisted.append(_arm(pair["vpp"], evidence))

    count = len(pairs)
    a, b = _totals(baseline), _totals(assisted)
    comparable = all(
        arm["accepted"] and arm["independent_review"] and not arm["critical_errors"]
        for arm in baseline + assisted
    )
    if not comparable:
        decision = "quality_not_comparable"
    elif kind == "synthetic":
        decision = "synthetic_demo"
    elif count < MIN_MEASURED_PAIRS:
        decision = "insufficient_measured_pairs"
    elif a["total_cents"] == 0:
        decision = "zero_baseline_cost"
    else:
        decision = "reviewable_measurement"
    savings = a["total_cents"] - b["total_cents"] if comparable else None
    net = savings - fee if savings is not None else None
    return {
        "schema_version": 1,
        "decision": decision,
        "evidence_kind": kind,
        "currency": currency,
        "matched_pairs": count,
        "minimum_measured_pairs": MIN_MEASURED_PAIRS,
        "declared_comparable_quality": comparable,
        "baseline": a,
        "vpp": b,
        "pilot_fee_cents": fee,
        "gross_savings_cents": savings,
        "net_savings_cents": net,
        "net_cost_reduction_percent": (
            round(100 * net / a["total_cents"], 2)
            if net is not None and a["total_cents"] else None
        ),
        "human_seconds_saved": a["human_seconds"] - b["human_seconds"] if comparable else None,
        "generation_attempts_avoided": a["attempts"] - b["attempts"] if comparable else None,
        "evidence_provenance": "declared_not_verified",
        "verified_claim": False,
        "publication_approved": False,
        "limitations": (
            "Task identity, shared rubric, source rights, invoices, time logs and independent "
            "review are operator declarations. Hashes identify evidence; they do not verify it. "
            "No extrapolation, guaranteed savings, pronunciation certification or release approval."
        ),
    }


def _unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON field.")
        result[key] = value
    return result


def _invalid_constant(_value):
    raise ValueError("Nonfinite JSON values are not permitted.")


def read_manifest(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(data) > MAX_MANIFEST_BYTES:
        raise ValueError("Pilot manifest exceeds 1 MiB.")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique_object,
                      parse_constant=_invalid_constant)


def render_report(report):
    """Standalone offline review document; all interpolated values escaped."""
    esc = lambda value: html.escape(str(value), quote=True)  # noqa: E731
    currency = report["currency"]

    def money(value):
        return "Not comparable" if value is None else f"{value / 100:,.2f} {currency}"

    rows = []
    for label, key in (
        ("Provider cost", "provider_cents"), ("Local/cloud compute", "compute_cents"),
        ("Human labor cost", "labor_cents"), ("Other workflow cost", "other_cents"),
        ("Total workflow cost", "total_cents"), ("Human time (seconds)", "human_seconds"),
        ("Generation attempts", "attempts"), ("Accepted tasks", "accepted"),
        ("Independently reviewed tasks", "independently_reviewed"),
        ("Critical errors", "critical_errors"),
    ):
        values = [report[arm][key] for arm in ("baseline", "vpp")]
        if key.endswith("_cents"):
            values = [money(v) for v in values]
        rows.append(f"<tr><th>{esc(label)}</th><td>{esc(values[0])}</td><td>{esc(values[1])}</td></tr>")
    percent = report["net_cost_reduction_percent"]
    percent_label = "Unavailable" if percent is None else f"{percent:.2f}%"
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        'style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
        '<title>VPP Pilot Evidence</title><style>'
        'body{font:16px system-ui;color:#172033;background:#f7f8fb;margin:0;padding:24px}'
        'main{max-width:850px;margin:auto}h1{margin-bottom:6px}p{line-height:1.5}'
        'section{background:#fff;border:1px solid #d8deea;padding:18px;margin:16px 0;border-radius:10px}'
        'table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:8px;'
        'border-bottom:1px solid #d8deea;text-align:left;overflow-wrap:anywhere}'
        '.notice{font-weight:700;color:#8c470d}</style></head><body><main>'
        '<h1>VPP Studio | Pilot evidence</h1>'
        '<p class="notice">REVIEW ONLY — operator-declared evidence, not a verified commercial claim.</p>'
        f'<p>Decision: {esc(report["decision"])} · Evidence: {esc(report["evidence_kind"])} · '
        f'Matched tasks: {esc(report["matched_pairs"])}</p>'
        '<section><h2>Workflow comparison</h2><table><thead><tr><th>Metric</th>'
        '<th>Baseline</th><th>With VPP</th></tr></thead><tbody>'
        + "".join(rows) + '</tbody></table></section>'
        '<section><h2>Economics for review</h2>'
        f'<p>Additional pilot fee: {esc(money(report["pilot_fee_cents"]))}</p>'
        f'<p>Gross difference: {esc(money(report["gross_savings_cents"]))}</p>'
        f'<p><strong>Net difference: {esc(money(report["net_savings_cents"]))}</strong></p>'
        f'<p>Net cost reduction: {esc(percent_label)}</p></section>'
        f'<p>{esc(report["limitations"])}</p></main></body></html>'
    )


def _command(args):
    result = evaluate_pilot(read_manifest(args.manifest))
    if args.html:
        with Path(args.html).open("x", encoding="utf-8") as stream:
            stream.write(render_report(result))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 2 if result["decision"] == "quality_not_comparable" else 3


def register(sub):
    parser = sub.add_parser("pilot-report", help="Compare local paired pilot costs and declared quality")
    parser.add_argument("manifest", help="Local matched-task JSON manifest; do not commit customer data")
    parser.add_argument("--html", help="Create a new standalone review-only HTML report")
    parser.set_defaults(func=_command)
