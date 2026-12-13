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


def test_atomic_json_never_leaves_partial_evidence(tmp_path):
    write = runpy.run_path(str(ROOT / "scripts" / "song_focus.py"))["write"]
    target = tmp_path / "evidence.json"
    with pytest.raises(TypeError):
        write(target, {"valid": True, "invalid": object()})
    assert not target.exists()
    assert list(tmp_path.iterdir()) == []
    write(target, {"original": 1})
    with pytest.raises(FileExistsError):
        write(target, {"original": 2})
    assert json.loads(target.read_text(encoding="utf-8")) == {"original": 1}
    with pytest.raises(ValueError):
        write(target, {"invalid": float("nan")}, replace=True)
    assert json.loads(target.read_text(encoding="utf-8")) == {"original": 1}
    write(target, {"replaced": 2}, replace=True)
    assert json.loads(target.read_text(encoding="utf-8")) == {"replaced": 2}
    assert list(tmp_path.iterdir()) == [target]


def test_backend_numpy_scalar_types_survive_full_chunk_report(tmp_path):
    from types import SimpleNamespace

    np = pytest.importorskip("numpy")
    module = runpy.run_path(str(ROOT / "scripts" / "song_focus.py"))

    class FakeModel:
        def transcribe(self, signal, **kwargs):
            word = SimpleNamespace(word=" ja", start=np.float32(.5), end=np.float64(1.5),
                                   probability=np.float32(.8))
            segment = SimpleNamespace(start=np.float64(0), end=np.float32(2),
                                      text="ja", words=[word])
            assert kwargs["vad_filter"] is False and kwargs["hotwords"] is None
            return iter([segment]), None

    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"fixture")
    signal = np.zeros(21 * 16000, dtype=np.float32)
    data = module["recognize"](FakeModel(), signal, audio, "focus_original_chunked")
    rows = [row for chunk in data["chunks"] for row in chunk["words"]]
    assert rows and all(type(row["selected"]) is bool for row in rows)
    assert all(type(row["start"]) is float for row in rows)
    assert all(type(row["asr_probability"]) is float for row in rows)
    target = tmp_path / "evidence.json"
    module["write"](target, data)
    assert json.loads(target.read_text(encoding="utf-8")) == data


@pytest.mark.parametrize(("profile", "beam", "context", "timestamps"), [
    ("focus_original", 5, False, True),
    ("focus_original_beam8", 8, False, True),
    ("focus_original_context", 5, True, True),
    ("focus_original_lexical_only", 5, False, False),
])
def test_decode_profiles_use_fixed_reference_blind_options(tmp_path, profile, beam, context, timestamps):
    from types import SimpleNamespace

    module = runpy.run_path(str(ROOT / "scripts" / "song_focus.py"))
    class FakeModel:
        def transcribe(self, signal, **kwargs):
            assert kwargs == {"language": "de", "task": "transcribe", "vad_filter": False,
                              "hotwords": None, "beam_size": beam,
                              "condition_on_previous_text": context, "word_timestamps": timestamps}
            return iter([SimpleNamespace(start=0, end=1, text="ja", words=[])]), None

    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"fixture")
    data = module["recognize"](FakeModel(), [0]*16000, audio, profile)
    assert data["beam_size"] == beam
    assert data["condition_on_previous_text"] is context
    assert data["word_timestamps"] is timestamps
    assert data["independent_text"] == "ja"
    assert data["alignment_status"] == "not_performed"


