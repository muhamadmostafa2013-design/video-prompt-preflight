# VPP Harness Engineering

Adapted from the user-supplied transcript of Decoding AI's Harness Engineering Full Course. This is an incremental design, not a claim that Decode, Modal, Opik or Kitaru have been integrated.

## Separation of concerns

1. Inference produces raw, source-bound model outputs.
2. Reference-constrained alignment produces timing candidates, never independent ASR evidence.
3. An independent offline evaluator scores original recognition text against separately supplied lyrics. No reference text is sent to an unprompted recognizer.
4. Release approval additionally requires independent human timing annotations and German pronunciation listening; neither stage success nor low WER replaces them.

## Replay

Download the diagnostic ZIP for a full-song run. Execute:
```sh
python scripts/eval_song_artifact.py --artifact report.zip --lyrics benchmarks/suez/Suezkanal_lyrics.txt --audio-sha256 f4901f2649ea0ec2211ffce7e5a11a013c0427c19d8b6d549d85a634b81b8364 --output replay-evaluation.json
```
The evaluator is deterministic over stored evidence, validates source identity metadata and reference text, recomputes word errors using its own edit-distance implementation, reports missing tracks and first failed stage, and does not load models. It is not a cryptographic attestation of all model outputs or a rerun of audio inference.

## First-failure cohort (V0.8.2)

- Base original input: empty independent ASR result. Preserve as failure, do not force reference lyrics.
- Large-v3 original: very weak recognition (one word). Separated vocals substantially improve WER.
- Vocabulary-biased and unprompted modes are different experimental conditions, not interchangeable metrics.
- Track repeated names and low/invalid timing boundaries separately.
- Keep known failure examples in regression tests; build a held-out song corpus before generalizing.

## Next implementation milestones

- Extract stage executor and versioned atomic checkpoints; resume only on matching source, model revision, dependency lock and stage configuration hashes. Reject stale evidence. Do not cache recordings in shared runner caches.
- Add explicit bounded retry policies for transient network failures, not for deterministic quality failures.
- Add JSON trace schema, stage dependency graph, compact run history and independent human annotation import.
- Add held-out real-song evals (WER, place-name coverage, independent timing MAE/p95, pronunciation review) and report latency, cost and reliability across repeated trials.
- Keep GitHub Actions as the current sandbox and PR review boundary. Consider remote workers or GPU hosting only after measuring workload and cost; no new paid service is required for the initial harness.
