# VPP v0.7 experimental intelligence workflow

All outputs remain review-only. No generation, upload or paid calls are performed by these commands.

- `consensus --audio source.mp3 --tracks first.json second.json`: source-bound word tracks with backend, family, model, audio_sha256 and words (word/start/end seconds). Requires at least two declared families, identical word order and bounded all-pair timing spread. WhisperX and faster-whisper are both Whisper family. Metadata cannot establish independent provenance. Agreement is never ground truth.
- `guarded-repair --audio source.mp3 --lyrics de.txt --srt old.srt --alignment-run align --tracks other.json --output review`: one bounded repair/recheck only if agreement and existing acoustic evidence agree. Writes review-only SRT, JSON and offline HTML. No automatic video publication.
- `phoneme-review file.json`: reference/observed explicit phone arrays; phone edit rate, not acoustic pronunciation inference.
- `av-review file.json`: srt local path, duration and scenes (id/start/end/required_phrases); lexical timing containment, not actual lip sync or identity.
- `education-qa file.json`: existing song spec plus curriculum.objective and approved_vocabulary; teacher-curated vocabulary review, not general CEFR certification.
- `cost-plan file.json`: budget_cents, scenes (id/status/regenerate_cents; statuses ok, subtitle_only, visual_failed, unknown). Estimates and selective repair planning only.
- `model-route file.json`: task, memory_mb, candidates (id/task/local/weights_verified/benchmark_comparable/required_memory_mb/benchmark_loss). Explicit metadata; no network or paid fallback.
- `risk-report file.json`: category and records (id/category/failed); min 30 observations, descriptive rate and Wilson interval, not a calibrated predictor.
- `prompt-mutate --seed 20261124 --trials 600`: reproducible supported-pattern mutation tests.
- `quality-dashboard report.json -o report.html`: offline escaped report viewer with no scripts or external resources. Does not overwrite files.

Full automatic phoneme recognition, lip-sync detection, character continuity, learned grammar/semantic assessment, calibrated prediction and UI integration with all model runners require independent datasets and validation. No real-song validation is implied by unit tests. Keep private recordings/reports local. Do not treat declared model family or hashes as proof of provenance.

## Optional independent acoustic models

`vpp ctc-evidence sample.mp3 --model-dir /local/german-ctc` uses a Wav2Vec2 CTC model (e.g. aware-ai/wav2vec2-base-german) with word timestamps and a 300-second bound. Explicit local safetensors, FFmpeg and Transformers/Torch required. The public model smoke also attempts this backend on the same three public FLEURS clips and compares the evidence to faster-whisper. Expect disagreements: a blocked consensus is useful evidence, not an integration failure. Raw invalid CTC intervals are retained with timing_issues, and are blocked from repair; textual WER is reported separately.

`vpp phoneme-evidence short.wav --model-dir /local/phoneme-ctc` requires a trusted local Wav2Vec2 phoneme tokenizer configuration and safetensors weights, max 30 seconds. It returns CTC phone labels; no automatic IPA pronunciation correctness, accent grading or time-alignment approval. The public smoke attempts the upstream phoneme model's safetensors conversion (refs/pr/4, published weight SHA-256 verified). Successful execution is distinct from pronunciation accuracy; check CI results. Do not load arbitrary pickle or remote model code.

## Appearance continuity and dashboard

Optional scene `appearance` object: group, expected, alternatives. Use explicit whole-frame costume, prop and art-style descriptions, not person identity or face matching. CLIP compares these labels independently per sampled frame and flags ambiguous or inconsistent groups. The result remains a review signal. The local report viewer provides summary metrics and expandable evidence without JavaScript or network connections. It is not a model execution web server.

## One-command local project runner

Copy and adapt `examples/quality_project.json` inside your local project directory (all manifest input paths must resolve within that directory). First run align-song using the same exact audio/video; pre-download local models. Then run `vpp quality-run project.json -o review-run`. It records each requested stage separately, refuses missing semantic/consensus evidence, and writes JSON + dashboard. Set render and clean_source true only for a clean source with no baked-in subtitles; missing/failed stages block rendering. The runner never claims publication approval and doesn't invoke provider APIs. Optional preflight, song_spec, cost_spec, whisper_model, phoneme_model/phoneme_audio and independent_tracks inputs are documented by the manifest field names. Some stages can be computationally heavy; this is CLI integration, not a hosted model execution GUI.

The unified runner additionally blocks rendering when sampled scene or appearance descriptions disagree or are ambiguous, or when repaired caption intervals do not satisfy the declared scene manifest. This is a conservative review gate, not proof of semantic correctness or lip-sync.

The CTC adapter normalizes real numeric scalars to native Python floats without changing their numeric values. This prevents NumPy scalar types from being misclassified as missing timestamps. Actual interval/order/text failures still block repair. The public smoke compares two German CTC checkpoints on identical FLEURS clips; same-family checkpoints do not count as independent families. These three clips are insufficient for model selection in production.

## Cross-component audit