def test_decoder_replay_rejects_changed_settings_and_text(tmp_path):
    evaluate = runpy.run_path(str(ROOT / "scripts" / "eval_song_artifact.py"))["evaluate"]
    ref = tmp_path / "lyrics.txt"
    ref.write_text("ja", encoding="utf-8")
    archive = tmp_path / "report.zip"
    summary = {"reference": "ja", "stages": {
        "fixture": {"status": "completed", "evidence": {"original_sha256": "a"*64, "sha256": "b"*64}}}}
    data = {"profile": "focus_original_lexical_only", "recognition_mode": "unprompted",
            "independent_text": "ja", "audio_sha256": "b"*64, "vad_filter": False,
            "beam_size": 5, "alignment_status": "not_performed", "chunk_profile": None,
            "condition_on_previous_text": False, "word_timestamps": False,
            "raw_segments": [{"text": "ja"}]}

    def replay(**changes):
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("song-results/cloud-summary.json", json.dumps(summary))
            z.writestr("song-results/whisperx-focus-original-lexical-only/speech-mix.json",
                       json.dumps({**data, **changes}))
        return evaluate(archive, ref, "a"*64)

    assert replay()["tracks"]["focus_original_lexical_only"]["wer"] == 0
    with pytest.raises(ValueError, match="timestamp setting"):
        replay(word_timestamps=True)
    with pytest.raises(ValueError, match="Raw lexical"):
        replay(independent_text="nein")


@pytest.mark.parametrize(("expected", "heard", "counts"), [
    (["a", "b", "c"], ["a", "x", "c"], {"substitution": 1, "deletion": 0, "insertion": 0}),
    (["a", "b"], ["a"], {"substitution": 0, "deletion": 1, "insertion": 0}),
    (["a"], ["a", "b"], {"substitution": 0, "deletion": 0, "insertion": 1}),
    (["a", "a"], [], {"substitution": 0, "deletion": 2, "insertion": 0}),
])
def test_independent_edit_breakdown(expected, heard, counts):
    module = runpy.run_path(str(ROOT / "scripts" / "eval_song_artifact.py"))
    breakdown = module["edit_breakdown"](expected, heard)
    assert breakdown["counts"] == counts
    assert len(breakdown["operations"]) == module["edits"](expected, heard)


def test_channel_replay_rejects_swapped_provenance_and_precision(tmp_path):
    evaluate = runpy.run_path(str(ROOT / "scripts" / "eval_song_artifact.py"))["evaluate"]
    ref = tmp_path / "lyrics.txt"
    ref.write_text("ja", encoding="utf-8")
    archive = tmp_path / "report.zip"
    summary = {"reference": "ja", "stages": {
        "fixture": {"status": "completed", "evidence": {"original_sha256": "a"*64, "sha256": "b"*64}},
        "focus_left_input": {"status": "completed", "evidence": {
            "sha256": "c"*64, "input_sha256": "b"*64, "channel": 0}}}}
    data = {"profile": "focus_left", "recognition_mode": "unprompted",
            "independent_text": "ja", "audio_sha256": "c"*64, "vad_filter": False,
            "beam_size": 5, "alignment_status": "not_performed", "chunk_profile": None,
            "condition_on_previous_text": False, "word_timestamps": True,
            "compute_type": "int8", "raw_segments": [{"text": "ja"}]}

    def replay(**changes):
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("song-results/cloud-summary.json", json.dumps(summary))
            z.writestr("song-results/whisperx-focus-left/left-mix.json", json.dumps({**data, **changes}))
        return evaluate(archive, ref, "a"*64)

    assert replay()["tracks"]["focus_left"]["wer"] == 0
    with pytest.raises(ValueError, match="Compute precision"):
        replay(compute_type="float32")
    summary["stages"]["focus_left_input"]["evidence"]["channel"] = 1
    with pytest.raises(ValueError, match="Channel provenance"):
        replay()


@pytest.mark.parametrize(("base", "first", "second", "expected"), [
    ("a x c", "a b c", "a b c", "a b c"),
    ("a x c", "a b c", "a d c", "a x c"),
    ("a extra b", "a b", "a b", "a b"),
    ("a b", "a new b", "a b", "a b"),
    ("a a b", "a a b", "a a b", "a a b"),
    ("a b", "a new b", "a new b", "a new b"),
])
def test_conservative_consensus(base, first, second, expected):
    from vpp.song_consensus import agree

    assert agree(base, first, second)["text"] == expected


def test_consensus_requires_nonempty_hypotheses():
    from vpp.song_consensus import agree

    with pytest.raises(ValueError, match="nonempty"):
        agree("a", "", "a")
