"""Deterministic 300-case validation cohort; not recordings or model inference."""
import json

import pytest

from vpp.caption_image_qa import caption_observation
from vpp.consensus import audiovisual_review
from vpp.extended_quality import bilingual_review
from vpp.intelligence_planning import cost_plan
from vpp.quality_evidence import _read_json
from vpp.singing_benchmark import onset_benchmark
from vpp.song_alignment import _hash
from vpp.speech_timing_benchmark import REFERENCE_SCHEMA, score

GERMAN = [
    "Ich lerne Deutsch", "Wir lesen Bücher", "Heute scheint Sonne",
    "Du kaufst Brot", "Sie schreibt Briefe", "Er trinkt Wasser",
    "Morgen beginnt Schule", "Kinder spielen draußen", "Vögel singen laut",
    "Bitte öffne Fenster",
]
ARABIC = [
    "أنا أتعلم الألمانية", "نحن نقرأ الكتب", "اليوم تشرق الشمس",
    "أنت تشتري الخبز", "هي تكتب الرسائل", "هو يشرب الماء",
    "غدا تبدأ المدرسة", "الأطفال يلعبون بالخارج", "الطيور تغني بصوت عال",
    "افتح النافذة رجاء",
]


def rows(text):
    return [{"word": token, "start": .2 + i * .6, "end": .4 + i * .6}
            for i, token in enumerate(text.split())]


@pytest.mark.parametrize("text", GERMAN)
@pytest.mark.parametrize("fault", ["clean", "drift50", "late_end", "missing", "wrong", "untimed"])
def test_speech_60(tmp_path, text, fault):
    audio = tmp_path / "synthetic"
    audio.write_bytes(text.encode("utf-8"))
    source = {"audio_sha256": _hash(audio), "source_duration_seconds": 3}
    reference = {**source, "schema": REFERENCE_SCHEMA, "words": rows(text)}
    observed = rows(text)
    if fault == "drift50":
        for word in observed:
            word["start"] += .05
            word["end"] += .05
    elif fault == "late_end":
        observed[0]["end"] += .3
    elif fault == "missing":
        observed.pop(1)
    elif fault == "wrong":
        observed[1]["word"] = "Ersatz"
    elif fault == "untimed":
        observed[1]["start"] = None
    result = score(audio, reference, {**source, "words": observed})
    assert result["wer"] == pytest.approx(1/3 if fault in {"missing", "wrong"} else 0)
    expected_coverage = 1 if fault in {"clean", "drift50"} else 2/3
    assert result["both_boundaries_all_word_coverage_200ms"] == pytest.approx(expected_coverage)
    assert not result["publication_approved"]


@pytest.mark.parametrize("pair", list(zip(GERMAN, ARABIC)))
@pytest.mark.parametrize("fault", ["clean", "german_wrong", "arabic_missing", "arabic_wrong"])
def test_bilingual_40(pair, fault):
    de, ar = pair
    lines = [de, ar]
    if fault == "german_wrong":
        lines[0] = "Falscher Satz"
    elif fault == "arabic_missing":
        lines = [de]
    elif fault == "arabic_wrong":
        lines[1] = "نص مختلف"
    report = bilingual_review([{"index": 1, "lines": lines}], [{"index": 1, "de": de, "ar": ar}])
    assert report["decision"] == ("reference_consistent" if fault == "clean" else "blocked")
    assert not report["publication_approved"]


@pytest.mark.parametrize("text", GERMAN)
@pytest.mark.parametrize("fault", ["clean", "missing", "repeat_ambiguous", "untimed"])
def test_singing_40(text, fault):
    ref, pred = rows(text), rows(text)
    if fault == "missing":
        pred.pop(1)
    elif fault == "repeat_ambiguous":
        ref = [{"word": text.split()[0], "start": .2}, {"word": text.split()[0], "start": 1.4}]
        pred = [{"word": text.split()[0], "start": 1.4}]
    elif fault == "untimed":
        pred[0]["start"] = None
    report = onset_benchmark(ref, pred, 3)
    wer = {"clean": 0, "missing": 1/3, "repeat_ambiguous": .5, "untimed": 0}[fault]
    coverage = {"clean": 1, "missing": 2/3, "repeat_ambiguous": 0, "untimed": 2/3}[fault]
    assert report["wer"] == pytest.approx(wer)
    assert report["all_word_coverage_200ms"] == pytest.approx(coverage)
    assert not report["publication_approved"]


