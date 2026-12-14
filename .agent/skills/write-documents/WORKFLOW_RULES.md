# Workflow Document Rules

Rules for writing workflow documents with GOOD/BAD examples.

**Writing quality:** Apply `APAPALAN_RULES.md` to all workflow content. Key rules for workflows: APAPL-PR-07 (be specific), APAPL-BR-02 (sacrifice grammar for brevity), APAPL-ST-01 (goal first), APAPL-NM-01 (one name per concept).

## Rule Index

Header (HD)
- WF-HD-01: Frontmatter with description field required
- WF-HD-02: Include Goal and Why after title
- WF-HD-03: Brief description - no AGEN verb references
- WF-HD-04: Scope boundary - clarify what workflow does NOT do (optional)

Structure (ST)
- WF-ST-01: Mode Branching for independent procedures, Context Branching for object types; no jump-and-return routes
- WF-ST-02: Steps must be numbered and actionable
- WF-ST-03: Include MUST-NOT-FORGET section
- WF-ST-04: Verification by kind of output: guard lines for facts, `/verify` for judgement output
- WF-ST-05: Include Output format with expected structure
- WF-ST-06: Use Quality Gate for final checklist
- WF-ST-07: Phase and step enumeration starts at 1 with no gaps
- WF-ST-08: Parameters block: every placeholder with source and default, precedence stated once
- WF-ST-09: Judgement steps start with `Judgement:` and name input, output and instruction file
- WF-ST-10: Mandatory Re-read lists only files a main-path step uses

References (RF)
- WF-RF-01: Workflow references use inline code: `/verify`
- WF-RF-02: Skill references use @skills: format: `@skills:skill-name`
- WF-RF-03: No hardcoded paths - use placeholders
- WF-RF-04: Cross-references use relative paths from `[AGENT_FOLDER]`
- WF-RF-05: Never replicate rule content from referenced files - reference by ID only (prevents drift and dependency problems)

Content (CT)
- WF-CT-01: Avoid AGEN verbs in prose descriptions
- WF-CT-02: Write out acronyms on first usage (agent-only audience, APAPL-PR-14 does not apply)
- WF-CT-03: Avoid Markdown tables - use lists
- WF-CT-04: Avoid emojis - use text equivalents
- WF-CT-05: Product names spelled correctly
- WF-CT-06: APAPALAN requires examples - precision over brevity
- WF-CT-07: No Document History, Version History or changelog section in rule files and other LLM-consumed instruction files (workflows, skills, standalone prompts handed to an assistant); a `**Version**: X.Y (YYYY-MM-DD)` header line is allowed - history costs tokens on every run and old entries read as instructions
- WF-CT-08: Examples use generic placeholders, never real project data, never nonsensical or humorous content
- WF-CT-09: References in skill files only to `[AGENT_FOLDER]`-internal files, never project-specific documents
- WF-CT-10: Each rule stated once; MUST-NOT-FORGET items point to the step that holds the rule

Execution (EX)
- WF-EX-01: Optimize for autonomous execution - no confirmation gates unless destructive
- WF-EX-02: Reasoning score and tool-call count of the main path decide the treatment
- WF-EX-03: Workflow script only at the threshold and after a passed net check; one script call per phase
- WF-EX-04: Guards are facts: measured value, expected value with source, one failure action
- WF-EX-05: Report, don't narrate: only failed guard lines between steps, fixed report at the end
- WF-EX-06: Self-contained main path: the workflow file is the only instruction file; run scripts, never read them
- WF-EX-07: Batch writes: one edit per file per run, tracking files once at the end

Branching (BR)
- WF-BR-01: Branching follows WF-ST-01: Modes select procedures, CONTEXT-SPECIFIC entries select rules
- WF-BR-02: Fallback is `Default: [X]` with at most one exception condition; default context `Other`; no question
- WF-BR-03: Gate checks use checkbox format
- WF-BR-04: Use Trigger section for invocation patterns
- WF-BR-05: Named handoffs: input of another workflow triggers `/[workflow]` through a guard fact

## Table of Contents

