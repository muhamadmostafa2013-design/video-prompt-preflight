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
