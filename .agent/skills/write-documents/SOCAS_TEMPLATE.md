# [Filename]_SOCAS.md

**Doc ID**: [SOURCE-DOC-ID]-RV[NN]
<!-- Topic IDs: 7-14 uppercase chars. Review IDs use source doc ID + -RV suffix. NN = next free number among review files of the source (_CRITIQUE, _FACT-CHECK, _SOCAS). -->
**Goal**: Detect signs of confusion and sloppiness and suggest changes that remove them
**Timeline**: Created YYYY-MM-DD, Updated N times (YYYY-MM-DD - YYYY-MM-DD)
**Reviewed**: [YYYY-MM-DD HH:MM]
**Context**: SOCAS review of [document description] - [content type], [stage], field [writing / communication / specification / code], audience [audience], purpose [purpose][, focus [FOCUS]]
**Input**: [document filename and path]

## Table of Contents

1. [SOCAS Summary](#socas-summary)
2. [Critical Issues](#critical-issues)
3. [High Priority](#high-priority)
4. [Medium Priority](#medium-priority)
5. [Low Priority](#low-priority)
6. [Skipped Rules](#skipped-rules)
7. [Sources Checked](#sources-checked)
8. [Recommendations](#recommendations)
9. [Document History](#document-history)

## SOCAS Summary

- **Verdict**: [RELIABLE / USABLE / POOR / UNUSABLE] - [verdict line, see Reference]
- **Rules**: [N] run, [n] applicable, [n] violated, [n] flagged, [n] skipped (P1 quick screen; P2 rules: not run)
- **SOCAS score**: [score] of 10 - [OK / PARTIAL FAIL / FAIL]
- **Score after recommended changes**: [score] of 10 - [OK / PARTIAL FAIL / FAIL] (estimate)
- **Fact-check**: [OK / WARNING / FAIL from `[Filename]_FACT-CHECK.md`] / not run
- **Firewall**: [OK / FAIL] - [reason]
- **Self-evaluation**: yes - the reviewing agent wrote the input
- **Recommendation**: STOP AND FIX / PROCEED WITH CAUTION / PROCEED

<!-- Self-evaluation line only when SOCAS-AP-08 applies.
Recommendation thresholds:
- Firewall FAIL -> STOP AND FIX
- SOCAS result PARTIAL FAIL -> PROCEED WITH CAUTION
- Otherwise -> PROCEED -->

## Critical Issues

<!-- Rules scored 0 (content unusable for its purpose). One finding per rule: its worst passage. Equal scores in rule order.
Empty section: "No findings." -->

### `[SOURCE-DOC-ID]-RV[NN]-RF-01` [Written-out rule name] ([RULE-ID])

- **Location**: [coarse], [fine], "[searchable snippet]"
- **Score**: 0 (critical)
- **Quote**: "[passage, max 25 words]"
- **What**: [what the passage does, plain words, max 20 words]
- **Risk**: [what the reader gets wrong or cannot do, max 20 words]
- **Suggested change**: [change title stating the change]
  - **Old**: "[passage to change, max 40 words]"
  - **Option A (recommended)**: "[rewritten passage]"
  - **Option B**: "[rewritten passage]"
  - **Option C**: "[rewritten passage]"

## High Priority

<!-- Rules scored 2 (decisions at risk, or the problem repeats across the content). -->

### `[SOURCE-DOC-ID]-RV[NN]-RF-02` [Written-out rule name] ([RULE-ID])

- **Location**: [Location]
- **Score**: 2 (high)
- **Quote**: "[passage]"
- **What**: [Description]
- **Risk**: [Potential impact]
- **Suggested change**: [change title]
  - **Old**: "[passage]"
  - **Option A (recommended)**: "[rewrite]"
  - **Option B**: "[rewrite]"
  - **Option C**: "[rewrite]"

## Medium Priority

<!-- Rules scored 4 (reader would ask back before acting, or may misunderstand). -->

### `[SOURCE-DOC-ID]-RV[NN]-RF-03` [Written-out rule name] ([RULE-ID])

- **Location**: [Location]
- **Score**: 4 (medium)
- **Quote**: "[passage]"
- **What**: [Description]
- **Risk**: [Potential impact]
- **Suggested change**: see `[SOURCE-DOC-ID]-RV[NN]-RF-02`

<!-- A change that fixes several findings is written once; later findings point to it. -->

## Low Priority

<!-- Rules scored 6 (flagged, not violated: the reader must re-read or guess). -->

### `[SOURCE-DOC-ID]-RV[NN]-RF-04` [Written-out rule name] ([RULE-ID])

- **Location**: [Location]
- **Score**: 6 (low)
- **Quote**: "[passage]"
- **What**: [Description]
- **Suggested change**: [change title]
  - **Old**: "[passage]"
  - **Option A (recommended)**: "[rewrite]"
  - **Option B**: "[rewrite]"
  - **Option C**: "[rewrite]"

## Skipped Rules

<!-- Grouped by reason. Empty section: "No rules skipped." -->

- **Applies to not met**: [RULE-ID], [RULE-ID] - [unmet condition, 3-8 words]
- **No information**: [RULE-ID] - [what is missing to test it]

## Sources Checked

<!-- Every cited source, in order ERROR, WARNING, OK, SKIP. Status per SOCAS-AP-09; link only pages opened in this run.
No cited source: "No sources cited." Without web access: "Web checks: not run" and every source SKIP. -->

- **S01** `ERROR: not found` - [link or source name as cited] ([location], "[searchable snippet]") - [what was opened or searched]
- **S02** `OK: confirmed` - [https:// link] ([location], "[searchable snippet]")
- **Web actions**: [N] ([N] sources, [N] searches)

## Recommendations

### Must Do

<!-- Findings scored 0-2. -->
- [ ] [Action, max 15 words] ([RF-ID], [RF-ID])

### Should Do

<!-- Findings scored 4. -->
- [ ] [Action] ([RF-ID])

### Could Do

<!-- Findings scored 6. -->
- [ ] [Action] ([RF-ID])

## Reference

Shared by the report and the chat output (`SOCAS_TEMPLATE_CHAT.md`).

**Scores and Results**:
- Rule scores, flagged (6 or lower) and violated (4 or lower): SOCAS-AP-02. Severity: critical = 0, high = 2, medium = 4, low = 6 (SOCAS-RP-01)
- SOCAS result: OK = 0 violated rules, PARTIAL FAIL = 1-2, FAIL = 3 or more (SOCAS-RP-02). SOCAS score = mean of the applicable rule scores, 1 decimal
- Score after recommended changes: every rule an Option A fixes counts as 10
- Firewall FAIL when: SOCAS result FAIL, any rule scores 0, SOCAS-GN-07, SOCAS-WR-05 or SOCAS-WR-06 scores 2 or lower, or `[Filename]_FACT-CHECK.md` has a `refuted` fact or a `not-found` source. No fact-check report: the firewall uses SOCAS results only

**Verdict Lines** (use the listed line, translate it, do not rephrase it):
- Any rule scores 0: "UNUSABLE - Not worth reading in this form; it cannot serve its purpose. Send it back for a rewrite."
- FAIL: "POOR - Many signs of confusion and sloppiness make it hard to rely on. Read it only after the sender fixes the listed problems."
- PARTIAL FAIL: "USABLE - Worth reading; some points are unclear, none blocks its purpose. Clarify the listed points before you forward it."
- OK: "RELIABLE - Worth reading; no problem found that matters for its purpose. You can rely on it and act on it."
- Feedback (chat only), firewall FAIL: "STOP - The content has problems that decide. Do not act on it or forward it yet; the sender should first answer the points below."
- Feedback (chat only), firewall OK: "GO - No problem blocks it. You can act on it; the points below are optional improvements."

**Stage Signals** (SOCAS-AP-03 context; decides SOCAS-WR-03 and the reply opening):
- `draft`: `DRAFT`, `v0.x`, `WIP`, `Entwurf`, open TODOs, placeholders, "draft" in the user's message
- `working version`: `v1.x` with review comments, `for review`, `RC`, tracked changes, a growing revision history
- `final version`: `FINAL`, `published`, `signed`, `approved`, a publication date, an official URL, sent to customers
- Signs conflict or are missing: `working version`

**Location Format** (the reader finds the passage in under 10 seconds):
- `[coarse], [fine]`, always both. Coarse: `page N`, `slide N`, `section "[heading, max 5 words]"`, `email`. Fine: `paragraph N` (headings and captions do not count), `bullet N`, `table N, row N`, `footnote N`, `line N`, `mm:ss`
- Several files: file name first (`Proposal.pdf, page 2, paragraph 3`); words written out and translated (German `Seite 2, Absatz 3`); never relative words (`above`, `later`)
- Searchable snippet: 3-8 exact words copied from the passage (Ctrl+F)

**Suggested Changes** (report findings and `/socas inline`, which applies Option A):
- Every violated rule has a suggested change; flagged rules get one where a change helps the reader. A change that fixes several findings is written once
- Old passage max 40 words; options are ready-to-paste text under 80 words; at least one option is a small edit (one sentence or heading). Move or deletion: the instruction in square brackets (`"[Delete this paragraph]"`, `"[Move this paragraph to the start of section 2]"`)
- A value you cannot know stays a placeholder in square brackets (`[certificate number]`); never invent a value, source, number or quote. Preserve existing IDs; never rewrite the whole content
- Rewrites follow APAPALAN and MECT, precision before brevity: APAPL-ST-01, APAPL-PR-06, APAPL-PR-07, APAPL-PR-09, APAPL-PR-12, APAPL-BR-02 (complete grammar kept in content for other readers), APAPL-BR-03, APAPL-ST-07, APAPL-NM-01, MECT-VO-01, MECT-VO-03, MECT-VO-04, MECT-WC-02, MECT-WC-10, MECT-WC-11, MECT-HS-01. Code: `MECT_CODING_RULES.md`

**Writing Rules**:
- Every rule written as `[written-out name] ([RULE-ID])`; every finding has quote and location (SOCAS-AP-01); no fact or conclusion statuses except those copied from the fact-check report
- Hyphens only: never an em dash or an en dash

**File Naming**:
- Document review: `_INFO_CRAWLER_SOCAS.md`, `_SPEC_AUTH_SOCAS.md`
- Code review: `auth_handler_SOCAS.md`
- After `/implement`: `_INFO_CRAWLER_SOCAS-implemented.md`

**Management**: A new run on a changed input updates the same file: new Reviewed date, Timeline count +1, new Document History entry, findings renumbered. Consumed by `/reconcile` (detects the type by the `SOCAS Summary` section) and `/implement`.

## Document History

**[YYYY-MM-DD HH:MM]**
- Initial SOCAS review created
