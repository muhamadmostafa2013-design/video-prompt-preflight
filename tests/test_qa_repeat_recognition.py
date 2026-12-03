"""Controlled repeat bookkeeping tests; no model downloads."""
import runpy
from pathlib import Path

import pytest


@pytest.fixture
def qa(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root))
    return runpy.run_path(str(root / "scripts" / "qa_repeat_recognition.py"))


def fixture():
    return {"audio_sha256": "a"*64, "vad_enabled": False, "recognition_mode": "unprompted",
            "beam_size": 5, "hotwords": None, "publication_approved": False,
            "independent_text": "Ich lerne",
            "raw_segments": [{"text": "Ich lerne", "words": [{"word": "Ich", "start": 0, "end": .2},
                                                              {"word": "lerne", "start": .2, "end": .5}]}],
            "word_segments": [{"word": "Ich", "start": 0, "end": .2},
                              {"word": "lerne", "start": .2, "end": .5}]}


@pytest.mark.parametrize("field,value", [("audio_sha256", "b"*64), ("vad_enabled", True),
                                        ("recognition_mode", "context_biased"), ("beam_size", 8),
                                        ("hotwords", "Ich"), ("publication_approved", True),
                                        ("independent_text", "Ich lese")])
def test_repeat_rejects_inconsistent_evidence(qa, field, value):
    data = fixture()
    data[field] = value
    with pytest.raises(ValueError):
        qa["measure"](data, "Ich lerne", "a"*64)


def test_repeat_does_not_select_best_or_hide_timing_drift(qa):
    a = qa["measure"](fixture(), "Ich lerne", "a"*64)
    assert qa["summarize"]([a, a, a])["decision"] == "identical_in_three_runs"
    changed = fixture()
    changed["word_segments"][0]["end"] = .18
    b = qa["measure"](changed, "Ich lerne", "a"*64)
    report = qa["summarize"]([a, b, a])
    assert report["decision"] == "variation_observed"
    assert report["equal"]["token_sha256"]
    assert not report["equal"]["aligned_timing_sha256"]
    assert report["max_wer"] == 0
    assert not report["publication_approved"]
    assert qa["summarize"]([a, {"status": "failed"}, a])["decision"] == "incomplete"


def test_repeat_has_only_explicit_pinned_model_choices(qa):
    snapshots = qa["MODEL_SNAPSHOTS"]
    assert set(snapshots) == {"base", "large-v3"}
    assert snapshots["large-v3"] == (
        "Systran/faster-whisper-large-v3", "edaa852ec7e145841d8ffdb056a99866b5f0a478")