Run `vpp integration-simulate --seed 20261124 --trials 1200`. Twelve categories include clean controls, source mismatch, missing words, timing disagreement, duration overrun, shared family, invalid boundaries, scene mismatch, ambiguous visual score, insufficient budget, remote-only routing and inadequate risk sample. CI uses three seeds (3,600 new cases), in addition to the earlier 3,600 timing/prompt cases. Inputs are synthetic, not production accuracy. Whisper and CTC normalize model numeric scalars without guessing timestamps; source duration constrains guarded repair. JSON report inputs reject duplicate keys and non-finite constants; the unified runner blocks invalid stage results and non-boolean render options. Unknown-scene costs are not claimed as savings.

The encoded project pipeline regression exercises actual FFmpeg decode, repair, mux, stream preservation and dashboard creation with controlled synthetic model evidence (CLIP mocked). It also proves mismatched audio and inconsistent scene phrases prevent final rendering. The shared strict JSON reader also rejects overflowing exponent numbers and is applied to alignment evidence loading. This is not an end-to-end real singing accuracy test.


## Acoustic cue drift diagnostic (experimental)

`vpp acoustic-review --audio source.mp4 --srt old.srt --evidence track.json --tolerance-ms 150 -o acoustic-audit` now includes a per-cue `cue-drift.csv` and JSON summary. Positive errors mean the caption boundary is later than the acoustic candidate; negative errors mean earlier. MAE, nearest-rank p95 and maximum are computed only across measured boundaries. A cue receives no numerical estimate when any word is missing, ambiguous, invalid, noncontiguous, or its screen interval exceeds the declared evidence duration. Unmeasured cues are counted explicitly; zero measured cues yields null metrics, not zero error. Thresholds are engineering heuristics. The audio hash binds the supplied evidence to the source bytes, not the truth of its declared timing or model. These diagnostics are for listening review only; no SRT modifications, automatic repair, model accuracy or publication approval. The existing subtitle-sync/consensus gate remains the separate repair path.

### Unified project integration

Set `"acoustic_drift_review": true` in the project manifest to include a separate source-bound acoustic drift report per supplementary track in `project-report.json` and the offline dashboard. Optional `"acoustic_drift_tolerance_ms": 150` is an integer between 0 and 5000; it is separate from the consensus repair tolerance. An unavailable or malformed requested track blocks the requested workflow; a measured timing deviation is a diagnostic, not a repair approval or a substitute for the consensus gate. No new model execution or paid API is introduced by this option. Existing manifests are unchanged by default. Review the original captions, not the repaired captions, in these per-track diagnostics.

### Acoustic report readability and automation contract

The offline project dashboard now displays per-track caption drift tables, with signed millisecond errors and explicit missing measurements. Model labels and caption text are HTML-escaped. No scripts, external resources or automatic publication are enabled. The `consensus` command exits 2 for blocked evidence and 3 for review agreement; callers must still inspect the report and obtain human listening review.


## Quality Studio (interactive browser prototype)

