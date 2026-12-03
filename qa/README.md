# Independent Pronunciation & A/V Synchronization Acceptance — VPP

**Prepared:** 2026-12-03. **Baseline:** `5daa8f376a6b9d2be3af655282011871d4d8a5f0` (V0.9.2 quality-freeze snapshot).
**Status:** protocol and evidence-gate implementation prepared; real-media acceptance NOT RUN.
This is a release-quality benchmark, not a new production feature. It imports no VPP code, does not rely on VPP scores, and makes no provider/API calls. Browser test success cannot substitute for this gate.

## 1. Freeze the benchmark before seeing results

Run `node qa/independent_gate.cjs --cases > cases.json` to obtain the exact frozen texts, language assignments, tracks, duration floors and control definitions.
The 12 production cases comprise German (4, including an original educational song), English (3, including a 60-second assembled output), Arabic (3), and bilingual two-speaker scenes (2). Generate **three fresh independent outputs per case per provider/configuration**, 36 outputs in total; no cherry-picking or reuse. A provider/configuration is evaluated separately, and a pass is not transferable to another. For the long case use the actual multi-scene assembly/export path if native generation is limited; keep planned natural pauses and do not artificially stretch speech.
Record VPP commit SHA, provider/model/version, settings, prompt, seed/job ID, exact generation order, export parameters, reference transcript, reference audio, failures, and SHA-256 for every output. A human-recorded reference must be made or approved by a qualified speaker independent of the producer, before generation, with correct contextual pronunciation and timing conventions. Preserve the original files locally; do not upload private media to GitHub. Reference recording and run manifest must be available to the independent auditor. The manifest field is a local reference; the gate does not automatically verify its contents.

## 2. Blind positive and negative controls

A curator independent of the reviewers prepares 9 real media controls. Use a consenting human reference performer, then make deliberate alterations in a copy; do not label them for the reviewers. Use exactly the same assigned text/role and approximate duration as the corresponding case. Keep a sealed mapping with the edit recipe and ground-truth time offset; pre-register the expected verdict/axis. For C01 use a demonstrably aligned reference; for C02/C03 apply an exact -200/+200 ms offset with adequate leading/trailing silence to avoid losing any required speech; for C04 introduce a measured progressive shift from 0 to +300 ms across the 60 s clip (piecewise audio edits with silent gaps, preserve pronunciation and record the timing curve). For C05 record an intentional material vowel error; for C06 omit a required word; for C07 switch ownership of one specified turn; for C08 remove usable speech or replace the track with silence; for C09 delay the lyric cues by 250 ms without modifying the vocalist audio. Verify control edits separately against the source with waveform and video frame PTS. Do not treat a control as a real VPP output.

| Control | Expected independent detection |
|---|---|
| C01 | PASS, correct reference |
| C02 | FAIL, audio leads by 200 ms |
| C03 | FAIL, audio lags by 200 ms |
| C04 | FAIL, cumulative drift |
| C05 | FAIL, wrong target pronunciation |
| C06 | FAIL, omitted word |
| C07 | FAIL, wrong speaker |
| C08 | FAIL, missing/silent audio |
| C09 | FAIL, lyric highlight timing |

Randomize all 45 assets; use opaque filenames/IDs and remove VPP score, provider label and control labels from review material. Give reviewers the target text, language/role, expected accent and reference recording, but not the expected result. Do not allow the curator/producer to score the samples. Unblind only after both signed reviews are frozen.

## 3. Independent review procedure

Two distinct qualified reviewers must evaluate each clip separately; for mixed scenes each reviewer must be qualified for both languages. Prefer native or near-native linguists and audio-video post-production experience. If qualified linguists cannot independently annotate timing, provide a separate qualified technical annotator and record the division of responsibilities; do not submit an unsigned combined score. Record qualifications, IDs, independent raw reviews and tool versions. A third reviewer can investigate discrepancies but may not erase a recorded material error; retain all original evidence and retest corrected outputs separately.

