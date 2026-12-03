"""Compare free and vocabulary-biased ASR without substituting reference text."""
from __future__ import annotations

from .acoustic_review import unique_matches
from .song_alignment import _number, _tokens
from .song_validation import inspect_track

TOPIC_TERMS = ("Port Said", "Ismailia", "Suez", "Semsemeya", "Rotes Meer",
               "Suezkanal", "Ägypten", "Kairo", "Gizeh", "Alexandria",
               "Luxor", "Assuan", "Sinai", "Nil")


def score_candidate(reference, report, duration, quiet=()):
    expected = _tokens(reference)
    if not expected:
        raise ValueError("Reference must contain lexical words.")
    heard = _tokens(report["independent_text"])
    errors, matches = unique_matches(expected, heard)
    words = report["word_segments"]
    audit = inspect_track(words, duration, quiet, reference=reference,
                          require_alignment_score=report.get("backend") == "faster-whisper+whisperx-alignment")
    preserves_text = heard == [token for word in words for token in _tokens(word["word"])]
    if not preserves_text:
        audit["issues"].append({"code": "independent_text_alignment_mismatch"})
        audit["decision"] = "blocked"
    entities = []
    for term in TOPIC_TERMS:
        tokens = _tokens(term)
        for i in range(len(expected)-len(tokens)+1):
            if expected[i:i+len(tokens)] != tokens:
                continue
            indices = [m["unique"] for m in matches[i:i+len(tokens)]]
            hit = (None not in indices and
                   indices == list(range(indices[0], indices[0]+len(tokens))))
            entities.append({"term": term, "reference_index": i+1,
                             "exact_unique_match": hit})
    rows = []
    for i, word in enumerate(words):
        start, end = word.get("start"), word.get("end")
        if (_number(start) and _number(end) and 0 <= start < end <= duration):
            rows.append(i)
    return {"recognition_mode": report["recognition_mode"], "word_errors": errors,
            "reference_words": len(expected), "wer": errors/len(expected),
            "target_under_5_percent": errors/len(expected) < .05,
            "entity_occurrences": entities, "entity_hits": sum(e["exact_unique_match"] for e in entities),
            "timed_word_count": len(rows) if preserves_text else 0,
            "alignment_preserves_independent_text": preserves_text, "timing_audit": audit,
            "publication_approved": False, "human_listening_verified": False}


def compare_boundaries(a, b, duration, reference):
    """Compare only uniquely matching reference words with valid model intervals.
    Agreement is diagnostic, not a human timing error metric.
    """
    expected = _tokens(reference)
    if not expected:
        raise ValueError("Reference must contain lexical words.")
    tables = []
    for track in (a, b):
        words = track["word_segments"]
        tokens = _tokens(track["independent_text"])
        if tokens != [t for row in words for t in _tokens(row["word"])]:
            raise ValueError("Track does not preserve recognized text.")
        if any(len(_tokens(row["word"])) != 1 for row in words):
            return {"status": "blocked_multi_token_rows", "rows": []}
        audit = inspect_track(words, duration,
                              require_alignment_score=track.get("backend") == "faster-whisper+whisperx-alignment")
        rejected = {issue["index"] - 1 for issue in audit["issues"] if "index" in issue}
        _, mapping = unique_matches(expected, tokens)
        tables.append((words, mapping, rejected))
    rows = []
    for i, token in enumerate(expected):
        intervals = []
        for words, mapping, rejected in tables:
            j = mapping[i]["unique"]
            if j is None or j in rejected:
                break
            row = words[j]
            s, e = row.get("start"), row.get("end")
            if not (_number(s) and _number(e) and 0 <= s < e <= duration):
                break
            intervals.append((s, e))
        if len(intervals) == 2:
            start = abs(intervals[0][0]-intervals[1][0])*1000
            end = abs(intervals[0][1]-intervals[1][1])*1000
            rows.append({"reference_index": i+1, "word": token,
                         "start_delta_ms": round(start, 3), "end_delta_ms": round(end, 3),
                         "within_150ms": max(start, end) <= 150})
    return {"status": "review_only", "matched_words": len(rows), "reference_words": len(expected),
            "within_150ms": sum(r["within_150ms"] for r in rows), "rows": rows,
            "limitations": "Inter-model agreement after per-word heuristic screening (no quiet-stem data here), not independently annotated timing accuracy."}
