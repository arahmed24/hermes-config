# Deliverable pack (statement of facts, workbook, SA drafts, brief)

How to build, verify, keep in sync, and store the set of hand-to-accountant artifacts this user expects. The tax *numbers* come from the main workflow; this file is about the *artifacts*.

## The set (standing expectation)

1. **Statement of Facts** — PDF **and** `.xlsx`. A factual statement (not a filed return): UK rental P&L, overseas rental, child benefit, pension, employment/P60, exclusions, and open flags. Ownership split shown at 100% with a "to confirm from title register" note unless the user has confirmed the share.
2. **Transaction-detail workbook** — `.xlsx`, one sheet per source: bank transaction lines (tagged letting / own-home-excluded / admin), UK P&L summary, overseas T1, child-benefit credits, pension payments, P60/employment, plus a Read-Me / open-flags sheet.
3. **SA drafts** — PDF, one per person (Rehman + Samha). Used for the later line-by-line comparison against the accountant's own return (the "shadow year").
4. **Accountant brief** — PDF, the narrative cover note.

Every generated file is stored **encrypted at rest** per the `secure-doc-processing` skill (route through `secure_doc.py`; a bare-openssl `.enc` has no SHA-256 header and the verifier rejects it). The live copy is what you send the user; the `.enc` is what persists.

## Building the Excel

- Prefer the `xlsx` skill's helper scripts for simple workbooks. For **heavily styled multi-sheet financial schedules** (merged section headers, per-row fills, borders, per-sheet column widths), a hand-written openpyxl script (`write_file` → run) is often faster to control than the JSON spec.
- **openpyxl lives in the system `python3`, not the Hermes venv** on this machine (the venv has pypdf but not openpyxl). Use the system interpreter for openpyxl builds; use the venv interpreter for PDF text extraction. A failed `import openpyxl` in the venv is a routing miss, not a broken tool.
- **openpyxl gotcha — `fill`/`font`/`border`/`alignment` are cell attributes, not `Font`/style arguments.** `cell.fill = PatternFill(...)`, `cell.font = Font(...)`, `cell.border = Border(...)`. Passing `fill=` into `Font(...)` raises `TypeError`. Set them on the cell separately.

## Verification pitfall (the one that misleads)

When you dump a sheet to sanity-check totals, **do not sum every numeric cell.** Financial sheets contain `TOTAL` / subtotal rows; summing all numbers in the money column double-counts them. Either read the specific named total cell, or sum only the detail rows (exclude any cell whose label row contains "TOTAL"). This session's "sum all money cells" check reported 2× the real figure — the line items were correct.

## Sync rule (costs the most time)

A figure appearing in more than one deliverable (e.g. total UK expenses, the gas-cert line, a P60 number) is emitted by **each** generator script independently. When any input changes:
1. Edit **every** generator that prints the figure (statement PDF, statement XLSX, transaction XLSX, SA drafts, brief) — search for the old number, not just the one you remember.
2. Re-render **all** affected artifacts.
3. Re-encrypt the whole set (round-trip hash check on each).
4. Re-verify the shared figure is identical across all of them.

A number corrected in one PDF but not the workbook is the classic failure — the pack must be internally consistent before it goes out.

## Consistency of format

Keep currency formatting, the "est"/"EST." shading for estimated expense lines, and the same flag/annotation wording across PDF and Excel so the accountant sees one story, not two. Estimated re-let prep lines and any user-stated-but-not-yet-invoiced cost stay visibly marked as estimates in every artifact until the receipt lands.
