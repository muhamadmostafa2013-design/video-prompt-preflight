import sys
from types import SimpleNamespace

import pytest

from vpp import reference_alignment
from vpp.song_alignment import _hash


def test_reference_alignment_normalizes_model_scalars_without_approving(tmp_path, monkeypatch):
    class ModelScalar(float):
        pass

    audio, lyrics = tmp_path / "fixture.wav", tmp_path / "lyrics.txt"
    audio.write_bytes(b"fixture")
    lyrics.write_text("eins zwei drei", encoding="utf-8")
    rows = [{"word": "eins", "start": ModelScalar(0), "end": ModelScalar(.5), "score": ModelScalar(.8)},
            {"word": "zwei", "start": ModelScalar(.6), "end": ModelScalar(1), "score": ModelScalar(.2)},
            {"word": "drei", "start": ModelScalar(1.1), "end": ModelScalar(2.01), "score": .8}]
    fake = SimpleNamespace(load_audio=lambda path: [],
                           load_align_model=lambda **kw: (None, {}),
                           align=lambda *args, **kw: {"word_segments": rows})
    monkeypatch.setitem(sys.modules, "whisperx", fake)
    monkeypatch.setattr(reference_alignment, "version", lambda _: "3.7.4")
    monkeypatch.setattr(reference_alignment, "_duration", lambda _: 2)
    monkeypatch.setattr(reference_alignment, "vocal_energy",
                        lambda _: {"sha256": _hash(audio), "quiet_intervals": []})
    result = reference_alignment.reference_align(audio, lyrics)
    assert result["words"][0]["start"] == 0
    assert type(result["words"][0]["start"]) is float
    assert result["diagnostics"]["issues"] == [{"index": 2, "code": "low_or_invalid_alignment_score"},
                                              {"index": 3, "code": "invalid_or_out_of_range_boundary"}]
    assert not result["independent_recognition"]
    assert not result["repair_authorized"]
    assert not result["publication_approved"]
    monkeypatch.setattr(reference_alignment, "vocal_energy",
                        lambda _: {"sha256": "0"*64, "quiet_intervals": []})
    with pytest.raises(ValueError, match="changed during alignment"):
        reference_alignment.reference_align(audio, lyrics)
