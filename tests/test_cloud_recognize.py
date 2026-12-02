"""Verify that alignment cannot erase independently recognized lexical errors."""
import runpy
from pathlib import Path


def test_cloud_alignment_preserves_independent_text():
    preserve = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                  "scripts" / "cloud_recognize.py"))["preserve_lexical_evidence"]
    rows = [{"word": "Port", "start": 1, "end": 2, "score": .8},
            {"word": "Said", "start": 2, "end": 3, "score": .9}]
    assert preserve("Port Said", rows) == rows
    missing = preserve("In Port Said", rows)
    assert [r["word"] for r in missing] == ["in", "port", "said"]
    assert all(r["start"] is None and r["end"] is None for r in missing)
    changed = preserve("Port Sait", rows)
    assert [r["word"] for r in changed] == ["port", "sait"]
    assert all(r["score"] is None for r in changed)



def test_cloud_alignment_normalizes_model_scalars_and_preserves_invalid_values():
    preserve = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                  "scripts" / "cloud_recognize.py"))["preserve_lexical_evidence"]

    class ModelScalar(float):
        pass

    rows = [{"word": "Suez", "start": ModelScalar(.1), "end": ModelScalar(1.001),
             "score": ModelScalar(float("nan"))}]
    normalized = preserve("Suez", rows)
    assert normalized == [{"word": "Suez", "start": .1, "end": 1.001, "score": None}]
    assert type(normalized[0]["start"]) is float
    assert type(rows[0]["start"]) is ModelScalar
