"""Offline-VAD recognition using faster-whisper's bundled Silero, then WhisperX alignment."""
from __future__ import annotations

import argparse
import gc
import json
from importlib.metadata import version
from pathlib import Path

from vpp.acoustic_models import normalize_model_words
from vpp.song_alignment import _duration, _hash, _tokens


def preserve_lexical_evidence(text, words):
    """An aligner must not silently delete or change independently recognized text."""
    tokens = _tokens(text)
    if tokens == [token for row in words for token in _tokens(row["word"])]:
        return normalize_model_words(words)
    return [{"word": token, "start": None, "end": None, "score": None} for token in tokens]


def recognize(audio, model_path, *, hotwords=None, beam_size=5, vad_enabled=True):
    import whisperx
    from faster_whisper import WhisperModel

    if version("whisperx") != "3.7.4" or version("faster-whisper") != "1.2.1":
        raise ValueError("Unexpected model runtime version.")
    path = Path(audio).resolve(strict=True)
    source_hash = _hash(path)
    duration = _duration(path)
    if type(vad_enabled) is not bool:
        raise TypeError("VAD switch must be boolean.")
    if not 0 < duration <= 90:
        raise ValueError("Cloud recognition supports at most 90 seconds.")
    model = WhisperModel(str(Path(model_path).resolve(strict=True)), device="cpu",
                         compute_type="int8", cpu_threads=2, local_files_only=True)
    # Bundled ONNX Silero VAD, no torch.hub code or GitHub API request.
    segments, _ = model.transcribe(str(path), language="de", task="transcribe",
                                   beam_size=beam_size, vad_filter=vad_enabled, word_timestamps=True,
                                   condition_on_previous_text=False, hotwords=hotwords)
    raw = [{"start": s.start, "end": s.end, "text": s.text,
            "words": [{"word": w.word, "start": w.start, "end": w.end,
                       "asr_probability": w.probability} for w in (s.words or [])]}
           for s in segments]
    del model
    gc.collect()
    if not raw or not _tokens(" ".join(s["text"] for s in raw)):
        raise ValueError("Empty independent ASR result.")
    aligner, metadata = whisperx.load_align_model(language_code="de", device="cpu")
    signal = whisperx.load_audio(str(path))
    aligned = whisperx.align([{"start": s["start"], "end": s["end"], "text": s["text"]}
                              for s in raw], aligner, metadata, signal, "cpu",
                             interpolate_method="nearest", return_char_alignments=False)
    text = " ".join(s["text"] for s in raw)
    words = preserve_lexical_evidence(text, aligned.get("word_segments", []))
    if _hash(path) != source_hash:
        raise ValueError("Source changed during recognition.")
    return {"language": "de", "backend": "faster-whisper+whisperx-alignment",
            "vad": "faster-whisper bundled Silero ONNX" if vad_enabled else "disabled_diagnostic",
            "vad_enabled": vad_enabled, "audio_sha256": source_hash,
            "source_duration_seconds": duration, "raw_segments": raw,
            "segments": aligned.get("segments", []), "word_segments": words,
            "independent_text": text, "recognition_mode": "context_biased" if hotwords else "unprompted",
            "hotwords": hotwords, "beam_size": beam_size, "publication_approved": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--hotwords", help="Topic vocabulary only, not full reference lyrics")
    parser.add_argument("--beam-size", type=int, choices=(5, 8), default=5)
    parser.add_argument("--no-vad", action="store_true", help="Diagnostic ablation only; no automatic fallback")
    args = parser.parse_args()
    data = recognize(args.audio, args.model, hotwords=args.hotwords, beam_size=args.beam_size,
                     vad_enabled=not args.no_vad)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
