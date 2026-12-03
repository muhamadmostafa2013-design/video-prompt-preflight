import pytest

from vpp.acoustic_models import collapse_phones, ctc_timing_issues, native_boundary


def test_ctc_collapses_only_consecutive_ids_before_removing_blank():
    vocab = {"<pad>": 0, "a": 1, "n": 2, "<unk>": 3}
    assert collapse_phones([1, 1, 0, 1, 2, 2, 3], vocab, 0) == ["a", "a", "n", "[uncertain:<unk>]"]
    with pytest.raises(ValueError):
        collapse_phones([9], vocab, 0)


def test_ctc_invalid_boundaries_are_not_mutated():
    words = [{"word": "Ein", "start": 1.0, "end": 1.2},
             {"word": "Nomen", "start": 1.1, "end": 1.1},
             {"word": "Verb", "start": 1.1, "end": 1.5}]
    assert {i["code"] for i in ctc_timing_issues(words, 2)} == {
        "invalid_or_out_of_range_interval", "overlapping_boundary"}
    assert words[1]["start"] == words[1]["end"] == 1.1


def test_model_numeric_scalar_conversion_preserves_value():
    class ModelScalar(float):
        pass
    value = ModelScalar(3.582)
    boundary = native_boundary(value)
    assert type(boundary) is float
    assert boundary == value
    assert native_boundary(None) is None
    assert native_boundary(True) is None
    assert native_boundary(float("inf")) is None
    assert native_boundary("3.582") is None


@pytest.mark.parametrize("changed", [False, True])
def test_ctc_binds_evidence_to_audio_before_inference(tmp_path, monkeypatch, changed):
    import hashlib

    from vpp import acoustic_models as am

    source = tmp_path / "synthetic.wav"
    source.write_bytes(b"original synthetic audio marker")
    initial_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    monkeypatch.setattr(am, "_audio", lambda *_: [0] * 16000)
    recognizer = object.__new__(am.LocalGermanCTC)
    recognizer.path = tmp_path / "synthetic-model"

    def inference(*args, **kwargs):
        if changed:
            source.write_bytes(b"changed synthetic audio marker")
        return {"text": "Ein", "chunks": [{"text": "Ein", "timestamp": (0.1, 0.3)}]}

    recognizer.pipe = inference
    if changed:
        with pytest.raises(ValueError, match="Source audio changed"):
            recognizer.transcribe(source)
    else:
        result = recognizer.transcribe(source)
        assert result["audio_sha256"] == initial_hash
        assert result["timing_valid"]
        assert result["publication_approved"] is False


@pytest.mark.parametrize("changed", [False, True])
def test_phoneme_source_binding_with_mock_model(tmp_path, monkeypatch, changed):
    import hashlib
    import sys
    from contextlib import nullcontext
    from types import SimpleNamespace

    from vpp import acoustic_models as am

    audio = tmp_path / "sample.wav"
    audio.write_bytes(b"synthetic source")
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "tokenizer_config.json").write_text(
        '{"tokenizer_class":"Wav2Vec2PhonemeCTCTokenizer"}', encoding="utf-8")
    (model_dir / "vocab.json").write_text('{"<pad>":0,"a":1}', encoding="utf-8")
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(inference_mode=nullcontext))
    monkeypatch.setattr(am, "_audio", lambda *_: [0] * 16000)

    class MockModel:
        config = SimpleNamespace(pad_token_id=0)

        def __call__(self, **kwargs):
            if changed:
                audio.write_bytes(b"changed source")
            return SimpleNamespace(logits=SimpleNamespace(
                argmax=lambda _: [SimpleNamespace(tolist=lambda: [1, 1, 0])]))

    monkeypatch.setattr(am, "_local_model", lambda _: (model_dir, lambda *a, **kw: {}, MockModel()))
    if changed:
        with pytest.raises(ValueError, match="Source audio changed"):
            am.phoneme_evidence(audio, model_dir)
    else:
        report = am.phoneme_evidence(audio, model_dir)
        assert report["audio_sha256"] == hashlib.sha256(b"synthetic source").hexdigest()
        assert report["phones"] == ["a"]
        assert not report["publication_approved"]
