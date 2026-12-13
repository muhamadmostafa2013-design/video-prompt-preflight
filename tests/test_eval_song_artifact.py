"""Independent evaluator replay contract; no model inference."""
import json
import runpy
import zipfile
from pathlib import Path

import pytest


def test_replay_recalculates_raw_word_errors(tmp_path):
    evaluate = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                  "scripts" / "eval_song_artifact.py"))["evaluate"]
    ref = tmp_path / "lyrics.txt"
    ref.write_text("In Port Said", encoding="utf-8")
    archive = tmp_path / "report.zip"
    sha = "a"*64
    summary = {"reference": "In Port Said", "stages": {
        "fixture": {"status": "completed", "evidence": {"original_sha256": sha, "sha256": "b"*64}},
        "demucs": {"status": "completed", "evidence": {"vocals_sha256": "c"*64}},
        "whisper_original": {"status": "failed", "error_type": "ValueError",
                             "error": "Empty independent ASR result."}}}
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("song-results/cloud-summary.json", json.dumps(summary))
        z.writestr("song-results/whisperx-vocals/vocals.json", json.dumps({
            "recognition_mode": "unprompted", "independent_text": "Im Port Said",
            "audio_sha256": "c"*64,
            "word_segments": [{"word": "In"}, {"word": "Port"}, {"word": "Said"}]}))
    result = evaluate(archive, ref, sha)
    assert result["tracks"]["free_vocals"]["word_errors"] == 1
    assert result["tracks"]["free_original"]["status"] == "missing"
    assert result["first_failure"]["stage"] == "whisper_original"
    assert not result["publication_approved"]
    with pytest.raises(ValueError, match="hash mismatch"):
        evaluate(archive, ref, "b"*64)


def test_replay_keeps_failed_vad_and_no_vad_conditions_separate(tmp_path):
    evaluate = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                  "scripts" / "eval_song_artifact.py"))["evaluate"]
    ref = tmp_path / "lyrics.txt"
    ref.write_text("In Port Said", encoding="utf-8")
    archive = tmp_path / "report.zip"
    sha = "a" * 64
    summary = {"reference": "In Port Said", "stages": {
        "fixture": {"status": "completed", "evidence": {"original_sha256": sha, "sha256": "b"*64}},
        "whisper_original": {"status": "failed", "error_type": "ValueError",
                             "error": "Empty independent ASR result."}}}

    def write(vad, track_hash="b" * 64):
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("song-results/cloud-summary.json", json.dumps(summary))
            z.writestr("song-results/whisperx-original/speech-mix.json", json.dumps({
                "recognition_mode": "unprompted", "independent_text": "",
                "audio_sha256": track_hash,
                "vad_filter": True, "recognition_status": "empty"}))
            z.writestr("song-results/whisperx-original-no-vad/speech-mix.json", json.dumps({
                "recognition_mode": "unprompted", "independent_text": "Port Sait",
                "audio_sha256": "b" * 64, "alignment_status": "failed",
                "vad_filter": vad, "recognition_status": "recognized"}))

    write(False)
    result = evaluate(archive, ref, sha)
    assert result["tracks"]["free_original"]["status"] == "empty_recognition"
    assert result["tracks"]["free_original"]["wer"] == 1
    assert not result["tracks"]["free_original"]["target_met"]
    assert result["tracks"]["free_original_no_vad"]["word_errors"] == 2
    assert result["tracks"]["free_original_no_vad"]["alignment_status"] == "failed"
    assert result["first_failure"]["stage"] == "whisper_original"
    assert not result["publication_approved"]
    write(True)
    with pytest.raises(ValueError, match="VAD condition mismatch"):
        evaluate(archive, ref, sha)
    write(False, track_hash="d" * 64)
    with pytest.raises(ValueError, match="Recognition audio hash mismatch"):
        evaluate(archive, ref, sha)
