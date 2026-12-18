---
name: cms-medicare-puf-analysis
description: Use when analysing CMS Medicare public use files.
version: 1.0.0
author: Arthur
license: MIT
metadata:
  hermes:
    tags: [medicare, cms, duckdb, healthcare, market-analysis]
    related_skills: [xlsx, pdf, grounded-citations]
---

# Analysing CMS Medicare public use files

## When to Use

Load this when the task involves CMS Medicare public use files — DMEPOS, Part B,
Part D, or any "by Geography/Provider/Supplier and Service" file — especially when
sizing a market, building a product taxonomy, or producing a report from them. Also
load it for any DuckDB-over-SMB storage question, or when you need FDA device
classification data from openFDA.

CMS provider/supplier public use files are large (100 MB–1 GB CSVs), heavily suppressed,
and full of year-over-year structural breaks. These rules prevent the four mistakes that
are easy to make and hard to notice.

## Storage and tooling

- **DuckDB cannot open a `.duckdb` database file on an SMB/network share** — it fails
  with `File locks are not supported for this file system`. Keep the DuckDB file on
  local disk and put scripts, Parquet and deliverables on the share. Parquet read/write
  on SMB is fine; only the database *lock* is the problem.
- Convert big CSVs to Parquet once (`COPY (...) TO 'x.parquet' (FORMAT PARQUET,
  COMPRESSION ZSTD)`) and never re-read the CSV.
- Build the venv with `uv` — system Python on macOS is PEP-668 externally managed and
  `pip install` will refuse.

## Aggregation rules that must be enforced in code

1. **National totals come only from rows where the geography level = `National`.**
   State rows exist for the *same claims*. Never add state rows to national rows, and
   never add a provider-level file to a geography file.
2. **Reconcile stored totals against `Avg_*_Amt × services`** before trusting either.
   When they agree to 0.000000%, the column semantics are confirmed. Make this an
   explicit assertion, not a spot check.
3. **Never sum beneficiary counts across HCPCS codes.** Counts are suppressed below 11
   and a patient appears in many codes. Suffix every beneficiary column
   `_NOT_unique_patients` so no downstream reader can mistake it.
4. **Provider counts summed across codes are not headcounts.** A supplier appears once
   per code, so a cross-code sum can inflate the true NPI count by >20×. Report both,
   labelled. Distinct headcounts come from the provider-level file.
5. **Allowed ≠ paid.** Allowed includes beneficiary cost-sharing and third parties.
   Always report both.
6. **State rows will not exactly sum to national** (−0.5% to −1% is normal, from state
   suppression). Use state rows for *share*, never for market size.

## Suppression

Provider/supplier files lose 5–30% of spending to suppression. State observable coverage
in every output, and label concentration metrics (top-N share, HHI) as *estimates* —
suppression hides small suppliers, so it systematically understates fragmentation.

## Look for structural breaks before modelling growth

Before computing any CAGR or YoY, print the full per-code time series for the biggest
codes. CMS changes HCPCS definitions, units of measure and payment policy, producing
jumps of 10×–70× that look like explosive growth and are not. A code flat for nine
years that suddenly moves 70× is a coding change, not demand.

```sql
SELECT data_year, tot_srvcs, allowed_amt FROM nat_code_year
WHERE HCPCS_Cd = ? ORDER BY data_year;
```

Flag these explicitly in the deliverable and refuse to underwrite volume models built on
them until the CMS payment-policy documentation is checked.

## Taxonomy coverage auditing

RBCS classifications pool billions into generic "Other" buckets and are unusable as a
commercial segmentation spine. Build a HCPCS-range + keyword taxonomy instead, and audit
coverage **by dollars, not by code count** — dollar-weighted coverage is what matters,
and code-count coverage hides the money.

- Evaluate rules in priority order (code range → keyword → RBCS fallback) and record the
  winning rule per code in a `Class_Basis` column so any assignment is traceable.
- Target ≥95% dollar coverage by explicit rules. Re-audit after every taxonomy edit.
- **Verify suspicious subcategory totals against product names.** A category that is
  implausibly small or large is usually a code-range boundary error, e.g. `500 <= n <= 599`
  when you meant `5500 <= n <= 5599`, or a range that swallows an unrelated family
  (oxygen concentrators E1390/E1392 landing in wheelchair accessories).
- Make roll-ups mutually exclusive and **assert that the segment roll-up equals the
  national total** — that assertion catches most classification bugs.
- Make the taxonomy join idempotent: drop/exclude the taxonomy columns before re-joining,
  or a second run fails on the duplicate column.

## Pitfalls

- Provider files use `Rfrg_NPI` / `HCPCS_CD`; geography files use `HCPCS_Cd`. Column names
  are not consistent across CMS files — `DESCRIBE` every one first.
- `read_csv()` on a `.parquet` file gives a confusing parser error mentioning quotes and
  delimiters. Use `read_parquet()`.
- Joining on a column alias with `USING` fails in DuckDB (`column does not exist on left
  side of join`). Join on the real column names.
- `ORDER BY <alias> DESC` can silently fail to sort in a grouped query. Sort in Python
  too when the order matters for a report.
- Use `ARG_MAX(desc, data_year)` to pick the latest description per code across years.

## Place-of-service: what each DMEPOS file does and does not carry

