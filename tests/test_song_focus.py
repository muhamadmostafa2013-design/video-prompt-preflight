"""Deterministic tests of window ownership and independent focus evidence."""
import json
import runpy
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_fixed_window_ownership_and_repeated_words():
    module = runpy.run_path(str(ROOT / "scripts" / "song_focus.py"))
    windows, own = module["windows"], module["own_words"]
    assert list(windows(41)) == [(0, 22, 0, 20), (18, 41, 20, 40), (38, 41, 40, 41)]
    first = own([{"word": "ja", "start": 19., "end": 20.},
                 {"word": "ja", "start": 19.9, "end": 20.1}], 0, 0, 20, 22)
    second = own([{"word": "ja", "start": 1., "end": 2.},
                  {"word": "ja", "start": 1.9, "end": 2.1}], 18, 20, 40, 23)
    assert [w["selected"] for w in first] == [True, False]
    assert [w["selected"] for w in second] == [False, True]
    assert [w["word"] for w in first + second if w["selected"]] == ["ja", "ja"]
    with pytest.raises(ValueError, match="Invalid local"):
        own([{"word": "ja", "start": 2, "end": 1}], 0, 0, 20, 22)


def test_focus_replay_validates_ownership_and_filtered_hash(tmp_path):
    evaluate = runpy.run_path(str(ROOT / "scripts" / "eval_song_artifact.py"))["evaluate"]
    ref = tmp_path / "lyrics.txt"
    ref.write_text("ja ja", encoding="utf-8")
    archive = tmp_path / "report.zip"
    summary = {"reference": "ja ja", "stages": {
        "fixture": {"status": "completed", "evidence": {"original_sha256": "a"*64, "sha256": "b"*64}},
        "preprocess": {"status": "completed", "evidence": {"sha256": "c"*64}}}}

    def write(selected=True, digest="c"*64):
        data = {"profile": "focus_filtered_chunked", "recognition_mode": "unprompted",
                "independent_text": "ja ja", "audio_sha256": digest, "vad_filter": False,
                "beam_size": 5, "alignment_status": "not_performed",
                "chunk_profile": {"core_seconds": 20, "context_seconds": 2},
                "chunks": [{"core_start": 0, "core_end": 20, "words": [
                    {"word": "ja", "start": 1, "end": 2, "selected": selected},
                    {"word": "ja", "start": 3, "end": 4, "selected": True}]}]}
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("song-results/cloud-summary.json", json.dumps(summary))
            z.writestr("song-results/whisperx-focus-filtered-chunked/filtered-mix.json", json.dumps(data))

    write()
    assert evaluate(archive, ref, "a"*64)["tracks"]["focus_filtered_chunked"]["wer"] == 0
    write(False)
    with pytest.raises(ValueError, match="Chunk ownership"):
        evaluate(archive, ref, "a"*64)
    write(digest="b"*64)
    with pytest.raises(ValueError, match="audio hash"):
        evaluate(archive, ref, "a"*64)
