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


def test_pause_partition_reproduces_observed_long_gap_without_changing_words():
    split = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                               "scripts" / "cloud_recognize.py"))["split_pause_segments"]
    segment = {"start": 23.82, "end": 46.68, "text": " In Suez.",
               "words": [{"word": " In", "start": 23.82, "end": 24.5},
                         {"word": " Suez.", "start": 42.0, "end": 46.68}]}
    # Use a realistic short second word with the original segment end retained.
    segment["words"][1]["end"] = 42.5
    result, cuts = split([segment], 61.805714)
    assert result == [{"start": 23.82, "end": 24.5, "text": " In"},
                      {"start": 42.0, "end": 46.68, "text": " Suez."}]
    assert cuts == [{"segment_index": 1, "left_end": 24.5, "right_start": 42.0,
                     "gap_seconds": 17.5}]
    assert segment["end"] == 46.68
    assert "".join(row["text"] for row in result) == segment["text"]


def test_pause_partition_leaves_invalid_or_short_gap_inputs_unchanged():
    split = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                               "scripts" / "cloud_recognize.py"))["split_pause_segments"]
    for text, word, start, end in [
        (" A B", " B", 1.6, 1.8),  # gap less than 1.5s
        (" A C", " B", 4, 4.5),  # lexical inconsistency
        (" A B", " B", None, 4.5),  # missing boundary
        (" A B", " B", .1, 4.5),  # overlap
        (" A B", " B", 4, 5.1),  # outside segment
        (" A B", " B", True, 4.5),  # not a real timestamp
    ]:
        original = {"start": 0, "end": 5, "text": text}
        raw = {**original, "words": [{"word": " A", "start": 0, "end": .5},
                                     {"word": word, "start": start, "end": end}]}
        assert split([raw], 5) == ([original], [])
