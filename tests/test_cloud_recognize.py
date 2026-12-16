"""Verify that alignment cannot erase independently recognized lexical errors."""
import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace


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


def test_empty_asr_persists_raw_evidence_and_fails_cli(monkeypatch, tmp_path):
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                "scripts" / "cloud_recognize.py"))
    recognize = module["recognize"]
    calls = []

    class FakeModel:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, *args, **kwargs):
            calls.append(kwargs)
            return iter([]), None

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=FakeModel))
    monkeypatch.setitem(sys.modules, "whisperx", SimpleNamespace())
    monkeypatch.setitem(recognize.__globals__, "version",
                        lambda name: {"whisperx": "3.7.4", "faster-whisper": "1.2.1"}[name])
    monkeypatch.setitem(recognize.__globals__, "_duration", lambda path: 1.)
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"fixture")
    result = recognize(audio, tmp_path)
    assert result["recognition_status"] == "empty"
    assert result["independent_text"] == ""
    assert result["raw_segments"] == result["word_segments"] == []
    assert calls[0]["vad_filter"] is True
    assert result["audio_sha256"] and not result["publication_approved"]
    output = tmp_path / "failed.json"
    monkeypatch.setattr(sys, "argv", ["cloud_recognize.py", "--audio", str(audio),
                                      "--model", str(tmp_path), "--output", str(output), "--no-vad"])
    assert module["main"]() == 2
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["recognition_status"] == "empty"
    assert saved["vad_filter"] is False
    assert saved["recognition_mode"] == "unprompted"
    assert calls[1]["vad_filter"] is False and calls[1]["hotwords"] is None


def test_alignment_failure_preserves_lexical_evidence_but_fails_cli(monkeypatch, tmp_path):
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                "scripts" / "cloud_recognize.py"))
    recognize = module["recognize"]

    class FakeModel:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, *args, **kwargs):
            segment = SimpleNamespace(start=0., end=1., text="Port Sait", words=[])
            return iter([segment]), None

    def fail_alignment(**kwargs):
        raise RuntimeError("aligner unavailable")

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=FakeModel))
    monkeypatch.setitem(sys.modules, "whisperx", SimpleNamespace(load_align_model=fail_alignment))
    monkeypatch.setitem(recognize.__globals__, "version",
                        lambda name: {"whisperx": "3.7.4", "faster-whisper": "1.2.1"}[name])
    monkeypatch.setitem(recognize.__globals__, "_duration", lambda path: 1.)
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"fixture")
    output = tmp_path / "failed-alignment.json"
    monkeypatch.setattr(sys, "argv", ["cloud_recognize.py", "--audio", str(audio),
                                      "--model", str(tmp_path), "--output", str(output)])
    assert module["main"]() == 3
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["recognition_status"] == "recognized"
    assert saved["alignment_status"] == "failed"
    assert saved["alignment_error_type"] == "RuntimeError"
    assert saved["independent_text"] == "Port Sait"
    assert saved["raw_segments"][0]["text"] == "Port Sait"
    assert [r["word"] for r in saved["word_segments"]] == ["port", "sait"]
    assert all(r["start"] is None and r["end"] is None for r in saved["word_segments"])
    assert not saved["publication_approved"]


def test_relaxed_vad_is_explicit_and_independent(monkeypatch, tmp_path):
    import pytest

    module = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                "scripts" / "cloud_recognize.py"))
    recognize = module["recognize"]
    calls = []

    class FakeModel:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, *args, **kwargs):
            calls.append(kwargs)
            return iter([]), SimpleNamespace(duration_after_vad=0.5)

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=FakeModel))
    monkeypatch.setitem(sys.modules, "whisperx", SimpleNamespace())
    monkeypatch.setitem(recognize.__globals__, "version",
                        lambda name: {"whisperx": "3.7.4", "faster-whisper": "1.2.1"}[name])
    monkeypatch.setitem(recognize.__globals__, "_duration", lambda path: 1.)
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"fixture")
    report = recognize(audio, tmp_path, relaxed_vad=True)
    assert calls[0]["vad_filter"] is True
    assert calls[0]["vad_parameters"] == {"threshold": 0.3}
    assert calls[0]["hotwords"] is None
    assert report["duration_after_vad"] == 0.5
    assert report["vad_parameters"] == {"threshold": 0.3}
    assert report["recognition_status"] == "empty"
    recognize(audio, tmp_path, vad_filter=False, beam_size=8)
    assert calls[1]["beam_size"] == 8
    assert calls[1]["vad_parameters"] is None
    assert calls[1]["vad_filter"] is False
    with pytest.raises(ValueError, match="requires VAD"):
        recognize(audio, tmp_path, vad_filter=False, relaxed_vad=True)
