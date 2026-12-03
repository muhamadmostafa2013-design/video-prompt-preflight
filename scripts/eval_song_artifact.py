"""Independent artifact evaluator; no model calls, no modification of evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import unicodedata
import zipfile
from pathlib import Path

TRACKS = {
    "free_original": "song-results/whisperx-original/speech-mix.json",
    "free_vocals": "song-results/whisperx-vocals/vocals.json",
    "biased_original": "song-results/whisperx-original-biased/speech-mix.json",
    "biased_vocals": "song-results/whisperx-vocals-biased/vocals.json",
    "no_vad_original": "song-results/whisperx-original-no-vad/speech-mix.json",
    "no_vad_vocals": "song-results/whisperx-vocals-no-vad/vocals.json",
}
STAGES = {
    "free_original": "whisper_original", "free_vocals": "whisperx",
    "biased_original": "biased_original", "biased_vocals": "biased_vocals",
    "no_vad_original": "vad_disabled_original", "no_vad_vocals": "vad_disabled_vocals",
}


def valid_duration(value):
    return type(value) in (int, float) and 0 < value <= 90 and math.isfinite(value)


def track_binding(data, mode, stages):
    """Validate new run metadata; retain older artifacts as unbound diagnostics."""
    if "vad_enabled" not in data:
        if mode.startswith("no_vad"):
            raise ValueError("Missing VAD ablation metadata.")
        return "legacy_unbound"
    expected_vad = not mode.startswith("no_vad")
    if data["vad_enabled"] is not expected_vad:
        raise ValueError("VAD setting mismatch.")
    source = stages.get("fixture", {}).get("evidence", {})
    stem = stages.get("demucs", {}).get("evidence", {})
    expected_hash = source.get("sha256") if mode.endswith("original") else stem.get("vocals_sha256")
    if not isinstance(expected_hash, str) or re.fullmatch(r"[0-9a-f]{64}", expected_hash) is None:
        raise ValueError("Missing track source hash.")
    if data.get("audio_sha256") != expected_hash:
        raise ValueError("Track audio hash mismatch.")
    duration, actual = data.get("source_duration_seconds"), source.get("duration_seconds")
    if not valid_duration(duration) or not valid_duration(actual) or abs(duration-actual) > .15:
        raise ValueError("Track duration mismatch.")
    stage = stages.get(STAGES[mode], {})
    if stage.get("status") != "completed":
        raise ValueError("Raw track lacks completed producer stage.")
    return "manifest_consistent"


def tokens(text):
    return re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*",
                      unicodedata.normalize("NFC", text).lower())


def edits(reference, observed):
    """Independent Levenshtein implementation, not the producer's scorer."""
    if not 1 <= len(reference) <= 2000 or len(observed) > 2000:
        raise ValueError("Invalid token count.")
    prior = list(range(len(observed)+1))
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, heard in enumerate(observed, 1):
            row.append(min(prior[j]+1, row[-1]+1, prior[j-1]+(expected != heard)))
        prior = row
    return prior[-1]


def evaluate(archive, reference_path, expected_audio_sha256):
    ref_bytes = Path(reference_path).read_bytes()
    reference = tokens(ref_bytes.decode("utf-8-sig"))
    with zipfile.ZipFile(archive) as z:
        def read(name):
            entry = z.getinfo(name)
            if entry.file_size > 8*1024*1024:
                raise ValueError("Oversize diagnostic artifact.")
            return json.loads(z.read(entry))
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate artifact member.")
        summary = read("song-results/cloud-summary.json")
        stages = summary["stages"]
        source = stages.get("fixture", {}).get("evidence", {})
        if source.get("original_sha256") != expected_audio_sha256:
            raise ValueError("Original recording hash mismatch.")
        if tokens(summary["reference"]) != reference:
            raise ValueError("Reference text mismatch.")
        tracks = {}
        for mode, path in TRACKS.items():
            if path not in z.namelist():
                tracks[mode] = {"status": "missing", "producer_status":
                                stages.get(STAGES[mode], {}).get("status", "not_requested")}
                continue
            data = read(path)
            expected_mode = "context_biased" if mode.startswith("biased") else "unprompted"
            if data["recognition_mode"] != expected_mode:
                raise ValueError("Recognition mode mismatch.")
            binding = track_binding(data, mode, stages)
            heard = tokens(data["independent_text"])
            count = edits(reference, heard)
            tracks[mode] = {"status": "measured", "word_errors": count,
                            "reference_words": len(reference), "wer": count/len(reference),
                            "target_met": count/len(reference) < .05,
                            "observed_words": len(heard), "source_binding": binding,
                            "producer_status": stages.get(STAGES[mode], {}).get("status", "unknown")}
        failures = [{"stage": name, "error_type": stage.get("error_type"),
                     "error": stage.get("error", "")}
                    for name, stage in stages.items() if stage.get("status") == "failed"]
        return {"archive_sha256": hashlib.sha256(Path(archive).read_bytes()).hexdigest(),
                "reference_sha256": hashlib.sha256(ref_bytes).hexdigest(),
                "original_audio_sha256": expected_audio_sha256, "tracks": tracks,
                "first_failure": failures[0] if failures else None,
                "failures": failures, "stage_trace": [
                    {"stage": name, "status": stage["status"],
                     "elapsed_seconds": stage.get("elapsed_seconds")}
                    for name, stage in stages.items()],
                "human_timing_verified": False, "pronunciation_verified": False,
                "publication_approved": False,
                "limitations": "Replay, not fresh inference. Source binding checks archive metadata, not media bytes. Biased, free and VAD ablation WER are separate. No human timing or pronunciation ground truth."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--lyrics", required=True)
    parser.add_argument("--audio-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = evaluate(args.artifact, args.lyrics, args.audio_sha256)
    with Path(args.output).open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