From the repository root run `python -m http.server 8765 --bind 127.0.0.1 --directory web` and open `http://127.0.0.1:8765/quality-studio.html` (or follow the Director's Room link). Select a playable local MP4/WebM, original plain UTF-8 SRT (German first, optional Arabic on following lines) and optionally an acoustic-review JSON or quality-run project-report.json with acoustic_drift_review enabled. The browser uses SHA-256 on the original file bytes. Acoustic evidence is linked only when the chosen video itself was the original audio input and the exact original SRT hash matches; separate extracted audio files intentionally cannot be linked by this prototype. Visual evidence is linked only if the stage carries the exact video SHA-256. Hashes detect mismatches; they do not prove evidence truth. Browser hashing is bounded to 256 MiB video and 4 MiB SRT/report; larger media may still be played manually but its evidence remains unbound.

Click a cue to seek to its screen time, inspect candidate words, seek a measured audio boundary, or filter flagged/unmeasured original cues. Manually edit the start/end milliseconds, reset, and preview the draft captions over time. All evidence measurements refer to original captions, not updated drafts. Export requires valid nonoverlapping intervals inside the video plus explicit review acknowledgement, and writes a new REVIEW_ONLY.srt; German and Arabic lines are preserved. No automatic timing adoption, video rendering, model execution, network requests or publication approval is performed in the browser. Refreshing the page discards unsaved edits. The existing local CLI remains the separate consensus-gated model/repair engine.

Chromium acceptance covers a real encoded WebM fixture, source hash checks, seeking, edit/export, rejection of overlaps, and narrow viewport. Model reports are synthetic fixtures. Independent acoustic validation on actual German singing, teacher-confirmed pronunciation, and browser-to-local-model orchestration are still required before commercial release.

### Draft timing diagnostics

The playback timeline and playhead-to-start/end controls are manual editing aids. The draft summary identifies intervals outside video bounds and overlapping or out-of-order cues, including both affected captions; the flagged filter retains these captions and edited cues. Current draft boundary deltas are shown only against complete in-range acoustic candidates and are explicitly not a new model verification. The source-bound video decode report includes the SHA-256 and duration of the scanned file and rejects a changed source detected between hashing passes. No waveform, automatic timing adoption, model inference or publication approval is introduced by these controls.


## Desktop acoustic review prototype (Windows)

Install Python with Tk, VPP (`python -m pip install -e .` in the checked-out repository), FFmpeg/ffprobe on PATH, compatible local Demucs and WhisperX 3.7.4 dependencies, and local CTC/Transformers weights. Model setup and license review are separate prerequisites; no paid or automatic remote inference. Double-click `Start-Quality-Studio.cmd` (prefers the repository .venv), select the original video, exact sung German lyric lines, original German-first SRT, the three local model directories and output parent. Run local review, inspect the log/report, then Open review studio and select the original video, SRT and new project-report.json. The command-line equivalent is `vpp studio-review --video ... --lyrics ... --srt ... --demucs-repo ... --whisper-model ... --ctc-model ... --output ...`; separate Demucs/WhisperX interpreters are supported by CLI switches. The launcher is a source-based prototype, not a signed installer. No Windows GUI validation or real model inference is implied by the test fixtures.

FFmpeg decodes real mono PCM for a peak envelope (zero-start media up to 300 seconds). The browser draws it only for a matching source hash and compatible duration; click to seek or use the keyboard-accessible timeline. Set `"waveform": true` in a quality-run manifest to request the envelope independently. No fabricated waveform is substituted for missing audio.

The desktop worker uses Demucs + WhisperX and an independent local German CTC model; its per-model diagnostics and existing consensus gate may produce a **review-only** SRT in caption-review. The original media and subtitle files are not overwritten. This is not full educational certification: scene semantics, Arabic translation and pronunciation require separate teacher review.

### Real-song validation gate (not yet executed)

Use at least three rights-cleared German recordings with different tempo, accompaniment and repeated lines; include an intentionally delayed SRT and an independently timestamped human reference for each. Keep songs and annotations private unless explicitly licensed for distribution. Record model and weight identifiers, WER, unmeasured-cue rate, signed onset/offset error against human annotations, MAE, p95, maximum error and every failed/blocked case. Include two independent German-speaking listeners and resolve disagreement before scoring pronunciation. Do not count synthetic tones or mocked model tracks as real singing validation. No commercial release until this evidence and Windows installation/launch checks are reviewed.


## GitHub-hosted acoustic smoke

The cloud-audio-smoke workflow installs the tested CPU model stack on an Ubuntu GitHub-hosted runner and invokes scripts/cloud_audio_smoke.py. It generates a short German eSpeak speech fixture mixed with a tone, downloads the Whisper Base and German CTC weights, runs real FFmpeg, Demucs, WhisperX and CTC inference, and retains JSON diagnostics/logs for seven days. It does not upload media, weights, private Windows files or local test reports. It is a smoke test, not real singing or pronunciation certification. Empty model output or any failed required stage fails the command. No publication approval is granted.

The job has a 35-minute limit and only runs on this development PR when the head commit subject includes [cloud-audio], or on explicit workflow_dispatch once the workflow is available on the default branch. This avoids running heavy inference on every code update. GitHub-hosted runner availability and account quota/billing still apply. To repeat before merge, rerun the explicit cloud-audio workflow attempt from Actions. Real-song validation requires a separately authorized recording and human timing/phonetic reference; do not commit private or unlicensed recordings to the repository. The local Windows test remains available independently.


## V0.8 — Acoustic Intelligence & Real Song Validation (development)

The first physical song run showed that an exit code of zero does not establish transcription accuracy. The new song_validation module checks actual media duration, monotonic boundaries, low alignment scores, word durations over three seconds, quiet-stem crossings (20 ms RMS frames, at least 250 ms), and reference text mismatches. Long sung notes and quiet vocals can legitimately trigger heuristic warnings; no word is silently shortened, deleted or assigned a guessed timestamp. The desktop consensus repair path requires these checks in addition to the existing independent recognition gate.

Use `vpp reference-align --audio vocals.wav --lyrics confirmed-lyrics.txt --output reference-candidates.json` for lyric-constrained German alignment up to 90 seconds and 500 words. The input must contain the exact performed lyrics including repetitions. The output is a candidate, not independent recognition; a forced aligner cannot prove that a word was actually sung or correctly pronounced.

Run `python scripts/cloud_audio_smoke.py --benchmark --output cloud-results --models model-cache` to compare Whisper Large V3 on original and separated vocals and two independent CTC model checkpoints (aware-ai/wav2vec2-base-german and oliverguhr/wav2vec2-base-german-cv9). These CTC models share an architecture family and are not two independent model families. The default fixture is generated speech, not singing. Supply both `--audio song.mp3 --lyrics confirmed-lyrics.txt` to run the full authorized local recording (up to 90 seconds); no 20-second truncation. Optional `--phoneme-model`, `--phoneme-audio`, and `--phoneme-reference` must be provided together for short-segment teacher-bound phoneme comparison. No model outputs constitute human pronunciation approval. Do not upload private recordings or unreviewed lyrics. The hosted benchmark is opt-in, limited to 45 minutes, and downloads larger models; account runner quota applies. Cloud success means required stages executed, not an accuracy pass. Per-track WER and warning decisions are separate from job status. Real singing requires confirmed reference lyrics and independently annotated boundaries, and remains a distinct acceptance gate.
