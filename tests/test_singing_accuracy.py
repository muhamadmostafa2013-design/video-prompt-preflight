from vpp.singing_accuracy import compare_boundaries, score_candidate


def candidate(text, words, mode="unprompted"):
    return {"independent_text": text, "word_segments": words, "recognition_mode": mode}


def row(word, start, end):
    return {"word": word, "start": start, "end": end, "score": .9}


def test_accuracy_does_not_score_replaced_lyrics_as_recognition():
    result = score_candidate("Port Said", candidate("Port Sait", [row("Port", 0, 1),
                             row("Said", 1, 2)], "context_biased"), 3)
    assert result["wer"] == .5
    assert result["entity_hits"] == 0
    assert not result["target_under_5_percent"]
    assert not result["publication_approved"]


def test_entity_occurrences_and_timing_agreement():
    a = candidate("Suez Suez", [row("Suez", 0, 1), row("Suez", 2, 3)])
    b = candidate("Suez Suez", [row("Suez", .1, 1.1), row("Suez", 2.3, 3.3)])
    result = score_candidate("Suez Suez", a, 4)
    assert result["entity_hits"] == 2
    assert result["target_under_5_percent"]
    assert compare_boundaries(a, b, 4, "Suez Suez")["within_150ms"] == 1


def test_missing_repeated_word_not_given_a_guessed_boundary():
    a = candidate("Suez Suez", [row("Suez", 0, 1), row("Suez", 2, 3)])
    b = candidate("Suez", [row("Suez", 2, 3)])
    result = compare_boundaries(a, b, 4, "Suez Suez")
    assert result["matched_words"] == 0
