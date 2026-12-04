# VPP development rules

- Keep inference, reference-constrained alignment, evaluation and publication decisions separate.
- A green workflow or exit code is not proof of word, timing or pronunciation accuracy. Inspect real stage evidence; skipped work is not a pass.
- Never replace raw ASR text with expected lyrics to improve WER. Report unprompted and context-biased results separately.
- Never invent a missing timestamp or silently clip an invalid boundary. Compare against the actual recording duration.
- Bind evidence to original audio and reference hashes. Preserve raw diagnostics and label replay versus new inference.
- Use the independent artifact evaluator in scripts/eval_song_artifact.py before declaring an accuracy improvement. Its reports are not human ground truth.
- Reproduce the first failure from saved diagnostics, add a regression test, then run the smallest relevant validation before expensive model runs.
- Cache model weights and packages; never cache secrets or private recordings. Explicit opt-in for expensive hosted inference; no automatic paid GPU use.
- Work on the existing development branch. No merge, external publication or media upload without explicit approval.
- Human timing annotations and independent German listening remain mandatory release gates.

For acoustic benchmark commands and known limitations, see docs/V07_INTELLIGENCE.md. For new harness work, see docs/HARNESS_ENGINEERING.md.