@pytest.mark.parametrize("text", GERMAN)
@pytest.mark.parametrize("fault", ["clean", "missing", "case", "extra", "order"])
def test_caption_observation_50(text, fault):
    words = text.split()
    actual = text
    if fault == "missing":
        actual = " ".join(words[::2])
    elif fault == "case":
        actual = text[0].lower() + text[1:]
    elif fault == "extra":
        actual = text + " Zusatz"
    elif fault == "order":
        actual = " ".join(reversed(words))
    report = caption_observation(text, actual)
    expected = {
        "missing": "expected_caption_tokens_missing",
        "case": "caption_capitalization_differs",
        "extra": "unexpected_caption_tokens",
        "order": "caption_token_order_differs",
    }
    if fault == "clean":
        assert report["decision"] == "sample_consistent"
        assert not report["issues"]
    else:
        assert report["decision"] == "needs_review"
        assert expected[fault] in {issue["code"] for issue in report["issues"]}
    assert not report["publication_approved"]


@pytest.mark.parametrize("text", GERMAN)
@pytest.mark.parametrize("fault", ["clean", "outside", "gap", "end_gap", "overlap"])
def test_manifest_timing_50(text, fault):
    cues = [{"index": 1, "start_ms": 300, "end_ms": 1000, "lines": [text]}]
    scenes = [{"id": "one", "start": 0, "end": 2, "required_phrases": [text]},
              {"id": "two", "start": 2, "end": 4}]
    if fault == "outside":
        cues[0].update(start_ms=2500, end_ms=3000)
    elif fault == "gap":
        scenes[1]["start"] = 2.5
    elif fault == "end_gap":
        scenes[1]["end"] = 3
    elif fault == "overlap":
        scenes[1]["start"] = 1.5
        with pytest.raises(ValueError, match="nonoverlapping"):
            audiovisual_review(cues, scenes, 4)
        return
    report = audiovisual_review(cues, scenes, 4)
    codes = {"outside": "required_phrase_outside_scene", "gap": "timeline_gap",
             "end_gap": "timeline_end_uncovered"}
    if fault == "clean":
        assert report["decision"] == "manifest_consistent"
    else:
        assert report["decision"] == "needs_review"
        assert codes[fault] in {issue["code"] for issue in report["issues"]}
    assert not report["publication_approved"]


@pytest.mark.parametrize("index", range(10))
@pytest.mark.parametrize("fault", ["clean", "duplicate_json", "nonfinite", "negative_cost", "duplicate_scene", "unknown"])
def test_fail_closed_60(tmp_path, index, fault):
    path = tmp_path / "manifest.json"
    price = 100 + index
    scenes = [{"id": str(index), "status": "visual_failed", "regenerate_cents": price}]
    if fault == "duplicate_json":
        path.write_text('{"id":1,"id":2}', encoding="utf-8")
        with pytest.raises(ValueError, match="Duplicate"):
            _read_json(path)
        return
    if fault == "nonfinite":
        path.write_text('{"price":1e999}', encoding="utf-8")
        with pytest.raises(ValueError, match="Non-finite"):
            _read_json(path)
        return
    if fault == "negative_cost":
        scenes[0]["regenerate_cents"] = -price
        with pytest.raises(ValueError):
            cost_plan(scenes, price)
        return
    if fault == "duplicate_scene":
        scenes.append(dict(scenes[0]))
        with pytest.raises(ValueError, match="Unique"):
            cost_plan(scenes, price)
        return
    if fault == "unknown":
        scenes[0]["status"] = "unknown"
        report = cost_plan(scenes, price)
        assert report["decision"] == "review_unknown"
        assert report["potential_avoided_cents"] is None
    else:
        path.write_text(json.dumps(scenes), encoding="utf-8")
        report = cost_plan(_read_json(path), price)
        assert report["decision"] == "plan_only"
        assert report["estimated_provider_cents"] == price
    assert report["paid_calls"] == 0
    assert not report["publication_approved"]
