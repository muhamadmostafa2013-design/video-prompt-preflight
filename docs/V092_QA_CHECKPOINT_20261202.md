# V0.9.2 quality-freeze evidence checkpoint (2026-12-02)

Feature freeze remains active. No new product features. No commercial release or automatic merge.

Confirmed QA head before this diagnostic: `3f50437c9961ff17c5b2b84781e61cde6b444556`.
- Python 3.11: 708 passed, 21 skipped; all three Python jobs and Windows CLI passed.
- Ruff and both browser smoke tests passed.
- Dedicated 300 deterministic reference cases: 300 passed.
- Dependency audit: no known vulnerabilities found within the audited package scope. This is not an independent security review.
- Four low-resolution synthetic-media profiles completed in the validation job.

Evidence:
- https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46891202176
- https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46891202150

New CPU-only diagnostic on QA branch: run the same authorized song with Base and Large-v3, separately retaining original and separated vocals with normal VAD and disabled VAD. No automatic fallback or selection of best output, no alteration of recognition text, no approval of timings, and no scoring of empty ASR as a pass. Commit marker `[qa-song-recheck]` is required; source and lyrics hashes are checked before inference. No paid GPU or new customer data. Results are pending until workflow artifacts are inspected. This is an ablation on one previously used recording, not a held-out accuracy benchmark. Independent human timing and pronunciation verification remain release blockers.