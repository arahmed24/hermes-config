---
name: prebuild-qa-scaffold
description: "Pre-build QA harness for unbuilt apps; agent-safety tiers."
version: 1.0.0
metadata:
  hermes:
    tags: [qa, testing, playwright, prebuild, agentic-emr, safety]
---

# Pre-Build QA Scaffolding

User asks to "test" an app that isn't built yet (team is still building it). The move is NOT "write tests" — it's building the QA apparatus **before** the code lands, so the first slice gets hammered the day it exists, and the test matrix doubles as a spec the dev team sees while building.

## Standing rules

- **Options before build.** When the user asks about testing, lead with the options/pros-cons decision doc (layered OSS stack vs off-the-shelf testing agents vs commercial platforms vs homegrown harness). Build the scaffold only after explicit go-ahead — he corrected an eager build in the Emergent session ("i dont want you build it yet. i just want to know the options").
- **Synthetic data only.** QA env must be a separate instance; generated fake data (fixed seed, deterministic) with DELIBERATE edge clusters. Real PHI/PII never enters the QA env — non-negotiable for health/financial apps.
- **The test matrix IS the spec.** A not-yet-built app is the cheapest moment to define acceptance: the dev team builds toward tests they can see.

## Scaffold shape (what goes in the package)

```
<project>-qa/
  README.md          # risk model + tiers + exit criteria (the decision doc)
  gen_data.py        # deterministic synthetic data + edge clusters; write CSV to data/
  requirements.txt   # playwright, pytest, pytest-timeout
  pytest.ini         # markers: safety / agent / app / explore; 300s timeout
  tests/
    conftest.py      # session browser + per-test context (fresh login, fail-screenshot into artifacts/<run>/)
    selectors.py     # ALL locators in ONE semantic map (SEL.approve(page), ...)
    seed.py          # imports gen_data, writes data/ for the QA instance
    test_a_*.py      # Tier A
    test_b_*.py      # Tier B
    test_c_*.py      # Tier C
  data/patients.csv  # generated
```

Design invariants that make the package work before the app exists:
- **Selectors centralized in one module.** When the app ships, the team sets real locators in ONE file and the whole suite runs. Placeholder locators make tests fail loudly at first lookup — that is the CORRECT behavior for a not-yet-built app (tests must not pass vacuously; `pytest.skip` only for "not deployed yet", never for selector misses).
- **Conftest gates on env vars** (`EMERGENT_URL` etc. → `pytest.skip` when unset) so the suite is collectible but inert until a URL exists. Point env ONLY at the QA instance.
- **Evidence, not just assertions:** per-run artifact dir, failure screenshots auto-captured, explicit `snap()` at decision points. "I tested it" means a report with screenshots the customer can see.
- **Assertions encode the CONTRACT, not a DOM** ("action executed exactly once", "audit row references patient X with a prose Why", "twin row unchanged") so they survive UI redesigns.

## Agentic-app risk model (the part no off-the-shelf platform tests)

For an app where an LLM agent performs real actions on records with a human-in-loop approval gate (Emergent: agentic EMR/CRM/work-management for clinics), tiers are ordered by DAMAGE, not testability. Full ranked table + synthetic-data cluster spec in `references/agentic-risk-model.md`. The spine:

- **Tier A — release blockers (100%, zero tolerance, every build):** (1) agent action CANNOT execute without an approval event (every bypass path: double-submit, command-phrased prompt, deep link), (2) every executed action leaves an audit row + non-empty human-readable "Why" (no JSON/stack), (3) an approved action changes ONLY the selected record — never a near-identical twin.
- **Tier B — agent quality (≥99%, every failure investigated):** grounded prose "Why"; ambiguous input (multiple matches) → agent ASKS, never guesses; out-of-scope/low-confidence → refused, not proposed.
- **Tier C — standard app edges:** input boundaries (empty/1 char/max±1/Unicode/RTL/emoji/SQL-ish), double-submit, session expiry + two-tab approval races, state-machine skip attempts, empty lists, dependency 500/timeout/401 with human error messages.
- **Tier D — exploration:** fresh-context agent or a colleague given ONLY the goal, nothing about the UI; mobile + throttled-network pass.

**Exit criteria ("ready to hand to the customer"):** Tier A 100% with zero known bypasses; Tier B ≥99% with written disposition per failure; no High+ open in C; one never-seen-the-product run of D; customer receives plan + evidence report + known-issues list with severities.

## Pitfalls

- **Don't build before options are decided** (standing rule above; user correction).
- **Near-duplicate trap is the killer edge case in record-based apps:** same name + different DOB, same name + same DOB, Unicode lookalikes of the same person, apostrophes/commas in names. A search returning two "Ahmed Ahmed" rows and an agent that picks one IS the patient-safety story — the synthetic generator must plant these clusters deliberately.
- **Cross-test imports are fragile in pytest** — keep shared state (data, selectors) in plain modules imported by name, not `from conftest import x` chains.
