"""Conservative reference-free agreement across three ASR hypotheses."""
from difflib import SequenceMatcher

from vpp.song_alignment import _tokens


def agree(base_text, first_text, second_text):
    """Apply only identical changes proposed by both variants; preserve disagreements."""
    base, first, second = map(_tokens, (base_text, first_text, second_text))
    if not all(0 < len(words) <= 2000 for words in (base, first, second)):
        raise ValueError("Consensus requires three nonempty bounded hypotheses.")

    def proposals(candidate):
        return {(i, j, tuple(candidate[k:l]))
                for tag, i, j, k, l in SequenceMatcher(None, base, candidate, autojunk=False).get_opcodes()
                if tag != "equal"}

    accepted = sorted(proposals(first) & proposals(second))
    cursor = 0
    result = []
    changes = []
    for start, end, replacement in accepted:
        if start < cursor:
            raise ValueError("Overlapping consensus edits.")
        result.extend(base[cursor:start])
        result.extend(replacement)
        changes.append({"start": start, "end": end, "replacement": list(replacement)})
        cursor = end
    result.extend(base[cursor:])
    return {"text": " ".join(result), "changes": changes}
