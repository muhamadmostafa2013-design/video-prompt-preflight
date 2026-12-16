"""Cloud acoustic smoke: real inference on a disclosed synthetic German speech fixture."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from vpp.acoustic_models import LocalGermanCTC, phoneme_evidence
from vpp.extended_quality import pronunciation_review
from vpp.reference_alignment import reference_align
from vpp.singing_accuracy import TOPIC_TERMS, compare_boundaries, score_candidate
from vpp.song_alignment import _duration
from vpp.song_validation import inspect_track, vocal_energy
from vpp.waveform import waveform

REFERENCE = "Ein Nomen und ein Verb. Ich muss eine Entscheidung treffen."


def run(command, logfile, *, env=None, timeout=900):
    with logfile.open("w", encoding="utf-8") as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT,
                       env=env, timeout=timeout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--models", required=True)
    parser.add_argument("--accuracy", action="store_true", help="Compare free and vocabulary-biased recognition")
    parser.add_argument("--benchmark", action="store_true", help="Large-v3 and alternate CTC comparison")
    parser.add_argument("--compare-no-vad", action="store_true",
                        help="Separate unprompted original-mix diagnostic")
    parser.add_argument("--song-diagnostics", action="store_true",
                        help="Independent fixed VAD and beam-search comparisons on a real song")
    parser.add_argument("--audio", help="Authorized local recording, never downloaded from an arbitrary URL")
    parser.add_argument("--lyrics", help="Confirmed full sung text for the recording")
    parser.add_argument("--phoneme-model", help="Local Wav2Vec2 phoneme model directory")
    parser.add_argument("--phoneme-audio", help="Short local audio segment (up to 30 seconds)")
    parser.add_argument("--phoneme-reference", help="Teacher-approved source-bound phone variants JSON")
    args = parser.parse_args()
    if args.accuracy and (not args.audio or not args.benchmark):
        parser.error("--accuracy requires --audio, --lyrics and --benchmark")
    if args.song_diagnostics and not args.audio:
        parser.error("--song-diagnostics requires an authorized recording")
    if args.compare_no_vad and not args.audio:
        parser.error("--compare-no-vad requires an authorized recording")
    phone_inputs = (args.phoneme_model, args.phoneme_audio, args.phoneme_reference)
    if any(phone_inputs) and not all(phone_inputs):
        parser.error("Provide all three phoneme inputs together")
    if bool(args.audio) != bool(args.lyrics):
        parser.error("--audio and --lyrics must be provided together")
    reference = Path(args.lyrics).read_text(encoding="utf-8-sig").strip() if args.lyrics else REFERENCE
    if not reference:
        parser.error("Reference must not be empty")
    out = Path(args.output).resolve()
    models = Path(args.models).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {"fixture_type": "user_supplied_recording" if args.audio else "synthetic_german_speech_with_tone_not_singing",
              "reference": reference, "publication_approved": False,
              "human_listening_verified": False, "stages": {}}
    source = out / "speech-mix.wav"
    lyrics = out / "reference.txt"
    lyrics.write_text(reference, encoding="utf-8")
    whisper_id = "Systran/faster-whisper-large-v3" if args.benchmark else "Systran/faster-whisper-base"
    ctc_ids = ["aware-ai/wav2vec2-base-german"]
    if args.benchmark:
        ctc_ids.append("oliverguhr/wav2vec2-base-german-cv9")
    vocals = out / "separated" / "htdemucs" / source.stem / "vocals.wav"

    def stage(name, action):
        started = time.monotonic()
        try:
            data = action()
            report["stages"][name] = {"status": "completed", "evidence": data}
            return True
        except Exception as exc:  # noqa: BLE001 -- persist failed cloud stages
            report["stages"][name] = {"status": "failed", "error_type": type(exc).__name__,
                                      "error": str(exc)}
            return False
        finally:
            report["stages"][name]["elapsed_seconds"] = round(time.monotonic()-started, 3)
            print(name, report["stages"][name]["status"], report["stages"][name]["elapsed_seconds"], flush=True)
            (out / "cloud-summary.json").write_text(json.dumps(report, ensure_ascii=False,
                indent=2, allow_nan=False), encoding="utf-8")

    def fixture():
        if args.audio:
            path = Path(args.audio).resolve(strict=True)
            duration = _duration(path)
            if duration > 90:
                raise ValueError("Full reference benchmark supports recordings up to 90 seconds.")
            run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "2",
                 "-ar", "44100", str(source)], out / "ffmpeg.log")
            return {"sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                    "original_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "duration_seconds": _duration(source)}
        run(["espeak-ng", "-v", "de", "-s", "140", "-w", str(out / "speech.wav"), REFERENCE],
            out / "speech.log")
        run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(out / "speech.wav"),
             "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=44100",
             "-filter_complex", "[1:a]volume=0.04[b];[0:a][b]amix=inputs=2:duration=first:normalize=0",
             "-ac", "2", "-ar", "44100", str(source)], out / "ffmpeg.log")
        return {"sha256": hashlib.sha256(source.read_bytes()).hexdigest()}

    def download():
        from huggingface_hub import snapshot_download
        records = []
        def fetch(model_id, folder, required, patterns=None):
            # Cache-only first; incomplete directories are never treated as hits.
            try:
                snapshot = Path(snapshot_download(model_id, cache_dir=models / "hub",
                                                  local_files_only=True, allow_patterns=patterns))
                if not all((snapshot / name).is_file() and (snapshot / name).stat().st_size
                           for name in required):
                    raise ValueError("Incomplete cached snapshot.")
                hit = True
            except (OSError, ValueError):
                snapshot = Path(snapshot_download(model_id, cache_dir=models / "hub",
                                                  allow_patterns=patterns))
                hit = False
            if not all((snapshot / name).is_file() and (snapshot / name).stat().st_size
                       for name in required):
                raise ValueError("Required model files missing: " + model_id)
            records.append({"id": model_id, "revision": snapshot.name,
                            "local_cache_hit": hit})
            if folder.is_symlink():
                folder.unlink()
            folder.symlink_to(snapshot.resolve(), target_is_directory=True)
        fetch(whisper_id, models / "whisper", ["model.bin", "config.json", "tokenizer.json"])
        for i, model_id in enumerate(ctc_ids):
            fetch(model_id, models / f"ctc-{i}", ["config.json", "model.safetensors",
                  "preprocessor_config.json", "vocab.json"], ["*.json", "model.safetensors"])
        return {"whisper": whisper_id, "ctc": ctc_ids, "snapshots": records}

    def separate():
        run([sys.executable, "-m", "demucs", "-n", "htdemucs", "-d", "cpu", "-j", "1",
             "--segment", "5", "--shifts", "0", "--two-stems", "vocals",
             "-o", str(out / "separated"), str(source)], out / "demucs.log")
        if not vocals.is_file() or not vocals.stat().st_size:
            raise ValueError("No separated vocals produced.")
        return {"vocals_sha256": hashlib.sha256(vocals.read_bytes()).hexdigest()}

    quiet = []

    def analyze_energy():
        data = vocal_energy(vocals)
        if abs(data["duration_seconds"] - _duration(source)) > .15:
            raise ValueError("Separated vocal duration differs from source.")
        quiet.extend(data["quiet_intervals"])
        return data

    candidates = {}

    def whisper(audio, label, *, hotwords=None, beam_size=5, vad_filter=True, relaxed_vad=False):
        folder = out / f"whisperx-{label}"
        target = folder / f"{audio.stem}.json"
        if target.exists() or target.is_symlink():
            raise FileExistsError("Use a fresh recognition output directory.")
        command = [sys.executable, str(Path(__file__).with_name("cloud_recognize.py")),
                   "--audio", str(audio), "--model", str(models / "whisper"),
                   "--output", str(target), "--beam-size", str(beam_size)]
        if hotwords:
            command += ["--hotwords", hotwords]
        if not vad_filter:
            command.append("--no-vad")
        if relaxed_vad:
            command.append("--relaxed-vad")
        try:
            run(command, out / f"whisperx-{label}.log")
        except subprocess.CalledProcessError as exc:
            if exc.returncode in (2, 3) and target.is_file():
                failure = json.loads(target.read_text(encoding="utf-8"))
                if exc.returncode == 2 and failure.get("recognition_status") == "empty":
                    raise ValueError("Empty independent ASR result; raw evidence preserved.") from exc
                if exc.returncode == 3 and failure.get("alignment_status") == "failed":
                    raise ValueError("Alignment failed; independent lexical evidence preserved.") from exc
            raise
        data = json.loads(target.read_text(encoding="utf-8"))
        words = data.get("word_segments", [])
        timed = [w for w in words if isinstance(w.get("start"), (int, float)) and
                 isinstance(w.get("end"), (int, float)) and w["end"] > w["start"] >= 0]
        if not words:
            raise ValueError("Recognizer did not emit independent words.")
        candidates[label] = data
        return {"word_count": len(words), "timed_word_count": len(timed),
                "accuracy": score_candidate(reference, data, _duration(audio), quiet),
                "backend": data["backend"], "vad": data["vad"],
                "diagnostics": inspect_track(words, _duration(audio), quiet, reference=reference)}

    def ctc(audio, index, label):
        data = LocalGermanCTC(models / f"ctc-{index}").transcribe(audio)
        (out / f"ctc-{index}-{label}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2,
                                                 allow_nan=False), encoding="utf-8")
        if not data.get("words"):
            raise ValueError("CTC emitted no words.")
        return {"word_count": len(data["words"]), "timing_valid": data["timing_valid"],
                "diagnostics": inspect_track(data["words"], _duration(audio), quiet, reference=reference)}

    os.environ.setdefault("OMP_NUM_THREADS", "2")
    os.environ.setdefault("MKL_NUM_THREADS", "2")
    if not stage("fixture", fixture):
        return 1
    stage("waveform", lambda: waveform(source))
    downloaded = stage("model_downloads", download)
    if downloaded:
        separated = stage("demucs", separate)
        if separated:
            stage("vocal_energy", analyze_energy)
            stage("whisperx", lambda: whisper(vocals, "vocals"))
        stage("ctc", lambda: ctc(source, 0, "original"))
        # Original-mix inference has no dependency on the vocal separator.
        stage("whisper_original", lambda: whisper(source, "original"))
        if args.compare_no_vad:
            stage("whisper_original_no_vad", lambda: whisper(source, "original-no-vad", vad_filter=False))
        if args.song_diagnostics:
            stage("whisper_original_relaxed_vad", lambda: whisper(source, "original-relaxed-vad", relaxed_vad=True))
            if separated:
                stage("whisper_vocals_no_vad", lambda: whisper(vocals, "vocals-no-vad", vad_filter=False))
                stage("whisper_vocals_no_vad_beam8", lambda: whisper(
                    vocals, "vocals-no-vad-beam8", vad_filter=False, beam_size=8))
        if args.benchmark and separated:
            stage("reference_align", lambda: reference_align(vocals, lyrics))
            if args.accuracy:
                for audio, label in ((source, "original"), (vocals, "vocals")):
                    stage(f"biased_{label}", lambda audio=audio, label=label: whisper(
                        audio, label+"-biased", hotwords="; ".join(TOPIC_TERMS)))
                def compare():
                    duration = _duration(source)
                    comparisons = {}
                    for mode, a, b in (("free", "original", "vocals"),
                                       ("biased", "original-biased", "vocals-biased")):
                        missing = [label for label in (a, b) if label not in candidates]
                        comparisons[mode] = (
                            {"status": "blocked_missing_candidates", "missing": missing, "rows": []}
                            if missing else compare_boundaries(candidates[a], candidates[b], duration, reference)
                        )
                    return comparisons
                stage("timing_comparison", compare)
            for i in range(len(ctc_ids)):
                stage(f"ctc_{i}_vocals", lambda i=i: ctc(vocals, i, "vocals"))
                if i:
                    stage(f"ctc_{i}_original", lambda i=i: ctc(source, i, "original"))
    if all(phone_inputs):
        stage("phoneme_review", lambda: pronunciation_review(
            json.loads(Path(args.phoneme_reference).read_text(encoding="utf-8-sig")),
            phoneme_evidence(args.phoneme_audio, args.phoneme_model)))
    required = ("fixture", "waveform", "model_downloads", "demucs", "vocal_energy", "whisperx", "whisper_original", "ctc")
    if args.benchmark:
        required += ("whisper_original", "vocal_energy", "reference_align", "ctc_0_vocals",
                     "ctc_1_vocals", "ctc_1_original")
    if args.compare_no_vad:
        required += ("whisper_original_no_vad",)
    if args.song_diagnostics:
        required += ("whisper_original_relaxed_vad", "whisper_vocals_no_vad",
                     "whisper_vocals_no_vad_beam8")
    if args.accuracy:
        required += ("biased_original", "biased_vocals", "timing_comparison")
    if all(phone_inputs):
        required += ("phoneme_review",)
    return 0 if all(report["stages"].get(name, {}).get("status") == "completed"
                    for name in required) else 1


if __name__ == "__main__":
    raise SystemExit(main())
