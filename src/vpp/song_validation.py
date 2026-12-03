"""V0.8: conservative song evidence review; never silently repair or certify pronunciation."""
from __future__ import annotations

import array
import math
import sys
from pathlib import Path

from .acoustic_review import unique_matches
from .quality_engine import _run
from .song_alignment import _duration, _hash, _number, _tokens


def vocal_energy(audio):
    """20 ms mono RMS; quiet vocal stem is a heuristic, not verified silence."""
    path = Path(audio).resolve(strict=True)
    source_hash = _hash(path)
    duration = _duration(path)
    if duration > 300:
        raise ValueError("Full-song review supports up to 300 seconds.")
    raw = _run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe",
                "-i", str(path), "-map", "0:a:0", "-vn", "-ar", "16000", "-ac", "1",
                "-t", "301", "-f", "s16le", "-"], timeout=180)
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples or abs(len(samples)/16000-duration) > .15:
        raise ValueError("Decoded duration differs from source.")
    rms = [math.sqrt(sum(x*x for x in block)/len(block))/32768
           for i in range(0, len(samples), 320) if (block := samples[i:i+320])]
    threshold = max(.001, max(rms)*.03)
    quiet = []
    start = None
    for i, value in enumerate([*rms, math.inf]):
        if value < threshold and start is None:
            start = i
        elif value >= threshold and start is not None:
            end = min(i*.02, duration)
            if end-start*.02 >= .25:
                quiet.append([round(start*.02, 3), round(end, 3)])
            start = None
    if _hash(path) != source_hash:
        raise ValueError("Source audio changed during vocal energy analysis.")
    return {"sha256": source_hash, "duration_seconds": duration, "quiet_intervals": quiet,
            "rms_threshold": threshold, "frame_seconds": .02,
            "limitations": "Quiet stem energy only; not VAD, music classification or phoneme evidence."}


def inspect_track(words, duration, quiet=(), reference=None, *, require_alignment_score=False):
    if not _number(duration) or not 0 < duration <= 300:
        raise ValueError("Invalid actual media duration.")
    if not isinstance(words, list) or len(words) > 2000:
        raise ValueError("Expected at most 2000 word records.")
    issues, observed = [], []
    previous_end = 0
    for i, row in enumerate(words, 1):
        if not isinstance(row, dict) or not isinstance(row.get("word"), str):
            issues.append({"index": i, "code": "malformed_word"})
            continue
        tokens = _tokens(row["word"])
        observed.extend(tokens)
        if len(tokens) != 1:
            issues.append({"index": i, "code": "not_one_lexical_token"})
        start, end = row.get("start"), row.get("end")
        if not (_number(start) and _number(end) and 0 <= start < end <= duration):
            issues.append({"index": i, "code": "invalid_or_out_of_range_boundary"})
            continue
        if start < previous_end:
            issues.append({"index": i, "code": "overlap"})
        previous_end = max(previous_end, end)
        if end-start > 3:
            issues.append({"index": i, "code": "long_word_review"})
        if any(min(end, b)-max(start, a) >= .25 for a, b in quiet):
            issues.append({"index": i, "code": "word_crosses_quiet_stem"})
        score = row.get("score")
        if score is None and require_alignment_score:
            issues.append({"index": i, "code": "missing_alignment_score"})
        elif score is not None and (not _number(score) or not .5 <= score <= 1):
            issues.append({"index": i, "code": "low_or_invalid_alignment_score"})
    if not observed:
        issues.append({"code": "empty_track"})
    wer = None
    if reference is not None:
        if not isinstance(reference, str) or not _tokens(reference):
            raise ValueError("Reference must contain at least one lexical token.")
        expected = _tokens(reference)
        errors, _ = unique_matches(expected, observed)
        wer = errors/len(expected)
        if errors:
            issues.append({"code": "reference_text_mismatch", "word_errors": errors})
    return {"decision": "blocked" if issues else "review_only", "issues": issues,
            "word_count": len(observed), "wer": wer, "publication_approved": False,
            "human_listening_verified": False,
            "limitations": "Heuristic warnings, not pronunciation verdicts. No timestamps changed."}