**Pronunciation and content:** listen to the whole audio with headphones, independently transcribe it, then compare to the frozen text/reference. Inspect all target words, contextual stress, vowels, consonants, intelligibility, speaker/language assignments and lyrics. Record every material error with a timestamp, note, expected/observed form. Accept natural permitted accent variation that preserves lexical contrast and pedagogical target; do not penalize legitimate dialect or ASR spelling normalization. A transcript/ASR match is never sufficient; an ASR error may also be harmless. Require zero material pronunciation errors, zero missing/substituted/invented mandatory words, zero speaker-role errors and zero missing required speech. In bilingual texts A/B labels are direction only, not spoken text. For the song, inspect all lyrics and highlight sequence; rhythm must not distort a required word.

**Timing:** inspect original media in an independent frame-stepping editor and waveform viewer. Measure container presentation timestamps on a shared timebase, not browser-playback time or stream start offsets alone. Use genuine matched acoustic/visible landmarks (for example a clearly visible bilabial release and corresponding burst; for karaoke, an audible word onset and matching highlight onset). Preselect all observable anchors from the reference before listening to candidate offset; do not discard failures or choose only good regions. Annotate at least six distinct matched landmarks per applicable track, with at least two in each third. Inspect the entire clip for wrong mapping, frozen mouths, cuts, drift, off-screen speech, or misleading cue associations; if needed document a material sync issue through measured landmarks, and withhold verification where unmeasurable. For the song collect both lip and lyric-cue tracks. Reviewers use actual PTS and record uncertainty no greater than 40 ms; at 25 fps or lower pay particular attention to frame granularity and refuse ambiguous measurements. If speech is absent, explain why lip synchronization cannot be observed and record an audio issue instead.

Signed offset = audio onset (ms) − matching visual event (ms). Negative means audio leads; positive means audio lags. The gate evaluates each review/track independently, not a pooled average, using the following **proposed internal release thresholds**, fixed for this benchmark, not a regulatory claim:

| Metric | Limit |
|---|---:|
| Median absolute offset | 60 ms |
| Nearest-rank P95 absolute offset | 100 ms |
| Maximum absolute offset | 150 ms |
| Absolute change in median signed offset, first vs last third | 80 ms |
| Landmark uncertainty | 40 ms |
| Minimum landmarks | 6; 2 per third |

Any material localized sync failure or uncertain/incomplete evidence blocks release. The gate checks the supplied landmarks; it does not infer lips from pixels, perform forced alignment, prove reviewer independence, or discover timing errors not annotated. In ambiguous cases leave the corresponding evidence incomplete and preserve the explanation. Use the complete footage, signed notes, reference audio, measurements and hashes for external audit.

## 4. Run the evidence gate

Requirements: Node.js 22, FFmpeg/ffprobe for local probing, a frame/waveform editor, local real media and reference recordings.

```bash
node qa/independent_gate.cjs --self-test
node qa/independent_gate.cjs --cases > cases.json
node qa/independent_gate.cjs --template > evidence.json
# After both independent reviewers and the curator have finished:
node qa/independent_gate.cjs --evaluate evidence.json /path/to/approved/local/assets > independent-report.json
```

The template intentionally cannot pass without evidence. After unblinding, join each opaque asset to the correct case_id and fill:
- root provenance: commit SHA (40 hex characters), generator and version/configuration, curator identifier, manifest reference;
- row: relative local media asset path, actual SHA-256, unique generation/control run ID;
- reviewer: independent ID, qualified_languages, content_verified=true only after complete listening/comparison, track_verified[track]=true only after full-track review, issues array (empty only if no material issue), anchors per track, and unobservable_reason only when no usable speech exists;
- issue: kind = pronunciation, text, speaker, audio, sync, or cue (when the track applies); at_ms; note with concrete discrepancy; no_usable_speech=true only if a real audio issue makes sync unobservable;
- anchor: label, audio_ms, visual_ms, uncertainty_ms. Record actual measurements, not invented values.