**The DMEPOS PUF has no place-of-service dimension at all.** I checked every column of
`geo`, `ref` (referring provider) and `sup` (supplier): the only setting-adjacent field is
RUCA (rural/urban commuting area). There is no ASC, hospital, or facility-type column. That
is structural, not a data gap — DMEPOS is a *home-use* benefit, so anything consumed inside
a surgery center is paid through the ASC facility fee, a different dataset entirely.

Where the setting dimension does live:

| Dataset | File pattern | Setting field | Covers ASC? |
|---|---|---|---|
| Physician & Other Practitioners – by Provider and Service | `PHY_R26_P05_V10_D24_Prov_Svc.csv` | `Place_Of_Srvc` | **No — verified only `O` and `F` appear** |
| Outpatient Hospitals – by Provider and Service | `MUP_OUT_RY26_P04_V10_DY24_Prov_Svc.csv` | CCN + `APC_Cd` | No ASC rows; APC level ≠ POS 24 |
| Inpatient Hospitals – by Provider and Service | `MUP_INP_RY26_P03_V10_DY24_PrvSvc.CSV` | CCN | No |
| Provider of Services / QIES file | `Hospital_and_other.DATA.Q3_2026.csv` | `PRVDR_CTGRY_CD` + `PRVDR_CTGRY_SBTYP_CD` | Roster only — certified facilities, **no utilization or payment** |

So: POS code 24 (Ambulatory Surgical Center) is real and documented in CMS's
place-of-service code set, but **no public CMS PUF publishes ASC-level utilization or
payment**. Do not promise an ASC cut from public data. To get it you need ASC claims
(Hospital/HRI outpatient claims, or a commercial vendor such as Merative/Symphony,
Optum, or a payer feed) — which is a purchase, not a download.

Useful corollary: the *surgery → home handoff* is visible even when the in-ASC
consumption is not. Comparing what a specialty refers by code family separates
post-procedural products from chronic home-use ones (e.g. urologists refer 59% of coude-tip
catheters but <1% of the bulk intermittent-catheter code, which is a primary-care market).

## External regulatory grounding

The openFDA device classification API is free, needs no key, and answers directly:

```
https://api.fda.gov/device/classification.json?search=device_name:%22Catheter,%20Urological%22&limit=8
```

URL-encode with `quote(q, safe=':"()')` — **do not include a space in `safe`**, it produces
`InvalidURL: URL can't contain control characters`. Exact device-name phrases 404 on names
you'd expect to work; fall back to an unquoted keyword search on `device_name`. Returns
device class, product code, regulation number, submission type and GMP-exemption flags.

**A HCPCS code does not map one-to-one to an FDA classification** — map by product family
and cite which FDA record you used. Real finding worth checking every time: invasive
glucose sensors (CGM) are Class III requiring a PMA, not a 510(k).

## Unit-of-measure traps (these produce silent, plausible-looking wrong output)

**Never pass a per-unit value through the millions/billions formatter.** A `mm(x) =
"${x/1e6:,.1f}M"` helper applied to `allowed_2024/services_2024` yields `$0.0M` for *every*
row — A4239's $262.85 unit price renders as `$0.0M`, and it survives review because
`$0.0M` reads like "negligible" rather than a bug. Give per-unit values their own
formatter (`pu(x) = f"${x:,.2f}"`) and keep `mm()` for real totals only.

- Audit **every** column whose header ends in `/unit`, `per unit`, `unit price`, or `$/…`,
  and check the formatter call on each — one shared table-render line is enough to leak the
  bug into several tables at once (it appeared in both the top-20 and the unit-economics
  table from the same mistake). Formats are usually copied between table rows, so fixing
  one occurrence is not evidence the others are fixed.
- Also check **markdown/report companions** generated by a different script — they often
  have their own near-identical helper set (`m`, `mm`, `pc`) with the same defect.
- Two decimals, not zero: per-unit prices legitimately span ~$0.006 to ~$62,000 across
  codes. `f"${x:,.0f}"` silently truncates a $0.19/unit drug to `$0`. Render 2dp and let
  the wide range be visible — it is itself a finding (different billing conventions: per
  unit, per day, per month).
- **Render a genuine zero as `—`, not `$0.0M`.** Otherwise a true zero and a formatting
  artifact are indistinguishable to the reader, which is exactly how this bug hid.
- Verify by searching the *rendered output* for the bug pattern (`$0.0M` as an exact
  string, after checking it isn't a substring of `$30.0M`/`$50.0M`) and by re-parsing the
  generated table back into cells — never by trusting the generator script's exit code.

## Deliverables

Render the HTML report to PDF with Chrome headless — no extra Python dependency:

```
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --disable-gpu \
  --no-sandbox --no-pdf-header-footer --virtual-time-budget=25000 \
  --print-to-pdf=out/report.pdf "file://$PWD/out/report.html"
```

The `CVDisplayLink`/`task_policy_set` stderr messages are harmless. Verify by extracting
text with `pypdf` (use `/usr/bin/python3` — it has it) and confirming expected strings are
present and the page count is sane.

Embed charts as base64 PNGs so the HTML is self-contained, and ship the interactive filter
table as an inline JSON array with vanilla-JS filtering — no CDN, no build step.
