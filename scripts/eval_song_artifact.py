"""Independent artifact evaluator; no model calls, no modification of evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
import zipfile
from pathlib import Path

from vpp.song_consensus import agree

TRACKS = {
    "free_original": "song-results/whisperx-original/speech-mix.json",
    "free_original_no_vad": "song-results/whisperx-original-no-vad/speech-mix.json",
    "free_vocals": "song-results/whisperx-vocals/vocals.json",
    "free_original_relaxed_vad": "song-results/whisperx-original-relaxed-vad/speech-mix.json",
    "free_vocals_no_vad": "song-results/whisperx-vocals-no-vad/vocals.json",
    "free_vocals_no_vad_beam8": "song-results/whisperx-vocals-no-vad-beam8/vocals.json",
    "focus_original": "song-results/whisperx-focus-original/speech-mix.json",
    "focus_slow": "song-results/whisperx-focus-slow/slow-mix.json",
    "focus_fast": "song-results/whisperx-focus-fast/fast-mix.json",
    "focus_consensus": "song-results/whisperx-focus-consensus/speech-mix.json",
    "focus_left": "song-results/whisperx-focus-left/left-mix.json",
    "focus_right": "song-results/whisperx-focus-right/right-mix.json",
    "focus_original_float32": "song-results/whisperx-focus-original-float32/speech-mix.json",
    "focus_original_beam8": "song-results/whisperx-focus-original-beam8/speech-mix.json",
    "focus_original_context": "song-results/whisperx-focus-original-context/speech-mix.json",
    "focus_original_lexical_only": "song-results/whisperx-focus-original-lexical-only/speech-mix.json",
    "focus_filtered": "song-results/whisperx-focus-filtered/filtered-mix.json",
    "focus_original_chunked": "song-results/whisperx-focus-original-chunked/speech-mix.json",
    "focus_filtered_chunked": "song-results/whisperx-focus-filtered-chunked/filtered-mix.json",
    "biased_original": "song-results/whisperx-original-biased/speech-mix.json",
    "biased_vocals": "song-results/whisperx-vocals-biased/vocals.json",
}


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


def edit_breakdown(reference, observed):
    """Deterministic optimal edit trace; ties prefer substitution, then deletion."""
    n, m = len(reference), len(observed)
    if not 1 <= n <= 2000 or m > 2000:
        raise ValueError("Invalid token count.")
    matrix = [list(range(m + 1))]
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, heard in enumerate(observed, 1):
            row.append(min(matrix[-1][j] + 1, row[-1] + 1,
                           matrix[-1][j-1] + (expected != heard)))
        matrix.append(row)
    operations = []
    i, j = n, m
    while i or j:
        if i and j and matrix[i][j] == matrix[i-1][j-1] + (reference[i-1] != observed[j-1]):
            if reference[i-1] != observed[j-1]:
                operations.append({"operation": "substitution", "reference_index": i,
                                   "observed_index": j, "expected": reference[i-1], "heard": observed[j-1]})
            i -= 1
            j -= 1
        elif i and matrix[i][j] == matrix[i-1][j] + 1:
            operations.append({"operation": "deletion", "reference_index": i,
                               "expected": reference[i-1]})
            i -= 1
        else:
            operations.append({"operation": "insertion", "observed_index": j,
                               "heard": observed[j-1]})
            j -= 1
    operations.reverse()
    return {"counts": {kind: sum(row["operation"] == kind for row in operations)
                       for kind in ("substitution", "deletion", "insertion")},
            "operations": operations}


def evaluate(archive, reference_path, expected_audio_sha256):
    ref_bytes = Path(reference_path).read_bytes()
    reference = tokens(ref_bytes.decode("utf-8-sig"))
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate diagnostic artifact entries.")

        def read(name):
            entry = z.getinfo(name)
            if entry.file_size > 8*1024*1024:
                raise ValueError("Oversize diagnostic artifact.")
            return json.loads(z.read(entry))
        summary = read("song-results/cloud-summary.json")
        stages = summary["stages"]
        source = stages.get("fixture", {}).get("evidence", {})
        if source.get("original_sha256") != expected_audio_sha256:
            raise ValueError("Original recording hash mismatch.")
        if tokens(summary["reference"]) != reference:
            raise ValueError("Reference text mismatch.")
        tracks = {}
        verified_text = {}
        for mode, path in TRACKS.items():
            if path not in z.namelist():
                tracks[mode] = {"status": "missing"}
                continue
            data = read(path)
            # Bind each transcript to the actual decoded source or separated vocal track.
            expected_track_hash = (
                stages.get("demucs", {}).get("evidence", {}).get("vocals_sha256")
                if "vocals" in mode else source.get("sha256")
            )
            if mode.startswith("focus_filtered"):
                expected_track_hash = stages.get("preprocess", {}).get("evidence", {}).get("sha256")
            if mode in ("focus_left", "focus_right"):
                channel = stages.get(mode + "_input", {}).get("evidence", {})
                if (channel.get("input_sha256") != source.get("sha256")
                        or type(channel.get("channel")) is not int
                        or channel["channel"] != (0 if mode == "focus_left" else 1)):
                    raise ValueError("Channel provenance mismatch.")
                expected_track_hash = channel.get("sha256")
            if mode in ("focus_slow", "focus_fast"):
                tempo = stages.get(mode + "_input", {}).get("evidence", {})
                if (tempo.get("input_sha256") != source.get("sha256")
                        or tempo.get("factor") != (0.95 if mode == "focus_slow" else 1.05)):
                    raise ValueError("Tempo provenance mismatch.")
                expected_track_hash = tempo.get("sha256")
            if (not isinstance(expected_track_hash, str)
                    or re.fullmatch(r"[0-9a-f]{64}", expected_track_hash) is None
                    or data.get("audio_sha256") != expected_track_hash):
                raise ValueError("Recognition audio hash mismatch.")
            expected_mode = "context_biased" if mode.startswith("biased") else "unprompted"
            if data["recognition_mode"] != expected_mode:
                raise ValueError("Recognition mode mismatch.")
            expected_vad = mode not in ("free_original_no_vad", "free_vocals_no_vad",
                                        "free_vocals_no_vad_beam8")
            if mode.startswith("focus_"):
                expected_vad = False
                expected_chunk = {"core_seconds": 20, "context_seconds": 2} if mode.endswith("_chunked") else None
                if data.get("chunk_profile") != expected_chunk or data.get("profile") != mode:
                    raise ValueError("Focus profile mismatch.")
                if data.get("alignment_status") != "not_performed":
                    raise ValueError("Focus timing must remain unverified.")
                if mode == "focus_consensus":
                    inputs = ("focus_original", "focus_slow", "focus_fast")
                    if (data.get("consensus_inputs") != list(inputs)
                            or data.get("timing_transfer_permitted") is not False
                            or not all(name in verified_text for name in inputs)):
                        raise ValueError("Consensus inputs incomplete or invalid.")
                    result = agree(*(verified_text[name] for name in inputs))
                    if (data["independent_text"] != result["text"]
                            or data.get("consensus_changes") != result["changes"]):
                        raise ValueError("Consensus replay mismatch.")
                if mode in ("focus_left", "focus_right", "focus_original_float32", "focus_slow", "focus_fast"):
                    expected_compute = "float32" if mode == "focus_original_float32" else "int8"
                    if data.get("compute_type") != expected_compute:
                        raise ValueError("Compute precision mismatch.")
                if mode in ("focus_original_beam8", "focus_original_context", "focus_original_lexical_only",
                            "focus_left", "focus_right", "focus_original_float32", "focus_slow", "focus_fast"):
                    if data.get("condition_on_previous_text") is not (mode == "focus_original_context"):
                        raise ValueError("Decoder context mismatch.")
                    if data.get("word_timestamps") is not (mode != "focus_original_lexical_only"):
                        raise ValueError("Decoder timestamp setting mismatch.")
                    raw_text = " ".join(segment["text"] for segment in data["raw_segments"])
                    if tokens(raw_text) != tokens(data["independent_text"]):
                        raise ValueError("Raw lexical evidence mismatch.")
                if expected_chunk is not None:
                    selected = []
                    for chunk in data["chunks"]:
                        for row in chunk["words"]:
                            midpoint = (row["start"] + row["end"]) / 2
                            keep = chunk["core_start"] <= midpoint < chunk["core_end"]
                            if row["selected"] is not keep:
                                raise ValueError("Chunk ownership mismatch.")
                            if keep:
                                selected.extend(tokens(row["word"]))
                    if selected != tokens(data["independent_text"]):
                        raise ValueError("Chunk lexical evidence mismatch.")
            vad = data.get("vad_filter", True)
            if vad is not expected_vad:
                raise ValueError("VAD condition mismatch.")
            expected_parameters = {"threshold": 0.3} if mode == "free_original_relaxed_vad" else None
            if data.get("vad_parameters") != expected_parameters:
                raise ValueError("VAD parameters mismatch.")
            expected_beam = 8 if mode in ("free_vocals_no_vad_beam8", "focus_original_beam8") else 5
            if type(data.get("beam_size", 5)) is not int or data.get("beam_size", 5) != expected_beam:
                raise ValueError("Beam size mismatch.")
            if expected_mode == "unprompted" and data.get("hotwords"):
                raise ValueError("Unprompted track contains hotwords.")
            heard = tokens(data["independent_text"])
            status = "measured" if heard else "empty_recognition"
            declared = data.get("recognition_status")
            if declared is not None and declared != ("recognized" if heard else "empty"):
                raise ValueError("Recognition status contradicts independent text.")
            if status == "measured":
                if mode == "focus_original":
                    raw_text = " ".join(segment["text"] for segment in data["raw_segments"])
                    if tokens(raw_text) != heard:
                        raise ValueError("Baseline raw lexical evidence mismatch.")
                verified_text[mode] = data["independent_text"]
            count = edits(reference, heard)
            breakdown = edit_breakdown(reference, heard)
            if sum(breakdown["counts"].values()) != count:
                raise ValueError("Independent edit trace disagrees with WER.")
            tracks[mode] = {"status": status, "vad_filter": vad,
                            "alignment_status": data.get("alignment_status", "not_reported"),
                            "vad_parameters": data.get("vad_parameters"), "beam_size": expected_beam,
                            "duration_after_vad": data.get("duration_after_vad"),
                            "condition_on_previous_text": data.get("condition_on_previous_text"),
                            "word_timestamps": data.get("word_timestamps"),
                            "word_errors": count, "error_breakdown": breakdown,
                            "compute_type": data.get("compute_type"),
                            "reference_words": len(reference), "wer": count/len(reference),
                            "target_met": count/len(reference) < .05,
                            "observed_words": len(heard)}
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
                "limitations": "Replay of recorded output, not fresh inference; biased and free WER are separate. No human timing or pronunciation ground truth."}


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
