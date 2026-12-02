"""Independent singing benchmark: word onsets, not inferred word endings."""
from __future__ import annotations

import math

from .acoustic_review import unique_matches
from .song_alignment import _number, _tokens


def onset_benchmark(reference, prediction, duration):
    """Deterministic edit alignment; missing/substituted words count against coverage."""
    if not _number(duration) or not 0 < duration <= 1800:
        raise ValueError("Invalid source duration.")
    if not isinstance(reference, list) or not isinstance(prediction, list):
        raise TypeError("Expected word lists.")
    if not 1 <= len(reference) <= 2000 or len(prediction) > 2000:
        raise ValueError("Benchmark supports up to 2000 words per track.")
    ref, pred = [], []
    previous = -1.0
    for word in reference:
        tokens = _tokens(word["word"])
        onset = word["start"]
        if not tokens or not _number(onset) or not previous <= onset < duration or onset < 0:
            raise ValueError("Invalid independent reference onset.")
        # Multiple normalized tokens in a reference record share the supplied onset;
        # reject instead of inventing individual word times.
        if len(tokens) != 1:
            raise ValueError("Reference records must be individual normalized words.")
        ref.append((tokens[0], onset))
        previous = onset
    previous = -1.0
    invalid = 0
    for word in prediction:
        tokens = _tokens(word["word"])
        onset = word.get("start")
        valid = _number(onset) and 0 <= onset < duration and onset >= previous
        if valid:
            previous = onset
        if len(tokens) != 1 or not valid:
            invalid += 1
        for token in tokens:
            pred.append((token, onset if valid and len(tokens) == 1 else None))
    if len(pred) > 2000:
        raise ValueError("Too many normalized prediction words.")
    # Only matches shared by every optimal lexical path may earn timing credit.
    n, m = len(ref), len(pred)
    word_errors, matches = unique_matches([word for word, _ in ref], [word for word, _ in pred])
    matched = ambiguous = 0
    errors = []
    for (_, onset), match in zip(ref, matches):
        index = match["unique"]
        if index is None:
            ambiguous += bool(match["candidates"])
            continue
        matched += 1
        if pred[index][1] is not None:
            errors.append(abs(round((onset - pred[index][1]) * 1000, 6)))
    errors.sort()
    hits100 = sum(e <= 100 for e in errors)
    hits200 = sum(e <= 200 for e in errors)
    return {"reference_words": n, "predicted_words": m, "word_errors": word_errors,
            "wer": word_errors/n, "matched_words": matched, "timed_matches": len(errors),
            "ambiguous_reference_words": ambiguous,
            "invalid_prediction_records": invalid, "within_100ms": hits100,
            "within_200ms": hits200, "all_word_coverage_100ms": hits100/n,
            "all_word_coverage_200ms": hits200/n,
            "matched_onset_mae_ms": sum(errors)/len(errors) if errors else None,
            "matched_onset_p95_ms": errors[math.ceil(.95*len(errors))-1] if errors else None,
            "publication_approved": False,
            "limitations": "Onsets only; ambiguous lexical matches receive no timing credit. Matched-word error is conditional; all-word coverage penalizes missing words."}


PAIRED_METHODS = ("raw_whisper", "demucs_whisper", "demucs_whisperx")


def paired_summary(rows, expected_tracks):
    """Compare methods only on identical, complete reference coverage."""
    expected = list(expected_tracks)
    if not expected or len(set(expected)) != len(expected):
        raise ValueError("Expected unique benchmark track IDs.")
    seen = set()
    complete = []
    for row in rows:
        track = row["track"]
        if track in seen or track not in expected:
            raise ValueError("Duplicate or unexpected benchmark track.")
        seen.add(track)
        if not all(name in row for name in PAIRED_METHODS):
            continue
        sizes = {row[name]["reference_words"] for name in PAIRED_METHODS}
        if len(sizes) != 1 or next(iter(sizes)) <= 0:
            raise ValueError("Paired methods must use the same nonempty reference.")
        complete.append(row)
    report = {"status": "complete" if len(complete) == len(expected) else "incomplete",
              "expected_tracks": len(expected), "paired_tracks": [row["track"] for row in complete],
              "missing_tracks": [track for track in expected if track not in {r["track"] for r in complete}],
              "comparison": None, "publication_approved": False}
    if report["status"] != "complete":
        return report
    comparison = {}
    for name in PAIRED_METHODS:
        items = [row[name] for row in complete]
        n = sum(item["reference_words"] for item in items)
        comparison[name] = {"reference_words": n,
                            "wer": sum(item["word_errors"] for item in items)/n,
                            "coverage_100ms": sum(item["within_100ms"] for item in items)/n,
                            "coverage_200ms": sum(item["within_200ms"] for item in items)/n}
    report["comparison"] = comparison
    return report
