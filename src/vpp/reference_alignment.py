"""Reference-constrained alignment; independent recognition remains mandatory for repair."""
from __future__ import annotations

import json
from importlib.metadata import version
from pathlib import Path

from .acoustic_models import normalize_model_words
from .song_alignment import _duration, _hash, _tokens
from .song_validation import inspect_track, vocal_energy


def reference_align(audio, lyrics, *, align_model=None, device="cpu"):
    """One full recording up to 90 seconds, with original lyric text preserved."""
    path = Path(audio).resolve(strict=True)
    reference = Path(lyrics).resolve(strict=True)
    source_hash, reference_hash = _hash(path), _hash(reference)
    duration = _duration(path)
    if duration > 90:
        raise ValueError("Reference alignment supports 90 seconds; longer songs need reviewed sections.")
    lines = reference.read_text(encoding="utf-8-sig").splitlines()
    lines = [line.strip() for line in lines if line.strip()]
    if not lines or any(not _tokens(line) or line.startswith("[") for line in lines):
        raise ValueError("Supply exact sung lyrics, including repeats, without arrangement labels.")
    text = " ".join(lines)
    if len(_tokens(text)) > 500:
        raise ValueError("Reference exceeds 500 words.")
    if version("whisperx") != "3.7.4":
        raise ValueError("Requires WhisperX 3.7.4.")
    import whisperx

    signal = whisperx.load_audio(str(path))
    model, metadata = whisperx.load_align_model(language_code="de", device=device,
                                                model_name=align_model)
    result = whisperx.align([{"start": 0.0, "end": duration, "text": text}],
                            model, metadata, signal, device,
                            interpolate_method="nearest", return_char_alignments=True)
    words = normalize_model_words(result.get("word_segments", []))
    energy = vocal_energy(path)
    if energy["sha256"] != source_hash or _hash(path) != source_hash or _hash(reference) != reference_hash:
        raise ValueError("Source or reference changed during alignment.")
    audit = inspect_track(words, duration, energy["quiet_intervals"], text, require_alignment_score=True)
    return {"mode": "reference_constrained_candidate", "source_sha256": source_hash,
            "reference_sha256": reference_hash, "duration_seconds": duration,
            "reference_lines": lines, "words": words, "diagnostics": audit,
            "independent_recognition": False, "repair_authorized": False,
            "publication_approved": False,
            "limitations": "Forced alignment assumes supplied lyrics. It cannot prove they were sung or pronounced correctly."}


def _command(args):
    result = reference_align(args.audio, args.lyrics, align_model=args.align_model)
    output = Path(args.output)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
    return 3 if result["diagnostics"]["decision"] == "review_only" else 2


def register(sub):
    parser = sub.add_parser("reference-align", help="German lyric-constrained candidate alignment")
    parser.add_argument("--audio", required=True, help="Original audio or separated vocal stem")
    parser.add_argument("--lyrics", required=True, help="Exact sung UTF-8 lyrics")
    parser.add_argument("--align-model", help="Optional local alignment model path")
    parser.add_argument("--output", required=True)
    parser.set_defaults(func=_command)
