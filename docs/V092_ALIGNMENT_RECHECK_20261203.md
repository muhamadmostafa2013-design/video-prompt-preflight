# VPP reliability checkpoint — 2026-12-03

QA base 4680c6877122b4c2295998057862b4e64e53e461. The new pause-partition patch's Ruff gate failed with RUF007; pytest never ran in those three jobs. Windows CLI and deep validation passed. https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/47154452227 . This patch replaces the successive-pair zip with itertools.pairwise (Python >=3.10); no algorithm or threshold change.

## Real controlled Large-v3 evidence

https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/47153245075/artifacts/15749912650 : verified three recorded attempts on one CPU runner using original/no-VAD, pinned Large-v3 snapshot edaa852ec7e145841d8ffdb056a99866b5f0a478, matching decoded mix and model file hashes. Each 7/52 errors (13.46% WER); wall seconds 33.713, 32.111, 30.751. All four text/timing fingerprints identical. Alignment model weights were not pinned. Same authorized song, not independent speech or singing cohort; no human timing/phone accuracy or commercial claim.

Prior full Large-v3 evidence https://github.com/muhamadmostafa2013-design/video-prompt-preflight/actions/runs/47113119013/artifacts/15725595074 contains a free-vocal segment 23.82–46.68 s whose raw "In" ends at 24.5 s and next word starts 42.0 s; the aligned "In" ends at 42.292 s. Actual raw rows preserve segment text and pass observed geometry prerequisites. The 17.5 s raw gap motivates a paired diagnostic, not verified silence. The candidate splits at observed gaps >=1.5 s, never clips/guesses output timestamps, preserves baseline and source lexical evidence. Re-run the previously authorized hash-pinned song on CPU, retain all prior failures, and inspect baseline/candidate raw records and confidence, timing and lexical audits before considering any default change. Independent references still mandatory.

No changes to production defaults, web UI, main, license, customer data or publication status. Feature freeze / commercial HOLD.
