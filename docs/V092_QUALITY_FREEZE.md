# VPP V0.9.2 quality freeze — evidence snapshot

Source under review: `c8e5144ad60663c00fb8d259bdcb85fd53da3f5e` (integration PR #16).
This branch changes tests, validation workflow and documentation only. It does not change product behavior, main, packaging version, or license. It is intentionally isolated while the explicitly requested audio workflows run on the integration commit.

## Verified baseline

- Full acceptance suite: 424 passed; 10 acceptance gates passed; Ruff passed. https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46871103327
- Python 3.10: 403 passed, 21 skipped; matrix and Windows jobs successful. https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46871103283
- Chromium / Playwright: 23 passed. https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46871103402
- Windows redirected UTF-8: 2 passed. Counts overlap, so do not add them as unique tests.
- Real song and acoustic runs were in progress at review time; Base song and generated German speech had reached inference; large-v3 was installing. No model accuracy claim is supported yet. https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46871103294 and https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46871103301

## Additional deterministic cohort

Run `pytest -q tests/test_deep_validation.py`. Exactly 300 parametrized synthetic cases: 60 speech word-boundary fixtures, 40 German/Arabic bilingual text comparisons, 40 singing-onset fixtures, 50 OCR-observation text fixtures, 50 declared scene/caption timing fixtures, 60 invalid/valid input and cost guard fixtures. These are not 300 distinct real recordings or field observations. They exercise the scoring and guard logic, not ASR, phonetic correctness, lip-sync, or actual OCR image recognition.

## Resource and dependency validation

The deep-validation workflow generates four low-resolution 1-fps synthetic MP4s (30, 300, 900 and 1800 seconds), runs actual full decoding/visual sampling and retains elapsed time, CPU and peak RSS from GNU time. This is a bounded engineering baseline, not an HD/GPU or enterprise load test. Runtime dependency audit includes core, media-ocr and media-asr extras, records installed versions and declared license metadata, and queries known vulnerability advisories. It does not verify every optional adapter, OS package, npm dependency, model weight, corpus license or intellectual property right. Missing or failed audit results are not a pass. No customer recordings or model weights are uploaded.

## Commercial release decision: HOLD

Only the baseline software test results above are verified. The new test workflow and its metrics need execution evidence. Before an enterprise accuracy, savings or production-readiness claim, require independent German and Arabic human listening, rights-cleared held-out song/video evaluation, independently annotated timing, verified before/after matched-task cost records, full dependency and license review, security review, and representative workload tests. No target percentage or financial valuation is an achieved result. Do not merge or release solely on CI success.


## Verified follow-up — 2026-12-02

Feature freeze remains active. No product features or changes to main are permitted during validation. Only evidence-driven defect fixes, security remediation, test infrastructure and documentation may proceed on review branches. No automatic release or commercial certification.

At baseline `c8e5144ad60663c00fb8d259bdcb85fd53da3f5e` and QA commit `4b39a7e9975e428145e4d5007c333451be4755ea`:

- The dedicated JUnit report contains 300 synthetic cases, zero failures/errors/skips; the Python 3.11 suite reports 703 passed, 21 skipped. Source: https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46872746536 and https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46872746736/artifacts/15597864365 .
- Low-resolution 160x90, 1-fps synthetic video decode/sample profiles completed for 30, 300, 900 and 1800 seconds: elapsed 0.15, 0.20, 0.36, 0.53 seconds; maximum RSS of the profiled command 58,232, 58,132, 58,608 and 58,596 KiB. These are not HD, whole-pipeline, or multiuser load benchmarks.
- German synthetic speech (4.29 s, 10 reference words): unprompted original and vocal-stem recognition WER 0/10; timing audit blocked in both. This does not prove real speech, pronunciation or timing accuracy. Source: https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46871103301/artifacts/15599515329 .
- Base song (61.8 s): unprompted vocal-stem WhisperX WER 16/52 (30.77%); timing audit blocked; 0/5 exact unique entity hits. Original independent ASR failed explicitly with an empty result. Source: https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46871103294/artifacts/15598981571 . Large-v3 was not yet complete at inspection.
- Initial dependency audit failed: 15 advisory entries, 8 distinct identifiers, affecting pip 24.0 and setuptools 79.0.1. This is not a finding of exploitation or a severity assessment. The follow-up workflow pins patched bootstrap tool versions (pip 26.2 and setuptools 84.1.0) according to the audit's fix-version data and records all installed versions. The patched audit must execute successfully before claiming remediation. No advisory is ignored. Source: https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/46872746736/artifacts/15599396111 .

**Release status: HOLD.** Independent real German/Arabic recordings and annotations, representative workload performance, security/license review and verified matched-task cost savings remain outstanding. The 300 deterministic cases do not substitute for 300 real media cases.
