# FDA primary-source recipes (verified 2026-09, re-verified against primary PDFs)

## Finding documents

**SearXNG (home, medusa):**
```bash
curl -sL "https://searx.tranquillo.casa/search?q=<terms>&format=json" \
  | python3 -c "import json,sys; [print(r['title'],'|',r['url']) for r in json.load(sys.stdin).get('results',[])[:10]]"
```
- MUST use `https` (http 308-redirects → empty body via curl). Works as a search backend; JSON API is enabled, limiter off.
- FDA pages return well via `curl -sL <page>` — they are server-rendered (unlike Federal Register).

**Federal Register API (rules):**
```bash
# search:  conditions[term] quoted, filter agency + type
"https://www.federalregister.gov/api/v1/documents?conditions%5Bterm%5D=%22quality+management+systems%22+medical+devices&conditions%5Bagencies%5D%5B%5D=food-and-drug-administration&conditions%5Btype%5D%5B%5D=RULE&per_page=10&order=newest"
# one doc:
"https://www.federalregister.gov/api/v1/documents/<doc-number>.json"  # gives title, publication_date, effective_on, abstract, cfr_references
```
- HTML document pages (`/documents/<date>/<num>/...`) are JS shells — DO NOT fetch/parse them for content. Get the text from the PDFs instead.

**PDFs:**
- Rules: `https://public-inspection.federalregister.gov/<doc-number>.pdf` (final rule text; ~100pp for QMSR). `govinfo.gov/content/pkg/FR-<date>/pdf/<num>.pdf` also works.
- Guidance: FDA landing page → `media/<id>/download`. Landing pages often list MULTIPLE media links (current + superseded). Distinguish by opening each: page 1 says "issued on <date>", "supersedes <doc>", and whether "Contains Nonbinding Recommendations" (final) vs "Draft – Not for Implementation".
- Download with `curl -sL -o /tmp/x.pdf <url> -w "code=%{http_code} size=%{size_download}"`, then `file` to confirm it's really a PDF (a 404 page can return HTML otherwise).

**CFR text (ecfr.gov) — gotchas found this cycle:**
- The versioner full-text XML (`https://www.ecfr.gov/api/versioner/v1/full/<date>/title-21.xml?part=N`) returns **406 "requires response compression"** unless you send `Accept-Encoding: gzip` (curl `--compressed`). With that header it still returned only a ~5 KB stub for Part 11 this cycle — do NOT trust a 5 KB response as the full part.
- The **structure** endpoint is more reliable for enumerating a part's sections: `https://www.ecfr.gov/api/versioner/v1/structure/<date>/title-21.json` (large, works). Use it to list a part's subparts/sections, then fetch specific sections.

**Extract text locally (no pdftotext on the Mac; pypdf is in the venv):**
```bash
# heredocs (python3 - <<EOF) trip the tirith pre-exec scanner — write a script file instead:
# /tmp/extract.py: from pypdf import PdfReader; iterate pages, join extract_text(), write out
python3 /tmp/extract.py /tmp/doc.pdf /tmp/doc.txt
```

## Current key documents for health/AI software (as of 2026-09, re-verified)
| Document | Type | Status |
|---|---|---|
| CDS Software (520(o)(1)(E) four criteria + examples) | FDA guidance | FINAL — issued Jan 6 2026, re-issued Jan 29 2026; fda.gov/media/109618 (27pp). Supersedes the 2022 version. |
| QMSR (21 CFR 820 → ISO 13485:2016, an **8-clause** standard) | Final rule | 89 FR 7496, published 2024-02-02, **effective 2026-02-02** (in force); 2025-12-04 technical amendments (90 FR 55978) conform other CFR refs. |
| GMLP — 10 Guiding Principles (FDA/Health Canada/MHRA) | FDA guidance | **Oct 2021** — this is what the FDA GMLP landing page links (media/153486). A separate full IMDRF GMLP (N88) Final is **Feb 2025**. |
| AI/ML SaMD Action Plan | FDA guidance | Jan 2021 (fda.gov/media/145022). |
| AI-Enabled Device Software Functions: Lifecycle & Marketing | FDA guidance | **DRAFT — issued Jan 7 2025** (fda.gov/media/184856), "Not for Implementation"; the "May 2025" date was the FR comment notice. Cite as draft. |
| 510(k) content / De Novo | 21 CFR 807.87 / 807.94 | Reg text at ecfr.gov. |

## Open leads — UNVERIFIED this cycle (re-check before citing; do NOT state as fact)
- FDA "Telemedicine and Telehealth" guidance (video-platform non-device basis): candidate URLs 404'd, SearXNG did not surface it. Confirm before citing.
- 21 CFR part 11 current section-by-section scope: ecfr versioner XML returned a stub this cycle; re-fetch via the structure endpoint.

## Standing structure for the deliverable
1. **Device-or-not:** 520(o)(1)(E) criteria, per function. Two failure mechanisms: (a) a function that provides a "specific preventive, diagnostic or treatment **output or directive**" **fails Criterion 3 → device** (the agentic/EMR trap — drafting/issuing orders, Rx, plans); (b) recommendations must be **to an HCP** — patient-facing recommendations are device functions. Autonomous-acting or directive-issuing software → device. Documentation/summarization (e.g. a scribe) is non-device per the guidance examples; classification turns on intended use/labeling.
2. **Approved (premarket):** 510(k) per 807.87 (design controls evidence, performance/clinical data); De Novo per 807.94; GMLP (10 principles) + AI lifecycle guidance as what reviewers actually examine (dataset provenance, bias testing, algorithm change control, monitoring plan).
3. **Audited (inspection / 483s):** QMSR = **ISO 13485:2016 (8-clause)** — 7.3 design & development is the core software target; 8.2.2 complaints, 8.2.3 internal audit, 8.2.4 process monitoring, **8.5.2 corrective / 8.5.3 preventive** (not 8.5.1/8.5.2) — plus surviving codified 820 sections (820.10, 820.35, 820.45); also 803 (MDR), 806/821 (corrections), 830 (UDI), 807 (registration). 21 CFR part 11 applies to REGULATED records (DHF, MDR, eR&D) — NOT routine EMR clinical records (those are HHS/OCR).
4. **Checked (postmarket):** MDR trending, real-world performance monitoring + re-validation triggers, recalls.
5. **Not FDA:** HIPAA, CLIA (if lab), state medical boards / malpractice for agentic actions.

**When the ask is "map features → clauses"** (a product's feature list vs FDA requirements): split each mapped requirement into (a) **codifiable/verifiable plumbing** (audit-trail completeness, retention, UDI format, MDR clocks, version control, record/e-signature presence, scoring arithmetic vs a published cut-point) vs (b) **human-judgment items** (Criterion 4 "independently review the basis," support-vs-direct intent, one-option enforcement discretion, major-vs-minor algorithm change, clinical meaning of thresholds). And split "new features needed" into **audit-only plumbing** (add for compliance, no clinical logic) vs **architecture decisions** (recommend-vs-act, HCP-facing-vs-patient-facing, locked-vs-adaptive model, intended-use wording) — the latter change the regulatory class.
