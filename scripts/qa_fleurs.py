"""Bounded QA-only FLEURS German read-speech evaluation; no audio/text publication."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import platform
import time
from pathlib import Path

from scripts.eval_song_artifact import edits, tokens
from scripts.qa_repeat_recognition import MODEL_SNAPSHOTS, digest, fingerprint

DATASET = "google/fleurs"
REVISION = "0b98f0538af50329c9b336824d7d697c594b9c26"
PARQUET = "de_de/test-00000-of-00001.parquet"
DATA_SHA = "3b40c214cabd603f1ddbf3da0499f7780975d6c56b75240f07a8990dbb7a6c07"
COUNT = 10


def select_rows(rows):
    """Select the first ten distinct sentence IDs in immutable parquet order, before inference."""
    chosen, seen = [], set()
    for row in rows:
        sentence = row["id"]
        if sentence in seen:
            continue
        reference = tokens(row["transcription"])
        audio = row["audio"]["bytes"]
        if not reference or not isinstance(audio, bytes) or not 0 < len(audio) <= 32*1024*1024:
            raise ValueError("Invalid preselected sample; do not replace it.")
        seen.add(sentence)
        chosen.append((reference, audio, {
            "position": len(chosen)+1,
            "sentence_id_sha256": fingerprint(sentence),
            "audio_sha256": hashlib.sha256(audio).hexdigest(),
            "reference_sha256": fingerprint(reference),
            "reference_words": len(reference),
        }))
        if len(chosen) == COUNT:
            return chosen
    raise ValueError("Incomplete fixed cohort.")


def summarize(rows):
    measured = [r for r in rows if r["status"] == "measured"]
    complete = len(rows) == COUNT and len(measured) == COUNT
    n = sum(r["reference_words"] for r in rows)
    errors = sum(r["word_errors"] for r in measured)
    return {"status": "complete" if complete else "incomplete",
            "expected_samples": COUNT, "measured_samples": len(measured),
            "reference_words": n, "word_errors": errors if complete else None,
            "micro_wer": errors/n if complete and n else None,
            "target_met": complete and n > 0 and 100*errors <= 5*n,
            "measured_wall_seconds": round(sum(r["wall_seconds"] for r in rows), 6),
            "measured_process_cpu_seconds": round(sum(r["cpu_seconds"] for r in rows), 6),
            "human_timing_verified": False, "pronunciation_verified": False,
            "financial_claim_verified": False, "publication_approved": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--cache", required=True)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    report = {
        "dataset": DATASET, "dataset_revision": REVISION, "dataset_file": PARQUET,
        "expected_dataset_sha256": DATA_SHA, "license": "CC-BY-4.0",
        "attribution": "FLEURS, Conneau et al., Google (2022), https://huggingface.co/datasets/google/fleurs",
        "selection": "First ten distinct sentence IDs in fixed test parquet order; no replacement.",
        "normalization": "Published transcription column and independent NFC/lowercase lexical tokenizer.",
        "configuration": {"language": "de", "device": "cpu", "compute_type": "int8",
                          "cpu_threads": 2, "beam_size": 5, "vad_filter": False,
                          "condition_on_previous_text": False, "hotwords": None},
        "runtime": {"python": platform.python_version(), "platform": platform.platform()},
        "rows": [], "publication_approved": False,
        "limitations": "Ten read-speech samples only. No training-set exclusion guarantee, human timing, phoneme grading, customer cost or generalization claim.",
    }

    def save():
        (out / "fleurs-summary.json").write_text(
            json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")

    save()
    try:
        import pyarrow.parquet as pq
        from faster_whisper import WhisperModel
        from huggingface_hub import hf_hub_download, snapshot_download

        data = Path(hf_hub_download(DATASET, PARQUET, repo_type="dataset", revision=REVISION,
                                    cache_dir=str(Path(args.cache) / "dataset")))
        report["dataset_sha256"] = digest(data)
        if report["dataset_sha256"] != DATA_SHA:
            raise ValueError("Dataset bytes differ from pinned file.")
        parquet = pq.ParquetFile(data)
        rows = (row for batch in parquet.iter_batches(batch_size=16,
                columns=["id", "transcription", "audio"]) for row in batch.to_pylist())
        selected = select_rows(rows)
        report["cohort"] = [meta for _, _, meta in selected]
        report["cohort_sha256"] = fingerprint(report["cohort"])
        save()
        model_id, revision = MODEL_SNAPSHOTS["large-v3"]
        model_path = Path(snapshot_download(model_id, revision=revision,
                                           cache_dir=str(Path(args.cache) / "models")))
        if model_path.name != revision:
            raise ValueError("Unexpected model revision.")
        weights = ("model.bin", "config.json", "tokenizer.json")
        report["model"] = {"id": model_id, "revision": revision,
                           "file_sha256": {name: digest(model_path / name) for name in weights}}
        save()
        model = WhisperModel(str(model_path), device="cpu", compute_type="int8",
                             cpu_threads=2, local_files_only=True)
        for reference, audio, metadata in selected:
            wall, cpu = time.monotonic(), time.process_time()
            try:
                segments, info = model.transcribe(io.BytesIO(audio), language="de", task="transcribe",
                    beam_size=5, vad_filter=False, condition_on_previous_text=False,
                    hotwords=None, word_timestamps=True)
                raw = list(segments)
                text = " ".join(s.text for s in raw)
                words = tokens(text)
                timings = [{"word": w.word, "start": w.start, "end": w.end}
                           for s in raw for w in (s.words or [])]
                row = {"status": "measured", "word_errors": edits(reference, words),
                       "recognized_words": len(words), "token_sha256": fingerprint(words),
                       "raw_timing_sha256": fingerprint(timings),
                       "duration_seconds": float(info.duration)}
            except Exception as exc:  # noqa: BLE001 -- retain every preselected failure
                row = {"status": "failed", "error_type": type(exc).__name__}
            report["rows"].append({**metadata, **row,
                "wall_seconds": round(time.monotonic()-wall, 6),
                "cpu_seconds": round(time.process_time()-cpu, 6)})
            save()
        if any(digest(model_path / name) != sha
               for name, sha in report["model"]["file_sha256"].items()):
            raise ValueError("Model files changed during evaluation.")
        report["result"] = summarize(report["rows"])
    except Exception as exc:  # noqa: BLE001 -- no raw dataset text or filesystem paths in diagnostics
        report["result"] = {"status": "incomplete", "error_type": type(exc).__name__,
                            "publication_approved": False}
    save()
    return 0 if report["result"].get("target_met") else 1


if __name__ == "__main__":
    raise SystemExit(main())
