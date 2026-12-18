# FDA Device & AI-Software Regulatory Map (verified 2026-09, re-verified against primary PDFs)

Primary-source map for device/AI/emergent software. Refresh before citing —
guidance gets superseded; check page-1 banners on the PDFs listed at the bottom.
Clause numbers below were re-verified against the QMSR rule text, the CDS guidance
PDF, and the eCFR. Corrections are embedded in place (8.2.3 labeling, De Novo CFR
reference, part 11 section list, ISO edition pinning).

## 1. Gate — is it a device? (statutory, checked as a market-entry determination)

FD&C Act § 520(o)(1)(E) (added by 21st Century Cures Act § 3060). Software is
excluded from the device definition only if it meets **all four**:
1. Not intended to acquire, process, or analyze a medical image, IVD signal, or signal-acquisition pattern
2. Intended to display/analyze/print medical information about a patient
3. Intended to support or provide recommendations **to an HCP** about prevention/diagnosis/treatment
4. Enables the HCP to **independently review the basis** for the recommendations; not the intent that the HCP relies primarily on them for an individual-patient diagnosis/treatment decision

CDS Final Guidance issued Jan 6 2026, **reissued Jan 29 2026** (supersedes the 2026-01-06 version; 2022 before that).

Two failure mechanisms to run each function through:
- **Criterion 3 "output or directive":** the guidance states verbatim that a function that "provides a specific preventive, diagnostic or treatment **output or directive**" **fails Criterion 3 → device**. This is the key trap for agentic/EMR software that *drafts or issues* orders, Rx, or care plans (vs. merely surfacing options for the HCP to weigh). FDA exercises **enforcement discretion** only where a *single* option is clinically appropriate and all other criteria are met.
- **Criterion 3 is HCP-directed:** the exclusion covers recommendations **to an HCP**. **Patient-facing** recommendations (plain-language explanations or flags shown directly to the patient) do NOT qualify for the exclusion → device function, even if an HCP later reviews it.
- **Criterion 4 and time-sensitive tasks:** the guidance does not treat software functions intended for a **critical, time-sensitive task or decision** as meeting Criterion 4 — the HCP is unlikely to have time to independently review the basis. Real-time clinical agents fail on this even when a "review" step exists.

An agentic function that *acts* (places orders, executes) or issues a directive fails 3/4 → regulated device →
510(k) (FD&C Act § 510(a); 21 CFR 807.87 / 807.90 / 807.92 / 807.93) or De Novo (statutory § 513 — **no CFR part-807 section defines De Novo content**; 807.94 is class III certification format).
Note: documentation/summarization functions (e.g. a scribe drafting a note) are non-device per the guidance's own examples ("patient data reports and summaries"); classification turns on *intended use/labeling*.

## 2. Approved premarket (reviewed in 510(k)/De Novo submissions)

- **21 CFR 807.87** — 510(k) content: design controls (inputs, review, verification, validation), performance/clinical data; **807.90** format; **807.92/807.93** summary/statement content
- **De Novo** — statutory (FD&C Act § 513(c)(1)(C) new low/moderate-risk device without predicate; § 513(f)(2) content) + FDA "Content and Format of a De Novo Request" guidance. No 21 CFR part-807 section covers De Novo content.
- **Design-control substance** comes from ISO 13485 clause 7.3 under QMSR; 807.87 still expects the substance in the submission.
- **GMLP** — two documents, do not conflate: (a) the **"10 Guiding Principles"** (FDA + Health Canada + MHRA, **Oct 2021**) which is what the FDA GMLP landing page links (media/153486); (b) the **full IMDRF GMLP (N88) Final (Feb 2025)**. Cover data quality/provenance, representative & independent datasets, model risk, bias, human-AI team performance, performance-over-time, explainability, deployed-model monitoring & re-training controls.
- **AI/ML SaMD Action Plan (Jan 2021)**; **AI-Enabled Device Software Functions: Lifecycle Management & Marketing — DRAFT, "issued January 7, 2025"** (not enforceable; the "May 2025" date was the FR comment notice, not the document). Total-product-lifecycle oversight, algorithm change classification (major vs minor), real-world monitoring.
- **21 CFR 812** — IDE if a clinical investigation is required

## 3. Audited at FDA inspection (483 observation targets)

**21 CFR part 820 as amended — QMSR:** final rule 89 FR 7496 (pub 2024-02-02),
**effective 2026-02-02 (in force)**; technical amendments 90 FR 55978 (pub 2025-12-04), same effective date.
Compliance = **ISO 13485:2016(E)** incorporated by reference (via 820.10) plus surviving part 820 sections.

