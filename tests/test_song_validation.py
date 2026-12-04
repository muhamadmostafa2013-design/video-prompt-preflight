"""Regression patterns from the first physical song run (no private media)."""
import shutil
import subprocess

import pytest

from vpp.song_validation import inspect_track, vocal_energy


def test_song_timing_fault_patterns():
    rows = [{"word": "eins", "start": 10.6, "end": 11, "score": .84},
            {"word": "zwei", "start": 11.05, "end": 11.93, "score": .34},
            {"word": "drei", "start": 14.9, "end": 18.75, "score": .88},
            {"word": "vier", "start": 19.98, "end": 20.02, "score": .5}]
    report = inspect_track(rows, 20, [(16, 18)], "eins zwei drei vier")
    assert report["decision"] == "blocked"
    assert {r["code"] for r in report["issues"]} == {
        "low_or_invalid_alignment_score", "long_word_review",
        "word_crosses_quiet_stem", "invalid_or_out_of_range_boundary"}
    assert report["wer"] == 0
    assert not report["publication_approved"]


def test_independent_recognition_must_match_reference():
    report = inspect_track([{"word": "falsch", "start": 0, "end": .5}], 1, reference="richtig")
    assert report["decision"] == "blocked"
    assert report["wer"] == 1
    assert inspect_track([{"word": "richtig", "start": 0, "end": .5}], 1,
                         reference="richtig")["decision"] == "review_only"


@pytest.mark.parametrize("start,end", [(0, 0), (-1, 1), (0, float("nan")), (0, 1.001)])
def test_invalid_word_boundaries(start, end):
    result = inspect_track([{"word": "eins", "start": start, "end": end}], 1)
    assert result["decision"] == "blocked"


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg required")
def test_quiet_interval_on_real_decoded_pcm(tmp_path):
    audio = tmp_path / "fixture.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=1", "-af", "adelay=1000", str(audio)], check=True)
    report = vocal_energy(audio)
    assert report["quiet_intervals"][0] == [0, 1]
    assert report["duration_seconds"] == pytest.approx(2)