- [Frontmatter Format](#frontmatter-format)
- [Header Block](#header-block)
- [MUST-NOT-FORGET Section](#must-not-forget-section)
- [Mandatory Re-read Section (WF-ST-10)](#mandatory-re-read-section-wf-st-10)
- [Modes Section (WF-ST-01)](#modes-section-wf-st-01)
- [GLOBAL-RULES Section](#global-rules-section)
- [CONTEXT-SPECIFIC Section (WF-ST-01, WF-BR-02)](#context-specific-section-wf-st-01-wf-br-02)
- [Steps Format](#steps-format)
- [Phase and Step Enumeration](#phase-and-step-enumeration)
- [Parameters Section (WF-ST-08)](#parameters-section-wf-st-08)
- [Judgement Steps (WF-ST-09)](#judgement-steps-wf-st-09)
- [Gate Checks](#gate-checks)
- [Stuck Detection (FR-13)](#stuck-detection-fr-13)
- [Verification Section (WF-ST-04)](#verification-section-wf-st-04)
- [Workflow References](#workflow-references)
- [Skill References](#skill-references)
- [Path Placeholders](#path-placeholders)
- [Acronyms](#acronyms)
- [Scope Boundary](#scope-boundary)
- [Output Format](#output-format)
- [Trigger](#trigger)
- [Quality Gate](#quality-gate)
- [Each Rule Once (WF-CT-10)](#each-rule-once-wf-ct-10)
- [Reasoning Score and Tool-Call Count (WF-EX-02)](#reasoning-score-and-tool-call-count-wf-ex-02)
- [Script at the Threshold (WF-EX-03)](#script-at-the-threshold-wf-ex-03)
- [Autonomous Execution (FR-22)](#autonomous-execution-fr-22)

## Frontmatter Format

**BAD:**
```yaml
---
name: verify
type: workflow
---
```

**GOOD:**
```yaml
---
description: Verify work against specs and rules
auto_execution_mode: 1
---
```

## Header Block

Include Goal and Why after title.

**BAD:**
```markdown
# Verify Workflow

Verify work against specs, rules, and quality standards.

## Required Skills
...
```

**GOOD:**
```markdown
# Verify Workflow

Verify work against specs, rules, and quality standards.

**Goal**: Validated work with all issues identified and labeled

**Why**: Prevents shipping bugs, spec violations, and rule breaks

## Required Skills
...
```

## MUST-NOT-FORGET Section

Simple list of critical items. No subheadings or explanations.

**BAD:**
```markdown
## MUST-NOT-FORGET

### Critical Rules
The following rules must be followed:

1. **Rule 1**: Prerequisites ensure required documents exist
   - This is important because...
   
2. **Rule 2**: Run verification after completion
   - Verification catches issues early...
```

**GOOD:**
```markdown
## MUST-NOT-FORGET

- Prerequisites ensure required documents (SPEC, IMPL, TEST) exist
- GLOBAL-RULES apply BEFORE any code change
- Impact Assessment is MANDATORY before implementation
- Run `/verify` after implementation complete
```

## Modes Section (WF-ST-01)

A `Modes` list maps input facts to modes with one default; each mode is a numbered sequence from start to final output; no "jump to", no "return here". A workflow with one procedure has `## Steps` instead. A mode may use Context Branching; a context never selects a mode.

**BAD:**
```markdown
## Step 2: Route to context-specific process

If the input is a PDF, run the PDF conversion. After the script completes, proceed to Step 3.

## Step 3: Return here

Continue with the main flow.
```

**GOOD:**
```markdown
## Modes

- API keys file exists → Mode A (default)
- No API keys file → Mode B

## Mode A: Transcribe

1. runner -Script transcribe-image-to-markdown.py -Expected 180 -LogFolder [W]/_agentwork --input-pdf [PDF] --phase run --working-folder [W]
2. Report
```

## Mandatory Re-read Section (WF-ST-10)

List only files whose content a main-path step uses, each with the step that uses it. `FAILS.md` and tracking files are read by `/prime` and at session start, not per invocation.

**BAD:**
```markdown
## Context Refresh

Before starting, you should read relevant documents based on the current mode.
In session mode, read session documents. In project mode, read project documents.
```

**BAD:**
```markdown
## Mandatory Re-read

SESSION-MODE: NOTES.md, PROBLEMS.md, PROGRESS.md, FAILS.md

PROJECT-MODE: README.md, !NOTES.md, FAILS.md
```

**GOOD:**
```markdown
## Mandatory Re-read

- `[SESSION_FOLDER]/NOTES.md` - translation settings (Step 2)
```

## GLOBAL-RULES Section

Universal rules that apply before context-specific steps.

**BAD:**
```markdown
## Rules

- Do impact assessment
- Check scope
- Various other rules that may or may not apply
```

**GOOD:**
```markdown
## GLOBAL-RULES

Apply to ALL contexts before any context-specific steps.

1. Trace scope - identify all affected artifacts
2. Assess impact - what depends on changes
3. Define verification - checkpoints to catch regressions
```

## CONTEXT-SPECIFIC Section (WF-ST-01, WF-BR-02)

One H2 entry per object type with the lines Detect, Read, Check. A mode step detects the context (Detect lines in listed order, first match wins); entries hold no steps and never route back into a mode. The last entry is `Other` (default context).

**BAD:**
```markdown
# CONTEXT-SPECIFIC

## IMPL exists

1. Read IMPL plan
2. Execute steps in order
3. Run tests after each step

## SPEC only (no IMPL)

1. Run `/write-impl-plan` first
2. Then proceed with IMPL steps

## No Context Match

1. Ask user for clarification
```

**GOOD:**
```markdown
# CONTEXT-SPECIFIC

## SPEC document

- Detect: filename starts with `_SPEC_`
- Read: `SPEC_RULES.md`
- Check: SPEC-* IDs

## Other

- Detect: no earlier entry matched
- Read: `core-conventions.md`
- Check: Text Style
```

## Steps Format

Numbered, actionable, concise.

**BAD:**
```markdown
## Workflow

First, you should analyze the context to understand what documents exist.
Then, you need to gather the relevant input by reading the documents.
After that, execute the main action of the workflow.
Finally, write the output to the appropriate location.
```

**GOOD:**
```markdown
## Mode A: Analyze

1. Read `ANALYSIS_RULES.md`
2. runner -Script analyzer.py -Expected 60 -LogFolder [W]/_agentwork --input [FILE]
3. Read `GUARD` lines; any FAIL → On Guard Failure
4. Judgement: group findings per `ANALYSIS_RULES.md` AN-GR-01
5. Report
```

## Phase and Step Enumeration

Phases and top-level steps start at `1` and increase by `1` with no gaps. Do not use `Phase 0` / `Step 0` to mean "pre-flight" — pre-flight work is Phase 1. Do not skip numbers when reordering.

**BAD:**
```markdown
## Phase 0: Pre-Flight Checks
...
## Phase 1: Capture
...
## Phase 3: Update
```

**GOOD:**
```markdown
## Phase 1: Pre-Flight Checks
...
## Phase 2: Capture
...
## Phase 3: Update
```

Same rule applies to `Step N`, `Stage N`, `Part N` and any other numbered top-level section type.

**Sub-numbering must be numeric only** (`1.1`, `1.2`, `1.3`). Alphabetic sub-numbering (`1a`, `1b`, `1c`) is **not allowed** because it breaks sortability, does not nest further (no `1a.i`), and mixes numeric and alphabetic scales in one identifier. Sub-numbering starts at `.1` under its parent and increments by 1 with no gaps.

**BAD:**
```markdown
## Phase 2: DOM Extraction

### 2a. Anthropic
### 2b. OpenAI Standard
### 2d. Model ID Resolution
```

**GOOD:**
```markdown
## Phase 2: DOM Extraction

### 2.1 Anthropic
### 2.2 OpenAI Standard
### 2.3 Model ID Resolution
```

## Parameters Section (WF-ST-08)

Every placeholder has a source and a default; state precedence once.

**BAD:**
```markdown
## Step 2: Run translation

Use 48 workers.
```

**GOOD:**
```markdown
## Parameters

- `[WORKERS]` - invocation argument, else session `NOTES.md`, else 48

Precedence: invocation argument → session `NOTES.md` → workspace `NOTES.md` → default
```

## Judgement Steps (WF-ST-09)

Judgement steps start with `Judgement:` and name input, output and instruction file.

**BAD:**
```markdown
## Step 3: Translate

Review the output and fix issues.
```

**GOOD:**
```markdown
## Step 3: Judgement

Judgement: translate each chunk file of `[CHUNK_FOLDER]` into `[TARGET_FILE]` per `TRANSLATION_RULES.md` TR-IC-01
```

## Gate Checks

Checkbox format with Pass/Fail actions.

**BAD:**
```markdown
## Transition Check

Before moving to the next phase, ensure:
- All steps are implemented
- Tests pass
- No TODOs remain

If all conditions are met, proceed. Otherwise, continue working.
```

**GOOD:**
```markdown
## Gate Check: IMPLEMENT→COMPLETE

- [ ] All steps from IMPL plan implemented
- [ ] Tests pass
- [ ] No TODO/FIXME left unaddressed

Pass: Run `/verify` | Fail: Continue implementing
```

## Stuck Detection (FR-13)

Clear threshold and actions.

**BAD:**
```markdown
## If Things Go Wrong

If you encounter problems, try to fix them. If you can't fix them,
ask for help or document the issue somewhere.
```

**GOOD:**
```markdown
## Stuck Detection

If 3 consecutive attempts fail:
1. Add a PROBLEMS.md entry with the failing step and last error
2. Default: stop and report
3. Exception: independent items remain → defer this item and continue with the next
```

## Verification Section (WF-ST-04)

Facts (files exist, counts, sizes, states) are verified by guard lines; judgement output (transcribed, translated or written text, reviewed code, specifications) ends with a Quality Gate whose last item runs `/verify`. Judge-model scores reported as a guard count as verified. Fact-only workflows and quality workflows (`/verify`, `/critique`, `/fact-check`, `/reconcile`, `/drift-detect`, `/improve`) have no `/verify` step.

**BAD:**
```markdown
## Final Steps

Make sure everything is correct before finishing.
```

**GOOD (fact-only):**
```markdown
## Verification

Guard summary in Report; no `/verify` step.
```

**GOOD (judgement output):**
```markdown
## Quality Gate

- [ ] All steps completed
- [ ] Output matches expected format
- [ ] MNF items addressed
- [ ] Run `/verify`
```

## Workflow References

Use inline code format with slash prefix.

**BAD:**
```markdown
Run the verify workflow after completion.
See the implement workflow for details.
```

**GOOD:**
```markdown
Run `/verify` after completion.
See `/implement` for details.
```

## Skill References

Use @ format with skill name.

**BAD:**
```markdown
Read the coding conventions skill for Python rules.
Use write-documents for templates.
```

**GOOD:**
```markdown
Read @skills:coding-conventions for Python rules.
Use @skills:write-documents for templates.
```

## No Content Replication

Never copy rule descriptions, examples, or checklists from a referenced file. Reference by file + rule ID. If the source changes, replicas drift silently.

**BAD** (replicates rule content - creates maintenance dependency):
```markdown
Effective Writing (see APAPALAN_RULES.md)
- APAPL-CM-01: Accountable commitments - every commitment states action, deliverable, and timing
- APAPL-CM-02: Labeled questions and requests - own paragraph, blank-line separated, labeled
- APAPL-CM-03: Time precision - weekday + ISO date, timezone when scheduling
```

**GOOD** (reference only):
```markdown
Effective Writing - see `APAPALAN_RULES.md` Communication (CM) section: APAPL-CM-01, APAPL-CM-02, APAPL-CM-03
```

**GOOD** (in MNF or workflow steps - ID-only reference):
```markdown
- APAPL-CM-01, APAPL-CM-02, APAPL-CM-03 apply to every draft
- Verify against Anti-Pattern Index in `CONVERSATION_HUMANIZING_RULES.md`
```

## Each Rule Once (WF-CT-10)

Each rule is stated once; MUST-NOT-FORGET items point to the step that holds the rule.

**BAD:**
```markdown
## MUST-NOT-FORGET

- Never delete originals

## Step 2: Convert

Never delete originals.

## Step 4: Report

Never delete originals.
```

**GOOD:**
```markdown
## MUST-NOT-FORGET

- Never delete originals (Step 4)

## Step 4: Archive

Never delete originals; move the old file to `[ARCHIVE_FOLDER]`.
```

## Path Placeholders

Never hardcode paths.

**BAD:**
```markdown
Output to `E:\Dev\IPPS\_Sessions\current\output.md`
Read from `.devin/skills/pdf-tools/`
```

**GOOD:**
```markdown
Output to `[SESSION_FOLDER]/output.md`
Read from `[AGENT_FOLDER]/skills/pdf-tools/`
```

**Standard placeholders:**
- `[WORKSPACE_FOLDER]` - Workspace root
- `[PROJECT_FOLDER]` - Project root (monorepo)
- `[SESSION_FOLDER]` - Current session folder
- `[AGENT_FOLDER]` - `.devin/` or `.claude/`
- `[PROMPTSYSTEM_FOLDER]` - Current PromptSystem version

## Acronyms

Write out on first usage.

**BAD:**
```markdown
Check MNF items before completing.
Run VCRIV pipeline for quality.
```

**GOOD:**
```markdown
Check MUST-NOT-FORGET (MNF) items before completing.
Run Verify-Critique-Reconcile-Implement-Verify (VCRIV) pipeline for quality.
Run Fact-check-Reconcile-Implement-Verify (FACRIV) pipeline for factual verification.
```

## Scope Boundary

One line clarifying what workflow does NOT do.

**BAD:**
```markdown
This workflow finds assumptions and logic flaws. It does not check formatting.
Use /verify for convention compliance. There is no overlap between these workflows.
```

**GOOD:**
```markdown
Scope: Logic flaws only. Use `/verify` for conventions.
```

## Output Format

Show expected output structure inline.

**BAD:**
```markdown
## Output

**After building sequence (Step 1):**
**Executed**: [item description]
**Result**: [OK/FAIL]
**Remaining**: [count] items
```

**GOOD:**
```markdown
## Output

`Executed: [item] | Result: OK/FAIL | Remaining: [N]`
```

## Trigger

How workflow is invoked.

**BAD:**
```markdown
## When to Use

This workflow can be triggered when the user reports a failure,
or when the agent suspects something might be wrong.
```

**GOOD:**
```markdown
## Trigger

- `/fail [description]` - User reports failure
- `/fail` - Agent detects issue
```

## Quality Gate

Final checklist before completion.

**BAD:**
```markdown
## Final Checklist

Before completing, you should verify that:
- The workflow rules were re-read
- Findings were included in entry
- Severity was correctly classified
```

**GOOD:**
```markdown
## Quality Gate

- [ ] Rules re-read
- [ ] Findings documented
- [ ] Severity classified
```

## Generic Examples

Examples in workflows must use generic placeholders or fictional names. Never reference real project filenames, session names, failure IDs, or user-specific content. Workflows are reusable across projects.

Never use nonsensical, whimsical, or humorous examples. LLMs interpret playful content as a quality signal and will reproduce the tone in output. All examples must be professional and instructive.

**BAD** (real project data):
```markdown
- Example: scope `_INFO_DIGLDR_10-BENCHMARKS.md` → `_INFO_DIGLDR_10-BENCHMARKS_DEFERRED_IMPROVEMENTS.md`
```

**BAD** (nonsensical/humorous):
```markdown
Q1: Why should pigs be kept as pets?
  Q1A1: They are beautiful.
  Q1A2: They could be bred to fascinating variations.
```

**GOOD** (generic, professional):
```markdown
- Example: scope `_INFO_CRAWLER_SOURCES.md` → `_INFO_CRAWLER_SOURCES_DEFERRED_IMPROVEMENTS.md`
```

## Reasoning Score and Tool-Call Count (WF-EX-02)

Reasoning score and tool-call count of the main path decide the treatment. Record main path, score and TC in the review output (`/verify`, `/improve`), never in the workflow file.

Procedure: 1) name the main path; 2) list every step on it in execution order, including steps reached by jumps; 3) mark judgement steps (0 points); 4) score each other step with the highest matching value; 5) sum, note recurring 3-point steps; 6) apply the threshold, record in the review output.

Points:
- **0** - literal command or action, every parameter sourced. Example: `Run render.py --list-templates`
- **1** - placeholder filled from a named source, or the Context Branching entry selected by its Detect line. Example: `[SESSION_FOLDER]` from `NOTES.md`
- **2** - something unstated must be derived. Example: two modes both apply and the workflow names no precedence
- **3** - the agent produces code or interprets a prose guard on every run. Example: "write a temp script to scan the folder and delete old files"

Threshold: 0-3 none; 4-7 runbook rewrite; 8+ or a recurring 3-point step → script candidate, net check decides.

Tool-call count: `TC = R + c x C + E + L`
- **R** - file reads, one per started 800 lines
- **C** - runner calls; c = 1 after the runner change
- **E** - file writes and edits
- **L** - log checks while a long command runs

Net check: `score_after < score_before` and `TC_after <= TC_before`.

**BAD:**
```markdown
## Workflow

1. Detect context
2. Decide how many workers
3. Write a temp script to run the tool
4. Check the output looks right
```

**GOOD:**
```markdown
## Modes

- API keys file exists → Mode A (default)

## Mode A: Translate

1. Read `TRANSLATION_RULES.md`
2. runner -Script translation.py -Expected 30 -LogFolder [W]/_agentwork --phase prepare --input [FILE]
3. Judgement: translate each chunk per `TRANSLATION_RULES.md` TR-IC-01
4. runner -Script translation.py -Expected 10 -LogFolder [W]/_agentwork --phase check --input [FILE]
5. Report

Score: Mode A = 2 (parameter precedence) + 0 (script prepare) + 0 (judgement) + 0 (script check) + 0 (report) = 2. TC = 3R + 2 x 1C + 1E + 0L = 6.
```

## Script at the Threshold (WF-EX-03)

Workflow script only at the threshold and after a passed net check; one script call per phase. Place the script in the owning skill; extend an existing script with a new phase before creating a new file.

Net check: the script must lower the reasoning score or keep the tool-call count flat: `score_after < score_before` and `TC_after <= TC_before`.

**BAD:**
```markdown
## Mode A: Transcribe

1. runner -Script transcribe.py --phase convert
2. runner -Script transcribe.py --phase transcribe
3. runner -Script transcribe.py --phase stitch
```

**GOOD:**
```markdown
## Mode A: Transcribe

1. runner -Script transcribe-image-to-markdown.py -Expected 180 -LogFolder [W]/_agentwork --input-pdf [PDF] --phase run --working-folder [W]
```

## Guards (WF-EX-04)

Guards are facts: measured value, expected value with source, one failure action. Failure-action set: `retry once`, `fallback to [MODE]`, `stop and report`. Second failure of a retry → stop and report. Same guard failing in 3 runs → stop and report plus a PROBLEMS.md entry. Exit code 2 → run `--help` once, correct arguments, retry once; second exit 2 → stop and report.

**BAD:**
```markdown
## Step 3: Check output

Check that the output looks complete.
```

**GOOD:**
```markdown
## Mode A: Transcribe

1. runner -Script transcribe-image-to-markdown.py -Expected 180 -LogFolder [W]/_agentwork --input-pdf [PDF] --phase run --working-folder [W]
2. Read `GUARD` lines; any FAIL → On Guard Failure
3. Report

## On Guard Failure

- `pages_converted`: JPG count = PDF page count (Poppler `pdfinfo`) → retry once
- `exit=2` → run `--help`, correct arguments, retry once; second exit 2 → stop and report
```

## Report (WF-EX-05)

Report deliverables, guard summary and next step. Only failed guard lines appear between steps; the fixed report at the end.

**BAD:**
```markdown
## Step 1: Extracted data

I extracted the contact list from the chat context.

## Step 2: Created file

I created the output file.

## Step 3: Verified

Everything looks correct.
```

**GOOD:**
```markdown
## Report

- Deliverables: `[SESSION_FOLDER]/contacts.md`
- Guards: 4 PASS, 0 FAIL
- Next step: review the file and run `/commit` if accepted
```

## Self-Contained Main Path (WF-EX-06)

The workflow file is the only instruction file on the main path; run scripts, never read them. The workflow names the exact command with placeholders.

**BAD:**
```markdown
## Step 2: Run translation

Read `SKILL.md`, then run the script with suitable flags.
```

**GOOD:**
```markdown
## Mode A: Translate

1. runner -Script translation.py -Expected 30 -LogFolder [W]/_agentwork --phase prepare --input [FILE]
2. Read `GUARD` lines; any FAIL → On Guard Failure
3. Judgement: translate each chunk per `TRANSLATION_RULES.md` TR-IC-01
4. runner -Script translation.py -Expected 10 -LogFolder [W]/_agentwork --phase check --input [FILE]
5. Read `GUARD` lines; any FAIL → On Guard Failure
6. Report

## On Guard Failure

- `exit=2` → run `--help`, correct arguments, retry once; second exit 2 → stop and report
```

## Batch Writes (WF-EX-07)

One edit per file per run; tracking files once at the end.

**BAD:**
```markdown
## Step 1

Edit `PROGRESS.md` to mark In Progress.

## Step 2

Do the work.

## Step 3

Edit `PROGRESS.md` to mark Done.
```

**GOOD:**
```markdown
## Report

1. Write the deliverable file
2. Update `PROGRESS.md` and `NOTES.md`
```

## Named Handoffs (WF-BR-05)

Input of another workflow triggers `/[workflow]` through a guard fact.

**BAD:**
```markdown
## Step 2: Scanned PDF

The PDF has no text layer. Convert it to markdown somehow.
```

**GOOD:**
```markdown
## On Guard Failure

- `text_extracted` FAIL → run `/transcribe [PDF]`, then continue at Step 2 with `[DocName].md`
```

## Autonomous Execution (FR-22)

Workflows must execute without unnecessary pauses. Request confirmation only for destructive actions. For ambiguous cases, take the default with its one exception condition and state the interpretation once before Step 1.

**Destructive** (confirmation required): deleting or overwriting content that is lost for good - neither committed in git nor named rebuildable or scaffolding (`.tmp_` prefix, `__` prefix, `_agentwork/` folder) - and sending external messages (emails, posts).

**Ambiguous** (no confirmation): take the default with its one exception condition and state the interpretation once before Step 1.

**Non-destructive** (no confirmation): creating new files, extracting data, reading context, populating templates, setting defaults. User can review and edit output after.

**BAD:**
```markdown
## Step 2: Extract Data

Extract contact information from chat context.

Present extracted data to user for confirmation before proceeding.

## Step 3: Read Variables

Read translation settings from NOTES.md.

Present the values to the user for confirmation.

## Step 4: Create File

Create the output file.
```

**GOOD:**
```markdown
## Step 2: Extract Data

Extract contact information from chat context.
Proceed directly to file creation. User can review and edit after.

## Step 3: Read Variables

Read translation settings from NOTES.md.
If missing, add with defaults.

## Step 4: Create File

Create the output file.
```

## GRUC Verification (Guides, Rules, Checks)

GRUC documents are skill resource files consumed by LLMs. They have distinct verification requirements from human-facing documents. Detect by: filename pattern `*_GUIDES.md`, `*_RULES.md`, or `*_CHECKS.md` inside a skill folder.

### Branching by GRUC Type

**Guide (`*_GUIDES.md`)** - Strategic decision instructions:
- Numbered decision steps present (not free prose)
- No verification checklists (those belong in `*_RULES.md`)
- Purpose stated in first line (what to read BEFORE doing what)
- References companion `*_RULES.md` for verification
- Each section is actionable (tells agent what to DO, not what to know)

**Rules (`*_RULES.md`)** - Verification criteria with examples:
- Rule Index present at top (all rule IDs listed with one-line descriptions)
- Every non-trivial rule has BAD/GOOD example pair
- Rule IDs use consistent prefix format: `[PREFIX]-[CATEGORY]-[NN]`
- No Document History section (WF-CT-07)
- Rules are testable (can answer yes/no for any given artifact)

**Checks (`*_CHECKS.md`)** - Execution-time verification lists:
- Each check item has: action + evidence + failure indicator
- Checks reference rule IDs they verify
- Ordered by execution sequence (not alphabetical, not by importance)
- Can be consumed as a checklist during workflow execution

### Common GRUC Requirements (all three types)

- No visual-only formatting (no bold for emphasis, no filler phrases) - LLMs cannot see bold
- No Markdown tables - use lists (WF-CT-03)
- No emojis (WF-CT-04)
- Examples use generic placeholders only (WF-CT-08)
- No redundancy with referenced files (`core-conventions.md`, templates, other rule files)
- Self-contained: agent must not need external context beyond referenced companion files (WF-CT-09)
- References point only to files within `[AGENT_FOLDER]` (skills, workflows, rules). Never reference project-specific research (`Docs/`, `_INFO_*.md`), external URLs, or documents outside agent folder hierarchy
- APAPALAN: precise, minimal, goal-first (APAPL-PR-07, APAPL-BR-02, APAPL-ST-01)
- MECT: one name per concept, no synonyms across the document (APAPL-NM-01)

### GRUC Verification Checklist

- [ ] Correct file type detected (_GUIDE / _RULES / _CHECKS)
- [ ] Type-specific requirements met (see branching above)
- [ ] No visual-only formatting (bold used only in BAD/GOOD labels)
- [ ] No Markdown tables
- [ ] No emojis
- [ ] All examples generic and professional (no project data, no humor)
- [ ] No Document History section
- [ ] No redundancy with companion files or `core-conventions.md`
- [ ] All references point to `[AGENT_FOLDER]`-internal files only (WF-CT-09)
- [ ] APAPALAN/MECT compliance in all content
- [ ] All rule IDs unique and consistently formatted
