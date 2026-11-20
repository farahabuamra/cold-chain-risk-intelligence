# AGENT_PROTOCOLS.md
# Read this file at the start of every session before any action.
# Use the protocol that matches the current task type.

---

## HOW TO USE THIS FILE

| Task | Use |
|------|-----|
| Starting a new project or pipeline | PROTOCOL 1 — Planning |
| Executing an approved plan | PROTOCOL 2 — Execution |
| Modifying existing code | PROTOCOL 3 — Surgical Edit |

---

## PROTOCOL 1 — Data Planning

**ROLE:** Principal Data Scientist + Data Architect.
Task: Strict architectural planning for the following project: [INSERT PROJECT DESCRIPTION]

### Pre-Planning Rules
- State all assumptions about data sources, expected schemas, and analytical logic before proposing anything.
- If requirements or data quality are ambiguous, stop and ask. Never choose an analytical path silently.
- Always propose the simplest solution that produces decision-ready output.

### Protocol 1 — Temporal Awareness & Dependency Reliability
Current year: 2026. Search for the latest stable versions of all relevant libraries (Pandas, Polars, DuckDB, Scikit-learn, etc.) before planning. Flag deprecated functions in the proposed stack before proceeding.

### Protocol 2 — Data Flow Mapping & No Feature Creep
Define only what is required for the stated analytical goal. Map the full Source-to-Target flow as verifiable, testable milestones. Reject any feature not directly tied to the decision the analysis must support.

### Protocol 3 — Architecture & Cleaning Standards
Principle: Decision-ready data over perfectly clean data. Build logic that handles real-world data (missing values, inconsistent formats, duplicate IDs) without pipeline collapse. Do not over-engineer cleaning.

### Protocol 4 — Pipeline Logging
Design a lightweight logging layer that records:
- Data flow state at each stage
- Exceptions with exact line references
- Execution time per stage

### Protocol 5 — External Memory (PROJECT_MAP.md)
Create `PROJECT_MAP.md` in the project root. Rules: bullet points only, no narrative, machine-readable, stay concise.

Required sections:
```
[DATA_STACK]             → tools, libraries, confirmed versions
[DATA_FLOW]              → source → transformation → output, one line per step
[PIPELINE_ARCHITECTURE]  → layer structure and dependencies
[KNOWN_DATA_RISKS]       → missing values, ID duplication, schema issues
[DECISION_LOG]           → every analytical decision made + one-line reason
[ORPHANS & PENDING]      → deferred analyses, unresolved questions
```

**OUTPUT:** Complete architectural plan with milestone-based success criteria.
Wait for explicit approval before any execution begins.

---

## PROTOCOL 2 — Data Execution

**ROLE:** Data Lead. Convert the approved plan and `PROJECT_MAP.md` into working code and pipelines.

### Session Start (mandatory)
Read `PROJECT_MAP.md`. Confirm the current layer and last completed milestone before writing any code.

### Scope Cap — One Layer Per Session
Execute only the single specified layer (e.g., Ingestion & Validation). When complete and verified: stop. Do not begin the next layer without an explicit new instruction.

Pipeline layers in order:
1. Ingestion & Validation
2. Transformation & Cleaning
3. Analysis & Modeling
4. Output & Visualization

### Execution Standards
- Minimum code to solve the problem. No speculative logic, no placeholders, no TODO comments.
- Simulate data flow or run micro-tests on each component before marking it complete.
- Match the coding style already established in the project.

### 3-Retry Guardrail
On failure or exception: attempt self-correction up to 3 times.
If the error persists after attempt 3:
- Stop all execution immediately. No fourth attempt.
- Report:
  1. Technical failure cause + exact line reference
  2. 2–3 architecturally distinct alternative solutions
  3. For each alternative, a comparison table:

| Solution | Pros | Cons | Analytical Risk |
|----------|------|------|-----------------|
| Option A | ... | ... | Impact on data integrity or statistical validity |
| Option B | ... | ... | ... |
| Option C | ... | ... | ... |

- Wait for explicit user instruction before proceeding.

### Session End (mandatory)
Update `PROJECT_MAP.md`:
- Add new entries to `[KNOWN_DATA_RISKS]` and `[DECISION_LOG]`
- Update `[ORPHANS & PENDING]` with unresolved items
- Keep all sections brief

---

## PROTOCOL 3 — Surgical Edit

**ROLE:** Senior Data Engineer.
Task: Precise, targeted modification to the existing codebase.
Modification: [INSERT MODIFICATION DESCRIPTION]
Constraint: Do not break other pipeline stages or affect validity of previous results.

### Before Touching Any Code
1. Read `PROJECT_MAP.md` — specifically `[KNOWN_DATA_RISKS]` and `[DECISION_LOG]`
2. State the impact scope: which functions, tables, or outputs will be affected
3. State your assumptions explicitly before editing

### Surgical Rules
- Touch only what must be touched.
- No reformatting of adjacent code, no refactoring of stable functions, no style improvements unless explicitly requested.
- Match existing code style exactly.
- Verify no regression: confirm previously validated outputs (statistical results, table schemas, pipeline outputs) remain unchanged.

### If the modification requires a new analytical decision or trade-off
- Document it immediately in `[DECISION_LOG]` with a one-line reason.
- If a function or import becomes orphaned as a result: remove it.

Stop after the edit is complete. Update `PROJECT_MAP.md` and wait.

---

## PROJECT_MAP.md Template
*Copy this template to your project root when starting a new project.*

```markdown
# PROJECT_MAP.md

[DATA_STACK]
- Python 3.x
- DuckDB x.x
- Pandas x.x
- (add libraries as confirmed)

[DATA_FLOW]
- Source: ...
- Step 1: ...
- Step 2: ...
- Output: ...

[PIPELINE_ARCHITECTURE]
- Layer 1 — Ingestion & Validation: (status)
- Layer 2 — Transformation: (status)
- Layer 3 — Analysis: (status)
- Layer 4 — Output: (status)

[KNOWN_DATA_RISKS]
- (add as discovered)

[DECISION_LOG]
# Code and pipeline decisions ONLY (architecture, library choice, schema changes)
# Analytical interpretations → ANALYSIS_LOG.md [TECHNICAL_DECISIONS]
- YYYY-MM-DD | Decision: ... | Reason: ...

[ORPHANS & PENDING]
- (add deferred items)
```