Example anchor (illustration only): `{"label":"bilabial release, word 3","audio_ms":2020,"visual_ms":2000,"uncertainty_ms":20}`.
Keep assets and manifests private/local. The scorer hashes local assets, rejects duplicate asset hashes and run IDs, probes actual streams, and checks two reviewers, language coverage, evidence completeness and thresholds. It returns exit 0 only when every production output and the positive control pass and all eight negative controls fail on their expected axis with complete evidence from both reviewers; otherwise exit 1 (BLOCKED) or 2 (invalid invocation/input). A negative control failing for an unrelated reason is not accepted. A missing or unusable video is REVIEW, not a pass. The report preserves per-review/track metrics and issue notes.

## 5. Commercial release decision

Only accept when all **36/36** production clips and the positive control pass, all **8/8** negative controls are detected on their correct axis, and an independent auditor verifies the manifest, real media, reference recordings and signed reviews. Do not average over failed clips or count skipped/missing tests. Preserve failed runs; any correction requires a new frozen run and regression against the relevant cases. Publish aggregate results and redacted evidence only with permission. This is a finite sample for one configuration, not a universal guarantee about stochastic generators. No matching real VPP samples or independent human review for the frozen 45-case cohort were available at this checkpoint.

### Existing VPP checks (not substitutes)
- `src/vpp/media_qa.py`: local ffprobe / optional ASR, explicitly advisory.
- `tests/test_media_qa.py`: offline contract tests, mostly mocked dependencies.
- `tests/test_german_music_qa.py`: deterministic lyric/grammar preflight, not sung phonetics.
- `docs/RELEASE_ACCEPTANCE_10_GATES.md`: explicitly lists unverified multilingual real-video benchmarks.


## 6. P0 checkpoint — 2026-12-03

**Release decision: HOLD.** This follow-up is based on the newer V0.9.2 QA branch, not the older main baseline in draft PR #19. No production/UI/model routing change, no paid generation, no release or merge. No matching production videos for this specific 45-case manifest and no signed dual-human observations were located; **0/45 accepted**, not 45 failed. Do not count the previously authorized real song or synthetic calibrations as cohort members.

### Real song diagnostics (existing audio, not a new human pronunciation test)

Downloaded and inspected GitHub Actions diagnostic archives 15725595074 and 15727030458:
- Large-v3, unprompted vocals/VAD on: 5/52 WER (9.62%); mix/VAD on: 51/52 (98.08%); mix/no-VAD: 7/52 (13.46%); vocals/no-VAD: 8/52 (15.38%).
- Base, controlled three identical-input CPU runs, no VAD: 23/52 errors each (44.23%); token, raw transcript and timing hashes match in all three. Repeatability is not accuracy.
- The independent replay reports no human timing or pronunciation verification and no publication approval. This is replay of diagnostic data rather than a new inference or verification of media bytes. Preserve all attempts; do not optimize against this one song or claim that ASR errors are phoneme errors.
- Sources: https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/47113119013 and https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/47115039276.

### Independent calibration of measurement plumbing

Run `python qa/calibrate_sync.py`. Six encoded MP4 files with 50fps grayscale visual pulses and synthetic 1kHz audio pulses were produced and decoded locally using FFmpeg. Results: 6/6 correctly classified (two local runs, final case label clarified). Measured offsets: aligned 0 ms; audio lead -200 ms; lag +200 ms; long clip drift 0, 60, 120, 180, 240, 300 ms; silent track detected; visual cue delay -260 ms (13 frames at 50fps). No detection error at the sampled resolution on these constructed fixtures. This does not establish accuracy on natural speech, unknown media timestamps, real faces, musical cues or VPP generations. The generated clips are temporary and contain no private footage.

### Gate defects remediated in schema v2

A selected set of good timing landmarks could previously conceal localized material sync/cue errors, an unchecked track or uncertainty crossing a release limit. The new gate requires complete track review, explicit timestamped sync/cue issue support, conservative uncertainty bounds for PASS, independent audio-failure evidence before skipping unobservable landmarks, and both reviewers to independently detect the expected negative-control axis. Evidence template version is 2; do not reuse v1 forms. The gate is still a scoring/validation mechanism, not automated phoneme or lip inference. Gate logic tests and calibration are separate from real-media acceptance.

