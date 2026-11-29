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