**⚠️ Edition pinning:** the legally incorporated edition is **2016, not the ISO 13485:2024
revision** (which renumbered clauses). All clause numbers in this map are 2016 numbers.
Before citing clause numbers in a *live 483 response or submission*, re-check § 820.7's
incorporation text in the current CFR — if FDA re-points the IBR to 2024, the numbering shifts.

**⚠️ Clause-numbering corrections (verify against the QMSR rule text's own cross-references before restating):**
- **4.2.4 / 4.2.5** — document & record control
- **4.4 / 7.1** — risk management in product realization
- **7.3 — design & development** — the core software audit target (7.3.10 = the design & development file / DHF)
- **8.2.2** — complaint handling (review/evaluation/investigation + required complaint fields; 820.35 cross-ref)
- **8.2.3** — internal audit (ISO 13485:2016 numbering; QMSR cross-ref)
- **8.5.2 — corrective action**; **8.5.3 — preventive action** (NOT 8.5.1/8.5.2)
- **MDR / regulatory reporting is NOT an ISO 13485 clause number** — it's a 21 CFR 803 (MDR) / 806 (advisory notices, ISO 8.3.3) duty that the QMSR cross-references via 820.10 and 820.35. Do not cite an ISO clause for MDR reporting.

FDA may accept ISO 13485 certification; "compliance with ISO 13485 will largely satisfy the standard … compliance only with ISO 13485 does not fully satisfy the QMSR" (surviving 820 sections still apply). Substantive surviving codified 820 sections: **820.10** (QMS requirements), **820.35** (control of records), **820.45** (labeling & packaging controls).

Adjacent parts audited alongside:
- **21 CFR 803** — MDR (30-day: death/serious injury/likely recurrence)
- **21 CFR 806** — corrections/removals
- **21 CFR 821** — reporting corrections/removals
- **21 CFR 830** — UDI (Class II/III)
- **21 CFR 807** — establishment registration & device listing (annual)
- **21 CFR part 11** — e-records/e-signatures: applies to *regulated* records you generate (DHF, MDRs, clinical-trial records) — NOT routine clinical EMR records (those are HHS/OCR jurisdiction). Current sections: **11.10, 11.30, 11.50, 11.70, 11.100, 11.200, 11.300** (verified against eCFR).

## 4. Checked postmarket
MDR volume/trending (803/806); for AI/ML: real-world performance monitoring plan,
re-validation triggers, algorithm change control (GMLP deployed-model-monitoring principle + lifecycle guidance).

## 5. Explicitly NOT FDA (flag to the user)
HIPAA (HHS/OCR) for PHI; state medical-board/malpractice liability for agentic
actions; CLIA (HHS) for lab use.

## Open leads — UNVERIFIED this cycle (re-check before citing; do NOT state as fact)
- **FDA "Telemedicine and Telehealth" guidance** (the basis for treating video platforms as non-devices): candidate fda.gov URLs 404'd and SearXNG did not surface it. Confirm the current landing page + PDF before citing.

## Primary sources
- CDS Final Guidance (reissued 2026-01-29): https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software (PDF: https://www.fda.gov/media/109618/download, 27pp)
- QMSR: FR 2024-01709 (89 FR 7496, effective 2026-02-02); technical amendments 2025-21955 (90 FR 55978). Full text: https://public-inspection.federalregister.gov/2024-01709.pdf
- GMLP: FDA landing page links the Oct 2021 "10 Guiding Principles" (media/153486); the full IMDRF GMLP (N88) is a separate Feb 2025 doc (IMDRF site can be unreachable — cite the FDA-hosted version). https://www.fda.gov/medical-devices/software-medical-device-samd/good-machine-learning-practice-medical-device-development-guiding-principles
- AI/ML SaMD hub: https://www.fda.gov/medical-devices/software-medical-device-samd/artificial-intelligence-software-medical-device — media/145022 = 2021 Action Plan; media/184856 = DRAFT lifecycle guidance (issued 2025-01-07)
- 21 CFR current text (including part 11): eCFR versioner API — `https://www.ecfr.gov/api/versioner/v1/full/<YYYY-MM-DD>/title-21.xml?part=<N>` (add `&section=820.10` for one section; gzip-compress responses)
- Full feature×clause traceability write-up (24-feature agentic EMR): ~/.hermes/notes/emergent-fda-traceability-2026-09.md (+ .pdf)
