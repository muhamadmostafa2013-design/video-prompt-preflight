"""QA-only controlled repeat of authorized original/no-VAD recognition tracks."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

from scripts.eval_song_artifact import edits, tokens

MODEL_SNAPSHOTS = {
    "base": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"),
    "large-v3": ("Systran/faster-whisper-large-v3", "edaa852ec7e145841d8ffdb056a99866b5f0a478"),
}
ORIGINAL = "f4901f2649ea0ec2211ffce7e5a11a013c0427c19d8b6d549d85a634b81b8364"
REFERENCE = "92aead8528c64a86b180f0dfd358413766e6b84a9893563156f37a551b5e6a41"
MIX = "26ad380a75a7497b0add3f7a58a9907325e2876352e07cf3194df680c707998c"


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def measure(data, reference, expected_hash):
    if (data.get("audio_sha256") != expected_hash or data.get("vad_enabled") is not False
            or data.get("recognition_mode") != "unprompted" or data.get("beam_size") != 5
            or data.get("hotwords") is not None or data.get("publication_approved") is not False):
        raise ValueError("Track settings or source differ from repeat protocol.")
    heard = tokens(data["independent_text"])
    raw = data["raw_segments"]
    if not heard or heard != tokens(" ".join(s["text"] for s in raw)):
        raise ValueError("Missing or inconsistent raw recognition.")
    expected = tokens(reference)
    errors = edits(expected, heard)
    raw_words = [w for segment in raw for w in segment.get("words", [])]
    if not raw_words:
        raise ValueError("Missing raw timing evidence.")
    return {"status": "measured", "word_errors": errors, "reference_words": len(expected),
            "wer": errors/len(expected), "token_sha256": fingerprint(heard),
            "raw_transcript_sha256": fingerprint(data["independent_text"]),
            "raw_timing_sha256": fingerprint(raw_words),
            "aligned_timing_sha256": fingerprint(data["word_segments"])}


def summarize(attempts):
    if len(attempts) != 3 or any(row["status"] != "measured" for row in attempts):
        return {"decision": "incomplete", "publication_approved": False}
    keys = ("token_sha256", "raw_transcript_sha256", "raw_timing_sha256", "aligned_timing_sha256")
    equal = {key: len({row[key] for row in attempts}) == 1 for key in keys}
    return {"decision": "identical_in_three_runs" if all(equal.values()) else "variation_observed",
            "equal": equal, "min_wer": min(a["wer"] for a in attempts),
            "max_wer": max(a["wer"] for a in attempts), "publication_approved": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--lyrics", required=True)
    parser.add_argument("--models", required=True)
    parser.add_argument("--model", choices=tuple(MODEL_SNAPSHOTS), default="base")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    model_id, revision = MODEL_SNAPSHOTS[args.model]
    audio, lyrics = Path(args.audio).resolve(strict=True), Path(args.lyrics).resolve(strict=True)
    if digest(audio) != ORIGINAL or digest(lyrics) != REFERENCE:
        raise ValueError("Authorized benchmark source changed.")
    root = Path(args.output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    reference = lyrics.read_text(encoding="utf-8-sig")
    mix = root / "speech-mix.wav"
    report = {"model": model_id, "revision": revision, "original_sha256": ORIGINAL,
              "reference_sha256": REFERENCE, "expected_mix_sha256": MIX,
              "configuration": {"device": "cpu", "compute_type": "int8", "cpu_threads": 2,
                                "beam_size": 5, "vad_enabled": False, "hotwords": None,
                                "condition_on_previous_text": False, "language": "de"},
              "runtime": {"python": platform.python_version(), "platform": platform.platform()},
              "attempts": [], "publication_approved": False, "human_timing_verified": False,
              "pronunciation_verified": False,
              "limitations": "Three same-runner attempts; no seed or threshold changes. Timing hashes measure repeat agreement, not human accuracy. Alignment weights are not pinned by this diagnostic."}
    def save():
        (root / "repeat-summary.json").write_text(json.dumps(report, indent=2, allow_nan=False),
                                                  encoding="utf-8")
    save()
    try:
        with (root / "prepare.log").open("w", encoding="utf-8") as log:
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(audio), "-vn",
                            "-ac", "2", "-ar", "44100", str(mix)], check=True,
                           stdout=log, stderr=subprocess.STDOUT, timeout=90)
        report["mix_sha256"] = digest(mix)
        if report["mix_sha256"] != MIX:
            raise ValueError("Decoded mix differs from prior recorded experiment.")
        from huggingface_hub import snapshot_download

        model = Path(snapshot_download(model_id, revision=revision, cache_dir=args.models))
        if model.name != revision:
            raise ValueError("Unexpected model revision.")
        weights = ("model.bin", "config.json", "tokenizer.json")
        report["model_file_sha256"] = {name: digest(model / name) for name in weights}
        save()
        for index in range(1, 4):
            started = time.monotonic()
            target = root / f"attempt-{index}.json"
            try:
                with (root / f"attempt-{index}.log").open("w", encoding="utf-8") as log:
                    subprocess.run([sys.executable, str(Path(__file__).with_name("cloud_recognize.py")),
                                    "--audio", str(mix), "--model", str(model), "--output", str(target),
                                    "--beam-size", "5", "--no-vad"], check=True,
                                   stdout=log, stderr=subprocess.STDOUT, timeout=240)
                if digest(mix) != MIX:
                    raise ValueError("Decoded input changed during repeat.")
                row = measure(json.loads(target.read_text(encoding="utf-8")), reference, MIX)
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
                row = {"status": "failed", "error_type": type(exc).__name__, "error": str(exc)}
            report["attempts"].append({"attempt": index, "elapsed_seconds": round(time.monotonic()-started, 3),
                                       **row})
            save()
        if any(digest(model / name) != sha for name, sha in report["model_file_sha256"].items()):
            raise ValueError("Model weights changed during repeat.")
        report["result"] = summarize(report["attempts"])
    except Exception as exc:  # noqa: BLE001 -- preserve QA preparation failure
        report["result"] = {"decision": "incomplete", "error_type": type(exc).__name__,
                            "error": str(exc), "publication_approved": False}
    finally:
        save()
        mix.unlink(missing_ok=True)
    return 0 if report["result"]["decision"] == "identical_in_three_runs" else 1


if __name__ == "__main__":
    raise SystemExit(main())
