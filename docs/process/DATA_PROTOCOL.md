# DATA_PROTOCOL.md
# Dual-purpose: Agent commands [Agent] + Personal checklist ✓
# Read at the start of every data session.
# Create ANALYSIS_LOG.md in project root before Phase 1.
#
# FILE LOADING RULE:
# Code/pipeline session   → load PROJECT_MAP.md only
# Analysis/content session → load ANALYSIS_LOG.md only
# Do not load both unless explicitly needed.
#
# SEPARATION RULE:
# PROJECT_MAP.md   = code and pipeline decisions ("what was built and how")
# ANALYSIS_LOG.md  = analytical interpretations and content ("what it means")

---

## PHASE 0 — Decision Anchor (Interactive)

[Agent] Based on the project description, propose exactly 3 strategic decision
questions this analysis could anchor to. Be specific to the domain and context.
Present them clearly and ask: which one to pursue, or does the user have a
different decision in mind? Do not proceed until one anchor is confirmed and
logged in ANALYSIS_LOG.md [BUSINESS_FRAMING].

Format your 3 proposals as:
  Option A: "A [stakeholder role] will [specific action] based on this finding."
  Option B: ...
  Option C: ...

✓ Can I complete this sentence before we start?
  "A stakeholder will _______ differently because of this analysis."

---

## PHASE 1 — Pre-Data Framing

[Agent] Before opening any data file, document in ANALYSIS_LOG.md [BUSINESS_FRAMING]:
- Confirmed decision anchor
- 3–5 analytical questions the data should answer
- Domain assumptions (operational/clinical knowledge about this context)
- Domain benchmarks and thresholds relevant to this project
  (e.g., WHO cold chain: 2–8°C / pharmacy access: X per 10,000 population)
  Search and confirm these before the session begins if unknown.
- Data assumptions (expected schema, formats, completeness)
- Expected findings: what would confirm vs. surprise you

Stop. Do not access the data file until this is written.

✓ Are my questions written before I see the data?
✓ Have I written down what I expect to find — so I notice when I'm wrong?

---

## PHASE 2 — Data Profiling

[Agent] First look only. Do not clean yet. Document in ANALYSIS_LOG.md [TECHNICAL_DECISIONS]:
- Schema vs. expectation gaps
- Missing data: is the pattern random or systematic?
- Duplicate record count and likely cause
- Type mismatches (dates as strings, IDs as floats, etc.)
- Outlier flags — flag only, do not act

Report findings and wait for instruction before moving to Phase 3.

✓ Am I describing what I see — not what I expected to see?
✓ Does any missing data pattern suggest a real operational event?

---

## PHASE 3 — Context-Aware Cleaning

[Agent] For every cleaning action, before executing:
- State what you are changing and why
- If missing data may represent a real event (failed delivery, unreported
  incident, system outage): isolate it — do not delete it
- Log every decision in ANALYSIS_LOG.md [TECHNICAL_DECISIONS]:
  format: "Changed: ___ | Reason: ___ | Risk if wrong: ___"

Principle: Decision-ready data over perfectly clean data.

✓ Would a domain expert agree with this cleaning decision?
✓ Am I deleting data or discovering what the absence means?

---

## PHASE 4 — Analysis

[Agent] Anchor every metric to the Phase 0 decision anchor.
For every finding, complete this sentence before reporting it:
  "This means a decision-maker should ______."
If you cannot complete it: the finding is not decision-relevant. Skip or defer.
Log surprising findings in ANALYSIS_LOG.md [DISCOVERIES].

✓ Does every number I'm reporting change something for someone?
✓ Am I reporting facts or am I reporting what the facts mean?

---

## PHASE 5 — Visualization

[Agent] Before building any chart, state the question it answers:
  "This chart answers: ______."
If no clear question: do not build the chart.
Propose chart type with one-line justification for the choice.
Log in ANALYSIS_LOG.md [TECHNICAL_DECISIONS]: "Chart: ___ | Answers: ___"

✓ Would removing this chart lose information the decision-maker needs?
✓ Is the chart type the clearest way to answer this specific question?

---

## PHASE 6 — Findings & Limitations

[Agent] Deliver findings in this exact structure:

1. DECISION ANSWER
   Direct response to the Phase 0 anchor. One paragraph.

2. TOP 3 OPERATIONAL INSIGHTS
   What the data actually means — not what it shows.
   Format: "The data reveals ___, which means ___."

3. LIMITATIONS (mandatory — never skip)
   What this analysis cannot tell you, and why.
   Minimum 2 limitations. Be specific.

4. CONTENT SEEDS
   2–3 specific moments from this analysis worth a post or video segment.
   Format: "POST: ___" or "VIDEO MOMENT: ___"

Log everything in ANALYSIS_LOG.md [DISCOVERIES], [FINDINGS], [CONTENT_SEEDS].

✓ Have I answered the Phase 0 decision anchor directly?
✓ Have I been honest about what this data cannot say?
✓ Would I be comfortable if a senior analyst reviewed my limitations section?

---
---

## ANALYSIS_LOG.md — Template

*Copy this to your project root at the start of every project.*
*Update it throughout the session — not just at the end.*
*This file is your content creation infrastructure.*

---

# ANALYSIS_LOG — [PROJECT NAME]
# Date started: YYYY-MM-DD
# Decision anchor: [confirmed in Phase 0]
#
# WRITING RULES (context window protection):
# [BUSINESS_FRAMING], [FINDINGS]: bullets only, max 15 words per bullet
# [TECHNICAL_DECISIONS]: format "Item | Reason | Risk" — one line per entry
# [DISCOVERIES]: max 2 sentences per entry — capture the insight, not the story
# [CONTENT_SEEDS]: one line per seed — enough to reconstruct the idea later
# NO paragraph writing anywhere in this file

---

[BUSINESS_FRAMING]
→ Feeds: Video 1 — Business Problem & Stakeholder Thinking

- Decision anchor: ...
- Stakeholder role: ...
- What they will do differently: ...
- Trade-offs identified: ...
- Assumptions going in: ...
- Assumptions that held: ...
- Assumptions that failed: ...
- Why this problem matters operationally: ...

---

[TECHNICAL_DECISIONS]
→ Feeds: Video 2 — Pipeline & Architecture Choices

- Data source: ... | Format: ... | Quality level on arrival: ...
- Cleaning decision: ... | Reason: ... | Risk if wrong: ...
- Architecture choice: ... | Why this approach: ...
- What surprised me in the data structure: ...
- What could break in a real production setting: ...
- What I would do differently at scale: ...

---

[DISCOVERIES]
→ Feeds: Video 3 — Reflection & Lessons Learned

- Expected and confirmed: ...
- Unexpected finding: ...
- Finding I almost missed: ...
- Assumption that failed — and what it revealed: ...
- What changed in my thinking during this analysis: ...
- Question this analysis raised that I cannot answer yet: ...

---

[FINDINGS]
- Decision answer: ...
- Insight 1: The data reveals ___ which means ___
- Insight 2: ...
- Insight 3: ...
- Limitation 1: This analysis cannot tell you ___ because ___
- Limitation 2: ...

---

[CONTENT_SEEDS]
→ Feeds: LinkedIn posts + video moments

- POST: ...
- POST: ...
- VIDEO MOMENT: ...
- VIDEO MOMENT: ...
- UNANSWERED QUESTION (good for next project): ...

