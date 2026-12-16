"""Fixed, reference-blind Large-v3 song experiments; lexical diagnostics only."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

from vpp.song_alignment import _tokens
from vpp.song_consensus import agree

SAMPLE_RATE = 16000
CORE = 20
CONTEXT = 2
FILTER = "highpass=f=80,lowpass=f=7500,dynaudnorm=f=500:g=7:p=0.9:m=3"
DECODE_PROFILES = ("focus_original", "focus_original_beam8",
                   "focus_original_context", "focus_original_lexical_only")
CHANNEL_PROFILES = {"focus_left": 0, "focus_right": 1}
TEMPO_PROFILES = {"focus_slow": 0.95, "focus_fast": 1.05}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data, *, replace=False):
    """Serialize completely, then publish atomically in the destination directory."""
    payload = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".json-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            # Exclusive publication: never replace an earlier evidence file.
            os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def windows(duration):
    if not math.isfinite(duration) or not 0 < duration <= 90:
        raise ValueError("Expected audio duration in (0, 90].")
    for start in range(0, math.ceil(duration), CORE):
        end = min(start + CORE, duration)
        yield (max(0, start - CONTEXT), min(duration, end + CONTEXT), start, end)


def own_words(words, offset, core_start, core_end, window_duration):
    """Use fixed half-open time ownership, not reference words or WER."""
    result = []
    for word in words:
        start, end = float(word["start"]), float(word["end"])
        if (not math.isfinite(start) or not math.isfinite(end)
                or not 0 <= start < end <= window_duration + .1):
            raise ValueError("Invalid local word interval; chunk merge blocked.")
        start, end = start + offset, end + offset
        result.append({**word, "start": start, "end": end,
                       "selected": bool(core_start <= (start + end) / 2 < core_end)})
    return result


def decode_options(profile):
    return {"beam_size": 8 if profile == "focus_original_beam8" else 5,
            "condition_on_previous_text": profile == "focus_original_context",
            "word_timestamps": profile != "focus_original_lexical_only"}


def transcribe(model, signal, profile):
    segments, _ = model.transcribe(signal, language="de", task="transcribe",
                                   vad_filter=False, hotwords=None, **decode_options(profile))
    return [{"start": float(s.start), "end": float(s.end), "text": s.text,
             "words": [{"word": w.word, "start": float(w.start), "end": float(w.end),
                        "asr_probability": None if w.probability is None else float(w.probability)}
                       for w in (s.words or [])]}
            for s in segments]


def recognize(model, signal, path, profile):
    duration = len(signal) / SAMPLE_RATE
    chunks = []
    chunked = profile.endswith("_chunked")
    if chunked:
        selected = []
        for left, right, start, end in windows(duration):
            raw = transcribe(model, signal[round(left*SAMPLE_RATE):round(right*SAMPLE_RATE)], profile)
            words = [word for segment in raw for word in segment["words"]]
            if _tokens(" ".join(s["text"] for s in raw)) != _tokens(" ".join(w["word"] for w in words)):
                raise ValueError("Chunk words do not preserve ASR text; merge blocked.")
            owned = own_words(words, left, start, end, right-left)
            chunks.append({"window_start": left, "window_end": right,
                           "core_start": start, "core_end": end,
                           "raw_segments": raw, "words": owned})
            selected.extend(w["word"].strip() for w in owned if w["selected"])
        text = " ".join(selected)
        raw = []
    else:
        raw = transcribe(model, signal, profile)
        text = " ".join(s["text"] for s in raw)
    return {"profile": profile, "audio_sha256": sha(path), "source_duration_seconds": duration,
            "recognition_mode": "unprompted", "hotwords": None, **decode_options(profile),
            "compute_type": "float32" if profile == "focus_original_float32" else "int8",
            "vad_filter": False, "vad_parameters": None,
            "chunk_profile": {"core_seconds": CORE, "context_seconds": CONTEXT} if chunked else None,
            "chunks": chunks, "raw_segments": raw, "independent_text": text,
            "recognition_status": "recognized" if _tokens(text) else "empty",
            "alignment_status": "not_performed", "publication_approved": False,
            "limitations": "Fixed time ownership reduces overlapping-window duplication; boundary jitter may still cause lexical errors. No verified timing."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--lyrics", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--decode-study", action="store_true",
                        help="Original mix only: baseline and three fixed decoding variations")
    parser.add_argument("--channel-study", action="store_true",
                        help="Compare stereo channels and float32 inference against the mono baseline")
    parser.add_argument("--tempo-study", action="store_true",
                        help="Compare mild pitch-preserving speed changes and conservative agreement")
    args = parser.parse_args()
    if sum((args.decode_study, args.channel_study, args.tempo_study)) > 1:
        parser.error("Select one study.")
    from faster_whisper import WhisperModel
    from faster_whisper.audio import decode_audio
    from huggingface_hub import snapshot_download

    audio = Path(args.audio).resolve(strict=True)
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = out / "speech-mix.wav"
    filtered = out / "filtered-mix.wav"
    summary = {"reference": Path(args.lyrics).read_text(encoding="utf-8-sig").strip(),
               "publication_approved": False, "human_listening_verified": False, "stages": {}}
    stages = summary["stages"]
    failures = []

    def stage(name, action):
        try:
            stages[name] = {"status": "completed", "evidence": action()}
            print(name, "completed", flush=True)
            return True
        except Exception as exc:  # noqa: BLE001 -- retain diagnostics and block acceptance
            stages[name] = {"status": "failed", "error_type": type(exc).__name__, "error": str(exc)}
            failures.append(name)
            print(name, "failed", type(exc).__name__, str(exc), flush=True)
            return False
        finally:
            write(out / "cloud-summary.json", summary, replace=True)

    def convert():
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(audio),
                        "-vn", "-ac", "2", "-ar", "44100", str(source)], check=True, timeout=90)
        return {"original_sha256": sha(audio), "sha256": sha(source)}

    if not stage("fixture", convert):
        return 1
    signal = decode_audio(str(source), sampling_rate=SAMPLE_RATE)
    duration = len(signal) / SAMPLE_RATE
    if not 0 < duration <= 90:
        raise ValueError("Unsupported duration.")

    def preprocess():
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(source),
                        "-af", FILTER, "-ac", "1", "-ar", "16000", str(filtered)],
                       check=True, timeout=90)
        filtered_signal = decode_audio(str(filtered), sampling_rate=SAMPLE_RATE)
        if abs(len(filtered_signal) - len(signal)) > SAMPLE_RATE * .02:
            raise ValueError("Filtering changed timeline.")
        return {"sha256": sha(filtered), "input_sha256": sha(source), "filter": FILTER,
                "duration_seconds": len(filtered_signal)/SAMPLE_RATE}

    filtered_ok = False if args.decode_study or args.channel_study or args.tempo_study else stage("preprocess", preprocess)
    snapshot = Path(snapshot_download("Systran/faster-whisper-large-v3",
                                     allow_patterns=["model.bin", "config.json", "tokenizer.json",
                                                     "vocabulary.*", "preprocessor_config.json"]))
    if not re.fullmatch(r"[0-9a-f]{40}", snapshot.name):
        raise ValueError("Model revision not recorded.")
    summary["model"] = {"id": "Systran/faster-whisper-large-v3", "revision": snapshot.name,
                        "device": "cpu", "compute_type": "int8"}
    model = WhisperModel(str(snapshot), device="cpu", compute_type="int8",
                         cpu_threads=2, local_files_only=True)
    profiles = ([(name, source, signal) for name in DECODE_PROFILES] if args.decode_study
                else [("focus_original", source, signal), ("focus_original_chunked", source, signal)])
    if args.channel_study:
        profiles = [("focus_original", source, signal)]
        for name, channel in CHANNEL_PROFILES.items():
            channel_path = out / (name.removeprefix("focus_") + "-mix.wav")

            def extract_channel(channel=channel, channel_path=channel_path):
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(source),
                                "-af", f"pan=mono|c0=c{channel}", "-ar", "16000", str(channel_path)],
                               check=True, timeout=90)
                samples = decode_audio(str(channel_path), sampling_rate=SAMPLE_RATE)
                if abs(len(samples) - len(signal)) > SAMPLE_RATE * .02:
                    raise ValueError("Channel extraction changed timeline.")
                return {"sha256": sha(channel_path), "input_sha256": sha(source),
                        "channel": channel, "duration_seconds": len(samples)/SAMPLE_RATE}

            if stage(name + "_input", extract_channel):
                profiles.append((name, channel_path, decode_audio(str(channel_path), sampling_rate=SAMPLE_RATE)))
    if args.tempo_study:
        profiles = [("focus_original", source, signal)]
        for name, factor in TEMPO_PROFILES.items():
            tempo_path = out / (name.removeprefix("focus_") + "-mix.wav")

            def extract_tempo(factor=factor, tempo_path=tempo_path):
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(source),
                                "-af", f"atempo={factor}", "-ac", "1", "-ar", "16000", str(tempo_path)],
                               check=True, timeout=90)
                samples = decode_audio(str(tempo_path), sampling_rate=SAMPLE_RATE)
                if abs(len(samples)/SAMPLE_RATE - duration/factor) > .3:
                    raise ValueError("Unexpected tempo duration.")
                return {"sha256": sha(tempo_path), "input_sha256": sha(source),
                        "factor": factor, "duration_seconds": len(samples)/SAMPLE_RATE}

            if stage(name + "_input", extract_tempo):
                profiles.append((name, tempo_path, decode_audio(str(tempo_path), sampling_rate=SAMPLE_RATE)))
    if filtered_ok:
        processed = decode_audio(str(filtered), sampling_rate=SAMPLE_RATE)
        profiles += [("focus_filtered", filtered, processed), ("focus_filtered_chunked", filtered, processed)]

    def run_profile(active_model, name, path, samples):
        data = recognize(active_model, samples, path, name)
        folder = "whisperx-" + name.replace("_", "-")
        write(out / folder / (path.stem + ".json"), data)
        if data["recognition_status"] != "recognized":
            raise ValueError("Empty recognition.")
        return {"observed_words": len(_tokens(data["independent_text"]))}

    for name, path, samples in profiles:
        stage(name, lambda name=name, path=path, samples=samples: run_profile(model, name, path, samples))
    if args.tempo_study:
        def consensus_profile():
            names = ("focus_original", "focus_slow", "focus_fast")
            inputs = []
            for name in names:
                if stages.get(name, {}).get("status") != "completed":
                    raise ValueError("Consensus input incomplete.")
                stem = "speech-mix" if name == "focus_original" else name.removeprefix("focus_") + "-mix"
                report = out / ("whisperx-" + name.replace("_", "-")) / (stem + ".json")
                inputs.append(json.loads(report.read_text(encoding="utf-8"))["independent_text"])
            result = agree(*inputs)
            data = {"profile": "focus_consensus", "audio_sha256": sha(source),
                    "recognition_mode": "unprompted", "hotwords": None, "vad_filter": False,
                    "vad_parameters": None, "beam_size": 5, "chunk_profile": None,
                    "alignment_status": "not_performed", "publication_approved": False,
                    "recognition_status": "recognized" if _tokens(result["text"]) else "empty",
                    "independent_text": result["text"], "consensus_changes": result["changes"],
                    "consensus_inputs": list(names), "timing_transfer_permitted": False}
            write(out / "whisperx-focus-consensus" / "speech-mix.json", data)
            if not _tokens(result["text"]):
                raise ValueError("Empty consensus.")
            return {"observed_words": len(_tokens(result["text"])), "changes": len(result["changes"])}

        stage("focus_consensus", consensus_profile)
    if args.channel_study:
        # Drop INT8 weights before loading float32 to bound peak memory.
        model = None

        def float32_profile():
            precise_model = WhisperModel(str(snapshot), device="cpu", compute_type="float32",
                                         cpu_threads=2, local_files_only=True)
            return run_profile(precise_model, "focus_original_float32", source, signal)

        stage("focus_original_float32", float32_profile)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
