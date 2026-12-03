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


def test_model_scalar_normalization_keeps_real_faults_and_missing_scores():
    from vpp.acoustic_models import normalize_model_words

    class ModelScalar(float):
        pass

    source = [{"word": "eins", "start": ModelScalar(0), "end": ModelScalar(.5), "score": ModelScalar(.8)},
              {"word": "zwei", "start": ModelScalar(.6), "end": ModelScalar(1), "score": ModelScalar(.2)},
              {"word": "drei", "start": ModelScalar(1.1), "end": ModelScalar(1.5)},
              {"word": "vier", "start": ModelScalar(1.6), "end": ModelScalar(2.01), "score": .9}]
    words = normalize_model_words(source)
    assert type(words[0]["start"]) is float
    assert type(source[0]["start"]) is ModelScalar
    assert words[-1]["end"] == 2.01
    result = inspect_track(words, 2, reference="eins zwei drei vier", require_alignment_score=True)
    assert result["decision"] == "blocked"
    assert result["issues"] == [{"index": 2, "code": "low_or_invalid_alignment_score"},
                               {"index": 3, "code": "missing_alignment_score"},
                               {"index": 4, "code": "invalid_or_out_of_range_boundary"}]
    assert not result["publication_approved"]


def test_model_numbers_never_fill_missing_values_or_clip_boundaries():
    from vpp.acoustic_models import normalize_model_words

    rows = normalize_model_words([{"word": "eins", "start": True, "end": float("nan"),
                                   "score": "0.9"},
                                  {"word": "zwei", "start": -0.01, "end": 4.001, "score": .8},
                                  {"word": "drei", "start": 10**400}])
    assert rows[0] == {"word": "eins", "start": None, "end": None, "score": None}
    assert rows[1]["start"] == -.01 and rows[1]["end"] == 4.001
    assert rows[2]["start"] is None and rows[2]["end"] is None


@pytest.mark.parametrize("reference", ["", "   ", "!!!", None, 123])
def test_invalid_reference_does_not_crash_or_authorize_evidence(reference):
    if reference is None:
        # None explicitly means no reference was supplied.
        result = inspect_track([{"word": "eins", "start": 0, "end": .5}], 1)
        assert result["wer"] is None
        assert result["publication_approved"] is False
    else:
        with pytest.raises(ValueError, match="Reference must contain"):
            inspect_track([{"word": "eins", "start": 0, "end": .5}], 1, reference=reference)


def test_energy_rejects_source_replaced_during_decode(tmp_path, monkeypatch):
    from vpp import song_validation as sv

    source = tmp_path / "synthetic.wav"
    source.write_bytes(b"original synthetic audio marker")
    monkeypatch.setattr(sv, "_duration", lambda _: 1.0)

    def decode(*args, **kwargs):
        source.write_bytes(b"changed synthetic audio marker")
        return b"\x00\x00" * 16000

    monkeypatch.setattr(sv, "_run", decode)
    with pytest.raises(ValueError, match="Source audio changed"):
        sv.vocal_energy(source)
