"""QA cohort selection and non-cherry-picked WER regression; no downloads."""
import runpy
from pathlib import Path

import pytest


@pytest.fixture
def qa(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root))
    return runpy.run_path(str(root / "scripts" / "qa_fleurs.py"))


def row(i):
    return {"id": i, "audio": {"bytes": b"test" + bytes([i])}, "transcription": "ich lerne"}


def test_fixed_distinct_cohort_and_no_replacement(qa):
    rows = [row(0), row(0), *[row(i) for i in range(1, 13)]]
    chosen = qa["select_rows"](rows)
    assert len(chosen) == 10
    assert [r[1] for r in chosen] == [row(i)["audio"]["bytes"] for i in range(10)]
    assert len({r[2]["sentence_id_sha256"] for r in chosen}) == 10
    rows[3]["audio"]["bytes"] = None
    with pytest.raises(ValueError, match="do not replace"):
        qa["select_rows"](rows)


def test_incomplete_cohort_rejected(qa):
    with pytest.raises(ValueError, match="Incomplete fixed cohort"):
        qa["select_rows"]([row(i) for i in range(9)])


@pytest.mark.parametrize("errors,expected", [(0, True), (1, True), (2, False)])
def test_micro_wer_uses_every_reference_word(qa, errors, expected):
    rows = [{"status": "measured", "reference_words": 2, "word_errors": errors if i == 0 else 0,
             "wall_seconds": 1, "cpu_seconds": 2} for i in range(10)]
    result = qa["summarize"](rows)
    assert result["micro_wer"] == errors/20
    assert result["target_met"] == expected
    assert result["measured_wall_seconds"] == 10
    assert not result["publication_approved"]
    assert not result["financial_claim_verified"]


def test_failed_sample_blocks_aggregate_claim(qa):
    rows = [{"status": "measured", "reference_words": 2, "word_errors": 0,
             "wall_seconds": 1, "cpu_seconds": 2} for _ in range(10)]
    rows[0]["status"] = "failed"
    result = qa["summarize"](rows)
    assert result["status"] == "incomplete"
    assert result["measured_samples"] == 9
    assert result["micro_wer"] is None
    assert not result["target_met"]
