# VPP Pilot Evidence — local review

This open-core tool supports a **paid pilot evaluation**, not a production release or an externally verified ROI claim. No media, invoices, names, prompts or customer data should be committed to the public repository. Use a private local working directory. No dependencies beyond the existing package, no network or paid API calls.

## Run

```sh
vpp pilot-report examples/pilot_evidence_synthetic.json --html pilot-demo.html
```

The command emits aggregate JSON and optionally creates a new standalone offline HTML document (never overwrites an existing file). Exit 3 means review-only; exit 2 means incomparable quality or invalid input. The included example is **entirely synthetic**. It is not a customer result.

## Matched-task protocol

1. Agree a single currency, task definition, quality rubric, review process and cost categories before the experiment. Obtain rights and authorization to process all materials.
2. Select at least 10 distinct paired tasks in advance for an initial measured pilot; include every selected task, failed attempts and rework. Larger representative and held-out cohorts are needed before generalizing.
3. Produce each task in the current baseline workflow and the VPP-assisted workflow with equivalent scope, quality requirements and input versions. Use one SHA-256 task identifier per pair and a common rubric digest. Preserve actual source-bound logs and invoices privately; do not substitute estimated prices for measured expenses.
4. Enter all provider, compute, labor and other workflow costs as integer cents. Human seconds and generation attempts are recorded separately; labor is not inferred from time. The additional pilot fee is not included in either arm's costs; enter it once. Use a single currency, no FX conversion. Avoid double-counting fees or compute.
5. Have a qualified independent reviewer assess both outputs against the same rubric, recording accepted/rejected and critical errors. For educational videos include actual German listening, text accuracy, Arabic where relevant, and timing/visual checks. Log provenance and reviewer approval privately.
6. Run the local report. Savings and time comparisons are withheld if any task lacks independent review, fails acceptance or has critical errors. Negative savings are retained; zero baseline cost yields no percentage. Small measured cohorts and synthetic results remain explicitly labeled.
7. Independently audit evidence, consent and accounting before sharing any commercial claim. Hashes supplied by the operator are identifiers, not proof of actual evidence, source equivalence or independent review. This report is descriptive and never grants publication, financial audit or pronunciation approval.

## Manifest v1

Exact top-level keys: schema_version (1), currency (three uppercase ASCII letters), evidence_kind (synthetic or measured), rubric_sha256 (lowercase SHA-256), pilot_fee_cents (nonnegative integer), pairs (1–300). Each pair has task_sha256 and two arms, baseline and vpp. Each arm contains provider_cents, compute_cents, labor_cents, other_cents, human_seconds, attempts, critical_errors (all nonnegative integers), accepted and independent_review (booleans), evidence_sha256 (unique lowercase SHA-256). Each task identifier and each arm evidence identifier must be unique. The supplied manifest does not need to expose paths or text. Schema validation is not evidence authentication.

## Commercial readiness gates

- [ ] Latest integration software tests, security and dependency/license review.
- [ ] Explicitly executed real audio/song/video benchmarks, with independent annotations; skipped inference is not a pass.
- [ ] Measured matched-task pilot with qualified reviewers and verified underlying records.
- [ ] Product onboarding, local privacy and deletion instructions, support ownership and error recovery.
- [ ] Private commercial asset register and third-party model/data rights review; MIT core remains MIT.
- [ ] Customer authorization before publishing any case study, name, logo or financial metric.

This is a first evidence utility, not the private Enterprise product, CRM, payment system, or customer acquisition process.

For investor-facing validation, pre-register the entire matched task set and fixed model/configuration, randomize workflow order where feasible, and have independent reviewers judge outputs without workflow labels where feasible. Record actual full-workflow expenses in one currency using hundredths of that currency; for this v1 report avoid currencies/accounting units with a different minor-unit convention. Keep invoices, compute billing/time logs, task identity, model versions and reviewer decisions privately. Include failures and costly outliers, and never substitute reduced ASR error rates or isolated inference wall times for financial savings. The deterministic accounting regression matrix tests loss, fee, zero-baseline, large integer and incomparable-quality cases; it is synthetic and does not establish ROI.
