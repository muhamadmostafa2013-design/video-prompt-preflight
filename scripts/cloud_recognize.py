"""Offline-VAD recognition using faster-whisper's bundled Silero, then WhisperX alignment."""
from __future__ import annotations

import argparse
import gc
import json
from importlib.metadata import version
from pathlib import Path

from vpp.song_alignment import _duration, _hash, _tokens


def preserve_lexical_evidence(text, words):
    """An aligner must not silently delete or change independently recognized text."""
    tokens = _tokens(text)
    if tokens == [token for row in words for token in _tokens(row["word"])]:
        return words
    return [{"word": token, "start": None, "end": None, "score": None} for token in tokens]


def recognize(audio, model_path, *, hotwords=None, beam_size=5, vad_filter=True, relaxed_vad=False):
    import whisperx
    from faster_whisper import WhisperModel

    if type(vad_filter) is not bool or type(relaxed_vad) is not bool:
        raise ValueError("VAD flags must be boolean.")
    if relaxed_vad and not vad_filter:
        raise ValueError("Relaxed VAD requires VAD enabled.")
    vad_parameters = {"threshold": 0.3} if relaxed_vad else None
    if version("whisperx") != "3.7.4" or version("faster-whisper") != "1.2.1":
        raise ValueError("Unexpected model runtime version.")
    path = Path(audio).resolve(strict=True)
    duration = _duration(path)
    if not 0 < duration <= 90:
        raise ValueError("Cloud recognition supports at most 90 seconds.")
    model = WhisperModel(str(Path(model_path).resolve(strict=True)), device="cpu",
                         compute_type="int8", cpu_threads=2, local_files_only=True)
    # Bundled ONNX Silero VAD, no torch.hub code or GitHub API request.
    segments, info = model.transcribe(str(path), language="de", task="transcribe",
                                   beam_size=beam_size, vad_filter=vad_filter, word_timestamps=True,
                                   vad_parameters=vad_parameters,
                                   condition_on_previous_text=False, hotwords=hotwords)
    raw = [{"start": s.start, "end": s.end, "text": s.text,
            "words": [{"word": w.word, "start": w.start, "end": w.end,
                       "asr_probability": w.probability} for w in (s.words or [])]}
           for s in segments]
    del model
    gc.collect()
    text = " ".join(s["text"] for s in raw)
    report = {
        "language": "de", "backend": "faster-whisper+whisperx-alignment",
        "vad": "faster-whisper bundled Silero ONNX" if vad_filter else "disabled (diagnostic)",
        "vad_filter": vad_filter, "vad_parameters": vad_parameters,
        "duration_after_vad": getattr(info, "duration_after_vad", None),
        "audio_sha256": _hash(path),
        "source_duration_seconds": duration, "raw_segments": raw,
        "independent_text": text, "recognition_mode": "context_biased" if hotwords else "unprompted",
        "hotwords": hotwords, "beam_size": beam_size, "publication_approved": False,
    }
    # Empty recognition is a failed condition, not missing evidence.
    if not _tokens(text):
        return {**report, "recognition_status": "empty", "segments": [], "word_segments": []}
    try:
        aligner, metadata = whisperx.load_align_model(language_code="de", device="cpu")
        signal = whisperx.load_audio(str(path))
        aligned = whisperx.align([{"start": s["start"], "end": s["end"], "text": s["text"]}
                                  for s in raw], aligner, metadata, signal, "cpu",
                                 interpolate_method="nearest", return_char_alignments=False)
        words = preserve_lexical_evidence(text, aligned.get("word_segments", []))
    except Exception as exc:  # noqa: BLE001 -- preserve raw ASR even when alignment fails
        return {**report, "recognition_status": "recognized", "alignment_status": "failed",
                "alignment_error_type": type(exc).__name__, "alignment_error": str(exc),
                "segments": [], "word_segments": preserve_lexical_evidence(text, [])}
    return {**report, "recognition_status": "recognized", "alignment_status": "completed",
            "segments": aligned.get("segments", []), "word_segments": words}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--hotwords", help="Topic vocabulary only, not full reference lyrics")
    parser.add_argument("--beam-size", type=int, choices=(5, 8), default=5)
    parser.add_argument("--no-vad", action="store_true", help="Separate diagnostic recognition condition")
    parser.add_argument("--relaxed-vad", action="store_true", help="Diagnostic VAD threshold 0.3")
    args = parser.parse_args()
    if args.no_vad and args.relaxed_vad:
        parser.error("--no-vad and --relaxed-vad are mutually exclusive")
    data = recognize(args.audio, args.model, hotwords=args.hotwords, beam_size=args.beam_size,
                     vad_filter=not args.no_vad, relaxed_vad=args.relaxed_vad)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
    if data["recognition_status"] == "empty":
        return 2
    return 3 if data.get("alignment_status") == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
