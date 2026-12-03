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
        "fixture": {"status": "completed", "evidence": {"original_sha256": sha}},
        "whisper_original": {"status": "failed", "error_type": "ValueError",
                             "error": "Empty independent ASR result."}}}
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("song-results/cloud-summary.json", json.dumps(summary))
        z.writestr("song-results/whisperx-vocals/vocals.json", json.dumps({
            "recognition_mode": "unprompted", "independent_text": "Im Port Said",
            "word_segments": [{"word": "In"}, {"word": "Port"}, {"word": "Said"}]}))
    result = evaluate(archive, ref, sha)
    assert result["tracks"]["free_vocals"]["word_errors"] == 1
    assert result["tracks"]["free_original"]["status"] == "missing"
    assert result["first_failure"]["stage"] == "whisper_original"
    assert not result["publication_approved"]
    with pytest.raises(ValueError, match="hash mismatch"):
        evaluate(archive, ref, "b"*64)


@pytest.mark.parametrize("fault", ["none", "wrong_vad", "wrong_hash", "wrong_duration",
                                    "missing_stage", "missing_vad", "duplicate_member"])
def test_vad_replay_validates_source_and_keeps_ablation_separate(tmp_path, fault):
    evaluate = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                  "scripts" / "eval_song_artifact.py"))["evaluate"]
    ref = tmp_path / "lyrics.txt"
    ref.write_text("In Port Said", encoding="utf-8")
    archive = tmp_path / "report.zip"
    sha, mix, stem = "a"*64, "b"*64, "c"*64
    summary = {"reference": "In Port Said", "stages": {
        "fixture": {"status": "completed", "evidence": {"original_sha256": sha,
                    "sha256": mix, "duration_seconds": 4}},
        "demucs": {"status": "completed", "evidence": {"vocals_sha256": stem}},
        "whisper_original": {"status": "failed", "error_type": "ValueError"},
        "vad_disabled_original": {"status": "completed"}}}
    data = {"recognition_mode": "unprompted", "independent_text": "Im Port Said",
            "audio_sha256": mix, "vad_enabled": False, "source_duration_seconds": 4}
    if fault == "wrong_vad":
        data["vad_enabled"] = True
    elif fault == "wrong_hash":
        data["audio_sha256"] = stem
    elif fault == "wrong_duration":
        data["source_duration_seconds"] = 5
    elif fault == "missing_stage":
        summary["stages"]["vad_disabled_original"]["status"] = "failed"
    elif fault == "missing_vad":
        del data["vad_enabled"]
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("song-results/cloud-summary.json", json.dumps(summary))
        member = "song-results/whisperx-original-no-vad/speech-mix.json"
        z.writestr(member, json.dumps(data))
        if fault == "duplicate_member":
            with pytest.warns(UserWarning, match="Duplicate name"):
                z.writestr(member, json.dumps(data))
    if fault != "none":
        with pytest.raises(ValueError):
            evaluate(archive, ref, sha)
        return
    result = evaluate(archive, ref, sha)
    assert result["tracks"]["free_original"]["status"] == "missing"
    assert result["tracks"]["free_original"]["producer_status"] == "failed"
    assert result["tracks"]["no_vad_original"]["word_errors"] == 1
    assert result["tracks"]["no_vad_original"]["source_binding"] == "manifest_consistent"
    assert result["first_failure"]["stage"] == "whisper_original"
    assert not result["publication_approved"]
