# Prompts File Rules

Rules for `_PROMPTS_[NN]-[Topic].md` files. Verifiable from the artifact alone.

**Writing quality:** Apply `APAPALAN_RULES.md` to all prompt content. Key rules: APAPL-PR-07 (be specific), APAPL-BR-02 (sacrifice grammar for brevity), APAPL-ST-01 (goal first), APAPL-NM-01 (one name per concept).

## Rule Index

Format (FT)
- PRMT-FT-01: First fence must appear before any non-commentary content (optional frontmatter per PRMT-FT-08)
- PRMT-FT-02: Fence length 3-9 backticks, outer exceeds deepest inner
- PRMT-FT-03: Separator `---` between every pair of consecutive prompts
- PRMT-FT-04: Commentary between prompts and before first prompt; notes MUST be in HTML comments; density limits apply; exception: Sequence Overview (PRMT-OV-01)
- PRMT-FT-05: At least one prompt per file
- PRMT-FT-06: No content outside fences intended for the model
- PRMT-FT-07: Heading consistency - headings recommended (SHOULD); if used, all prompts MUST have headings
- PRMT-FT-08: Optional execution frontmatter - YAML block at file start with execution hints
- PRMT-FT-09: prompt_system frontmatter empty when user requests workflow independence
- PRMT-FT-10: Prompt Marker with file ID inside fence in all sequences; with plan summary when using planning document; file ID excludes the run-mode suffix

Overview (OV)
- PRMT-OV-01: Sequence Overview section with 10 labelled fields between frontmatter and first prompt
- PRMT-OV-02: Done check is machine-checkable and proves the sequence already ran
- PRMT-OV-03: Collection and Run mode fields match the filename

Collection (CL)
- PRMT-CL-01: Files of a collection after the first carry a run-mode suffix `-Sequential` or `-Parallel`; single files carry none
- PRMT-CL-02: Collection files are isolated by default (own working folder, own cards, own artifacts); a `-Parallel` file writes nothing its run wave writes or reads
- PRMT-CL-03: Collection files commit only collectively, in `-Sequential` files: at start only if `-Parallel` files of the previous run wave left changes, and at end
- PRMT-CL-04: The first file of a collection never carries a suffix; suffixes look backward

Structure (ST)
- PRMT-ST-01: Every prompt has an identifiable objective
- PRMT-ST-02: Implementation prompts include constraints; mechanical constraints by reference to card 00 "Standing constraints"
- PRMT-ST-03: Implementation prompts include verification criteria
- PRMT-ST-04: Reasoning modes mixed in one prompt only within the run budget; each mode's output named
- PRMT-ST-05: Numbered task items per prompt at or below the Items value of the model row; standing-constraint and protocol lines do not count

Sequence (SQ)
- PRMT-SQ-01: No contradiction between prompts
- PRMT-SQ-02: Dependent prompts reference prior output explicitly
- PRMT-SQ-03: Commentary documents expected state between prompts
- PRMT-SQ-04: Interleaved verification prompts after every checkpoint interval of implementation prompts with judgement output, plus a final checkpoint per file
- PRMT-SQ-05: Final prompt requires clickable summary artifact list with heading, what was done / file contents, and clickable links with descriptions

Content (CT)
- PRMT-CT-01: Objectives are specific and verifiable
- PRMT-CT-02: Constraints state what NOT to do
- PRMT-CT-03: Verification criteria are observable or machine-checkable
- PRMT-CT-04: No micromanaged implementation steps as objectives; deterministic steps name the exact script call
- PRMT-CT-05: Precision over token savings (APAPALAN priority order)
- PRMT-CT-06: Signal redundancy preserved (MECT deliberate redundancy)
- PRMT-CT-07: Examples over descriptions for format and behavior
- PRMT-CT-08: Workflow execution on standalone lines without backticks (execution verb = execution required)
- PRMT-CT-09: Formatting discipline inside fences (no tables, no emojis, structure over decoration)
- PRMT-CT-10: Workflow references in backticks when not executing (no execution verb = reference only)
- PRMT-CT-11: Leverage existing workflows whenever possible
- PRMT-CT-12: Prefer agent tools over shell commands for file search and read operations
- PRMT-CT-13: Timestamp from request metadata, not extrapolated or estimated
- PRMT-CT-14: Banned-term sweep recording must not spell banned literals

Self-Contained (SC)
- PRMT-SC-01: Self-contained opening — context-loading directive, "treat earlier conversation as compacted", step identifier
- PRMT-SC-02: No conversation dependency — no "the previous step" or "as discussed above" without naming where output lives in a file
- PRMT-SC-03: Each implementation prompt starts with `prompt-protocol.py start` and ends with `prompt-protocol.py end` (two calls)
- PRMT-SC-04: Chain length limit — default max 10 implementation prompts per file (verification checkpoints do not count), [ACTOR] may set another limit; longer sequences continue in the next numbered prompts file
- PRMT-SC-05: Prompt file name uses the topic and a 2-digit sequence number; card 00 is `__CARD_00-Rules.md`
- PRMT-SC-06: Planning document reference — prompt sequences from planning documents must reference the document by filename and step ID
- PRMT-SC-07: `start` guards: session anchor, step open, prior artifacts, collect commit (only with `--commit-paths`, PRMT-CL-03); `end` guards: step marked, progress appended, commit created
- PRMT-SC-08: `start` outputs DATA findings and never_again lines; `end` outputs DATA unrelated_changes

Execution (EX)
- PRMT-EX-01: One prompt per turn - prompts are never concatenated into a single model submission
- PRMT-EX-02: Agent must not self-execute prompt files - writing a prompt file and running all prompts in one response circumvents the format
- PRMT-EX-03: Execution authority - prompts in _PROMPTS_*.md files carry implicit execution authority, agent must complete without asking for confirmation

Hang Safety (HS)
- PRMT-HS-01: One-line hang-safety clause required in implementation prompts
- PRMT-HS-02: Banned command list must be project-specific (in the robustness card)
- PRMT-HS-03: Expected runtimes for command executions (in the robustness card); no time limit on any command
- PRMT-HS-04: Hang handling is not restated in prompts (generic rule + runtime-check line)
- PRMT-HS-05: Process cleanup is not restated in prompts (runner kills the whole tree)
- PRMT-HS-06: No interactive commands (stdin, pager, key wait, confirmation prompt, 2>&1 blocking)
- PRMT-HS-07: Verification names specific test files and residual sweeps
- PRMT-HS-08: Prior-step verification for dependent prompts
- PRMT-HS-09: Targeted test scope — specific test files during implementation, full suite only in final verification
- PRMT-HS-10: Spec-code consistency check in Verify when prompt changes code with associated spec
- PRMT-HS-11: Agent tool limits copied verbatim into the robustness card; prompts reference the card, never restate token numbers

Robustness (RB)
- PRMT-RB-01: Findings card designated for the sequence
- PRMT-RB-02: Findings card named in card 00; no per-prompt directive line
- PRMT-RB-03: Findings card read at prompt startup for unresolved entries
- PRMT-RB-04: Glitches filed in findings card before end-of-prompt commit
- PRMT-RB-05: Glitch entry format: what, expected, actual, root cause, resolution, prevention
- PRMT-RB-06: Card system end-of-prompt protocol includes findings-card update step
- PRMT-RB-07: Session PROBLEMS.md records deferred problems and prompts stopped by a repeated failure
- PRMT-RB-08: Fails card designated; exactly one runtime-check line per implementation prompt

Naming (NM)
- PRMT-NM-01: Filename follows `_PROMPTS_[NN]-[Topic].md` pattern; collection files append `-Sequential` or `-Parallel` (PRMT-CL-01)
- PRMT-NM-02: Topic is CamelCase description of purpose
- PRMT-NM-03: [NN] is zero-padded sequence number starting at 01, enforcing execution order across multiple files
- PRMT-NM-04: Topic contains domain prefix ensuring [NN]-[Topic] uniqueness across session; topic under 30 chars

## PRMT-FT-01: Leading Fence Required

The first Opening Fence must appear before any non-Commentary content. Commentary (headings, notes, the Sequence Overview per PRMT-OV-01) is allowed before the first prompt. Optional Execution Frontmatter (per PRMT-FT-08) may appear before Commentary. No other YAML frontmatter.

**BAD** (non-execution YAML frontmatter):
```markdown
---
title: Setup Prompts
---

`` `
Create a new Next.js project with TypeScript.
`` `
```

**GOOD** (optional execution frontmatter per PRMT-FT-08):
`````markdown
---
intended_model: claude-sonnet-4-5
context_window_size: 200k
effort: high
prompt_system: IPPS
---

## Prompt 1 - Create project

```
Create a new Next.js project with TypeScript.
```
`````

**GOOD** (commentary heading before first fence, no frontmatter):
`````markdown
## Prompt 1 - Create project

```
Create a new Next.js project with TypeScript.
```
`````

## PRMT-FT-02: Fence Length

Each prompt chooses its own fence length (3-9 backticks). The outer fence MUST be longer than the deepest inner fence within that prompt.

**BAD** (inner fence closes the outer fence):
``````markdown
```
Write a README containing:
```bash
npm install
```
```
``````

**GOOD** (outer fence longer than inner):
``````markdown
````
Write a README containing:
```bash
npm install
```
````
``````

## PRMT-FT-03: Separator Between Prompts

Every pair of consecutive prompts requires a `---` separator line between the closing fence and the next opening fence.

**BAD** (missing separator):
`````markdown
```
First prompt.
```

```
Second prompt.
```
`````

**GOOD:**
`````markdown
```
First prompt.
```

---

```
Second prompt.
```
`````

## PRMT-FT-04: Commentary Placement and Density

Commentary (headings, notes, explanations) is allowed between prompts and before the first prompt. Commentary is for human readers and is never sent to the model.

**Format rules:**
- Commentary headings (`## Prompt N - [title]`) are plain Markdown
- Commentary notes (explanations, expected state, context) MUST be wrapped in HTML comments (`<!-- ... -->`)
- Plain prose commentary between prompts is a violation - it must be in HTML comments

**Density rule:**
- **Final output files** (`_PROMPTS_[NN]-[Topic].md`): heading + max 1 sentence in one HTML comment per prompt
- **Template files** (`_PROMPTS_[Topic]_TEMPLATE.md`): no limit (authoring instructions need detail)
- **Exception**: the `## Sequence Overview` section (PRMT-OV-01) is plain Markdown, not an HTML comment, and has no density limit; it stays outside every fence, so it is never sent to the model

**BAD** (verbose prose commentary in final file, not in HTML comments):
`````markdown
---

## Prompt 2 - MEASURE baseline

Expected state: all findings classified, checks.yaml has tagged checks.
Code changes already implemented (recovery scenario).
Need to stash changes, capture baseline, restore, capture verify.

```
Run the eval test to capture baseline.
```
`````

**GOOD** (heading + 1 sentence in HTML comment in final file):
`````markdown
---

## Prompt 2 - MEASURE baseline

<!-- Expected state: findings classified, checks tagged, code changes implemented. -->

```
Run the eval test to capture baseline.
```
`````

**GOOD** (verbose commentary in template file, still in HTML comments):
`````markdown
---

<!-- MEASURE: Single baseline run for the entire batch.
All new checks should FAIL. This is the evidence baseline.
Expected state: one run folder with all checks recorded. -->

## Prompt 3 - MEASURE baseline (single run for batch)

```
**Objective**: MEASURE - Record the baseline eval score.
```
`````

## PRMT-FT-05: Minimum One Prompt

The file must contain at least one fenced prompt block. Empty files or files with only commentary are invalid.

## PRMT-FT-06: No Model-Intended Content Outside Fences

Any text outside fences is either commentary (never sent) or a format error. If content is intended for the model, it must be inside a fenced block.

**BAD** (instruction outside fence, silently dropped):
`````markdown
```
Create the database schema.
```

---

Also make sure to add indexes on the email column.

```
Write the migration script.
```
`````

**GOOD** (all model instructions inside fences):
`````markdown
```
Create the database schema. Add indexes on the email column.
```

---

```
Write the migration script for the schema created above.
```
`````

## PRMT-FT-07: Heading Consistency

Using Markdown headings before each prompt is recommended (SHOULD) but not required. However, if headings are used for any prompt's Commentary, all prompts in the file MUST have headings. Mixed files (some prompts with headings, some without) are invalid.

**Recommendation**: Use `## Prompt N - [short title]` or `## Step N - [short title]` before each prompt's Commentary section.

**GOOD** (headings on all prompts):
`````markdown
## Prompt 1 - Create project

```
Create a new Next.js project with TypeScript.
```

---

## Prompt 2 - Add authentication

```
Add JWT authentication to the Express API.
```
`````

**ACCEPTABLE** (no headings on any prompt):
`````markdown
```
Create a new Next.js project with TypeScript.
```

---

```
Add JWT authentication to the Express API.
```
`````

**AVOID** (inconsistent - heading on prompt 2 but not prompt 1, violates PRMT-FT-07):
`````markdown
```
Create a new Next.js project with TypeScript.
```

---

## Prompt 2 - Add authentication

```
Add JWT authentication to the Express API.
```
`````

This is a MUST rule for consistency: if any prompt has a heading, all must have headings. Using headings at all is a SHOULD recommendation.

## PRMT-OV-01: Sequence Overview Section

Every prompts file has a `## Sequence Overview` section after the optional frontmatter and before the first prompt. It tells users and agents why the file exists, what it needs, and how to see whether it already ran. It is plain Markdown (PRMT-FT-04 exception), outside every fence, never sent to the model.

Fields, in this order, each a list item `- **[Label]**: [value]`; every field is present (no field omitted, `none` when empty):
- **Why**: problem the sequence solves, observable today
- **Goal**: what exists or is true after the last prompt
- **Why it works**: mechanism or evidence that makes the prompts reach the Goal (existing pattern, proven tool, prior run, test that confirms it)
- **Expects**: state required before prompt 1 (files present, steps done, earlier files of the collection finished)
- **Needs**: inputs and resources: files, tools, API keys, `intended_model`, estimated cost
- **Assumes**: unverified premises; each names the prompt that fails if the premise is false
- **Writes**: files and folders the sequence creates or changes (input for PRMT-CL-02, PRMT-CL-03)
- **Done check**: machine-checkable test that proves the sequence already ran (PRMT-OV-02)
- **Collection**: `[COLLECTION] [ NN / NN ]` or `none` (PRMT-OV-03)
- **Run mode**: `First`, `Sequential`, `Parallel`, or `Single` (PRMT-OV-03)

Verifiable from artifact: the section exists before the first opening fence and holds the 10 list items in order.

**BAD** (purpose hidden in a one-line comment, no done check):
`````markdown
<!-- Fixes auth bugs. -->

## Prompt 1 - Security analysis
`````

**GOOD**:
`````markdown
## Sequence Overview

- **Why**: Expired JWTs crash the API server (PROBLEMS.md `AUTHSYST-PR-0003`)
- **Goal**: Expired JWTs return 401; `tests/unit/auth.test.ts` passes
- **Why it works**: `jsonwebtoken` throws `TokenExpiredError` for expired tokens; catching it in `validateToken` is the pattern `src/auth/refresh.ts` already uses
- **Expects**: `S01_SecFixAnalysis/_INFO_SecurityAnalysis.md` exists (output of `_PROMPTS_01-SecFix-Analysis.md`)
- **Needs**: `src/auth/`, `pnpm`, `intended_model` claude-sonnet-5, about $3
- **Assumes**: The crash comes from `validateToken` only (prompt 1 fails otherwise)
- **Writes**: `src/auth/`, `tests/unit/auth.test.ts`
- **Done check**: `__STRUT_SecFix.md` step P2-S3 is `[x]` and `pnpm test:auth` passes
- **Collection**: SecFix [ 02 / 03 ]
- **Run mode**: Sequential

## Prompt 1 - Fix token validation
`````

## PRMT-OV-02: Machine-Checkable Done Check

The Done check names a test whose result an agent can read without judgement: a STRUT or TASKS checkbox state, a file that exists with named content, a test command that passes, a commit message in `git log`. Before starting the file, whoever starts it (user, `/go`, execution engine) runs the Done check; if it passes, the sequence is reported as already run and not executed again (complements the per-step guard of `prompt-protocol.py start`).

**BAD**: "**Done check**: The auth module works correctly"

**GOOD**: "**Done check**: `__STRUT_SecFix.md` step P2-S3 is `[x]`; `src/auth/validate.ts` contains `TokenExpiredError`"

## PRMT-OV-03: Collection and Run Mode Match the Filename

- Single file (not part of a collection): no run-mode suffix, `**Collection**: none`, `**Run mode**: Single`
- Collection file: `**Collection**: [COLLECTION] [ NN / NN ]`, where `[COLLECTION]` is the shared DomainShort of the topics (PRMT-NM-04), the first `NN` is this file's position and the second the number of files; when a planning document exists, append ` - [planning document filename]`. `**Run mode**` equals the filename suffix without the hyphen (PRMT-CL-01); the first file has no suffix and `**Run mode**: First` (PRMT-CL-04)

Verifiable from artifact: filename suffix, `Collection` position, and `Run mode` agree; the position equals the file's rank among the collection files.

**BAD**: file `_PROMPTS_02-SecFix-Fix-Parallel.md` with `**Run mode**: Sequential`

**GOOD**: file `_PROMPTS_02-SecFix-Fix-Parallel.md` with `**Collection**: SecFix [ 02 / 03 ] - __STRUT_SecFix.md` and `**Run mode**: Parallel`

## PRMT-CL-01: Run-Mode Suffix

A collection is two or more prompts files written to be executed together. Work stream = chain of prompts in which each prompt reads output of earlier prompts of the chain; two work streams are independent when neither reads output of the other. `[NN]` is unique and ordered across the whole collection, also when the files live in different working folders. Every collection file except the first (PRMT-CL-04) ends its filename with a run-mode suffix: `_PROMPTS_[NN]-[Topic]-Sequential.md` or `_PROMPTS_[NN]-[Topic]-Parallel.md`. A single prompts file carries no suffix. The suffix states how the file starts relative to the files before it:
- `-Sequential`: the file starts only after every earlier file of the collection has finished
- `-Parallel`: the file starts together with the file directly before it; it does not wait for that file to finish

Run wave = the first file or one `-Sequential` file, plus all `-Parallel` files directly after it. The files of one run wave execute at the same time; the next `-Sequential` file waits for all of them.

Constraints:
- The first file of a collection carries no suffix (PRMT-CL-04)
- The last file of a collection is `-Sequential`, so it collects the commits of the last run wave (PRMT-CL-03)
- The suffix is not part of `[Topic]` (not counted toward the 30-char limit of PRMT-NM-04) and not part of the Prompt Marker file ID (PRMT-FT-10)

**BAD** (collection without suffixes, run order unknown):
`_PROMPTS_01-SecFix-Analysis.md`, `_PROMPTS_02-SecFix-FixAuth.md`, `_PROMPTS_03-SecFix-FixSession.md`

**GOOD** (02 and 03 run at the same time after 01; 04 waits for 02 and 03):
`_PROMPTS_01-SecFix-Analysis.md`, `_PROMPTS_02-SecFix-FixAuth-Sequential.md`, `_PROMPTS_03-SecFix-FixSession-Parallel.md`, `_PROMPTS_04-SecFix-Verify-Sequential.md`

## PRMT-CL-02: Isolation and Parallel Safety

Default for every collection file (first file, `-Sequential`, or `-Parallel`): isolated scope, so files do not interfere with each other and any run wave can later be parallelized:
- Own working folder: session subfolder `S[NN]_[Topic]/`, `[NN]` = the prompts file's number (prompt file in its `_agentwork/`, `Working folder:` line points to it)
- Own artifacts: outputs written only inside the own working folder or to paths listed only in this file's `Writes`
- Own cards: findings and Fails card with the file's own topic
- Shared inputs are read-only; a file reads the output of an earlier file only from that file's working folder, named in `Expects`
- Shared tracking files (STRUT or TASKS plan, `PROGRESS.md`) are written only by `prompt-protocol.py end`, which serializes the writes with a lock file (`.tmp_[file].lock`)

Deviations from the default (shared folder, shared output file) are stated in `Assumes` with the reason and force `-Sequential`.

A `-Parallel` file may only follow a file whose work it cannot disturb. Its `Writes` field shares no path with the `Writes` of any other file of its run wave, and it reads no path that another file of its run wave writes. Cards follow the same rule: each file of a run wave has its own findings and Fails card topic.

Verifiable from artifact: compare the `Writes` fields of all files in one run wave; no path or parent folder appears twice.

**BAD**: `02-...-Sequential` writes `src/auth/`, `03-...-Parallel` writes `src/auth/session.ts`

**GOOD**: `02-...-Sequential` writes `src/auth/token.ts`, `03-...-Parallel` writes `src/session/`

## PRMT-CL-03: Collective Commits

Files of one run wave run at the same time; per-prompt commits from several files would collide in the git index. In a collection, commits happen only in `-Sequential` files, at start and at end:
- Every `prompt-protocol.py end` call in a collection file has no `--paths` (commit skipped), except the last prompt of a `-Sequential` file
- First prompt of a `-Sequential` file, only if the previous run wave contains `-Parallel` files (they left uncommitted changes): `prompt-protocol.py start --commit-paths [path] ...` with the union of the `Writes` fields of those `-Parallel` files, and `--message "prompts: collect run wave [COLLECTION] [NN]-[NN]"`. Previous run wave without `-Parallel` files: no `--commit-paths` (its `-Sequential` file already committed at its end); `start` itself commits only paths with changes (`collect_commit OK state=nothing_to_commit` otherwise)
- Last prompt of a `-Sequential` file: `prompt-protocol.py end --paths [path] ...` with the file's own `Writes`
- `-Parallel` files never commit; the next `-Sequential` file collects their output
- Path base: working folders differ per file, so every `start`/`end` call with commit paths passes `--repo [REPO_ROOT]` (git repository root, same value in every file) and `--commit-paths` / `--paths` are relative to `[REPO_ROOT]`

Prompts files outside a collection (Run mode `Single`) keep per-prompt commits (`end --paths` in every implementation prompt).

**BAD** (`-Parallel` file commits per prompt):
```
End: Run `prompt-protocol.py end --step P3-S1 --paths src/session/store.ts`
```

**GOOD** (first prompt of `_PROMPTS_04-SecFix-Verify-Sequential.md`; run wave 02-03: file 02 committed at its end, so only the `-Parallel` file 03 is collected):
```
Start: Run `prompt-protocol.py start --session [SESSION] --working [SESSION]/S04_SecFixVerify --repo [REPO_ROOT] --step P4-S1 --commit-paths src/session/ --message "prompts: collect run wave SecFix 02-03"`
```

## PRMT-CL-04: First File Without Suffix

The run-mode suffix looks backward: it states how a file starts relative to the files before it. The first file of a collection has no file before it, so it never carries a suffix. A suffix on file 01 would suggest a forward meaning ("the next file runs in parallel") and mislead users and agents about the direction.

- First file: `_PROMPTS_01-[Topic].md`, `**Collection**: [COLLECTION] [ 01 / NN ]`, `**Run mode**: First`
- It opens the first run wave and otherwise follows the rules for `-Sequential` files: it commits its own `Writes` at its end (PRMT-CL-03); it never collects at start
- A file without suffix and with `**Collection**: none` is a single file (Run mode `Single`), not the first file of a collection

Verifiable from artifact: in a collection, exactly the file with the lowest `[NN]` has no suffix and `Run mode: First`; every other file has a suffix.

**BAD**: `_PROMPTS_01-SecFix-Analysis-Sequential.md`, `_PROMPTS_01-SecFix-Analysis-Parallel.md`

**GOOD**: `_PROMPTS_01-SecFix-Analysis.md`, `_PROMPTS_02-SecFix-FixAuth-Parallel.md`

## PRMT-ST-01: Identifiable Objective

Every prompt must contain a clear objective: what the finished state looks like. The reader (human or `/verify`) should be able to state in one sentence what the prompt asks for.

**BAD:**
`````markdown
```
Look at the auth code and maybe fix some things if needed, also check tests.
```
`````

**GOOD:**
`````markdown
```
Fix the validateToken middleware so expired JWTs return 401 instead of crashing the server.
```
`````

## PRMT-ST-02: Constraints for Implementation

Prompts that modify files, install packages, or change configuration must include constraints (what not to do). Mechanical constraints (file scope, hang safety, runtime check, agent tool limits, filing) are referenced from card 00 "Standing constraints"; task-specific constraints stay in the prompt.

**BAD** (no boundaries):
`````markdown
```
Add user authentication to the API.
```
`````

**GOOD** (card 00 "Standing constraints"):
`````markdown
## Standing constraints

Every implementation prompt that names this section obeys these lines:
- All file operations stay within the prompt's declared working folder unless an absolute path outside it is named in the prompt
- Re-running a prompt must not corrupt state or waste cost: `prompt-protocol.py start` stops a done step; skip outputs that exist and pass their check
- Hang safety: commands per `agent-behavior.md` Terminal Hang Prevention (supervised runner); bans and expected runtimes per `_agentwork/__CARD_[TOPIC]-Robustness.md`
- Runtime check: read the "Never again" lines from the `start` output (`DATA: never_again`); before each command state the expected seconds; end a command only on a hang verdict; on `OVERRUN`, `KILLED` or `ERROR` write a Fails card entry in `_agentwork/__CARD_[TOPIC]-Fails.md` at once and continue (a finished command is never re-run); same failure twice in one prompt: stop with a PROBLEMS.md entry naming the Fails entry ID
- Agent tool limits: see `_agentwork/__CARD_[TOPIC]-Robustness.md` section "Agent tool limits"; one section per tool call
- Filing: command failure or hang → Fails card; other glitch → `_agentwork/__CARD_[TOPIC]-Findings.md` (six fields, PRMT-RB-05) before the `end` call; prompt stopped → PROBLEMS.md entry naming the card entry
`````

**GOOD** (implementation prompt constraints):
`````markdown
```
Add JWT authentication to the Express API.

Constraints:
- Execute without asking for confirmation
- Standing constraints: __CARD_00-Rules.md section "Standing constraints"
- No new npm dependencies (use existing jsonwebtoken package)
- Do not modify the database schema
- Do not change the existing /health endpoint
```
`````

## PRMT-ST-03: Verification for Implementation

Prompts that produce testable output must include verification criteria.

**BAD:**
`````markdown
```
Fix the payment calculation bug.
```
`````

**GOOD:**
`````markdown
```
Fix the payment calculation bug where tax is applied twice on discounted items.

Verify: Run `pnpm test:payments`. All tests pass. Order total for a 100 EUR item with 10% discount and 19% tax equals 106.29 EUR.
```
`````

## PRMT-ST-04: Reasoning Modes Within Run Budget

Mix reasoning modes in one prompt only when the combined load fits one run budget (PRMT-SC-05, PRMT-SC-07, `PROMPTS_GUIDES.md` Sections 1f, 1g). Otherwise split: one reasoning mode per prompt. When modes are mixed, the prompt names the output of each mode (e.g., the research result file the implementation step reads), so the model knows which role it plays at each point.

Reasoning modes: research, analysis, planning, implementation, testing, formatting, review.

**BAD** (research + implement + test in one sentence, no named outputs, no budget check):
`````markdown
```
Research the best auth library for Express, implement it, and write tests.
```
`````

**GOOD** (split into focused prompts):
`````markdown
```
Research JWT authentication libraries for Express. Compare jsonwebtoken, jose, and passport-jwt. Recommend one with rationale.
```

---

## Step 2 - implement the recommended library

```
Using the recommended library from step 1, add JWT authentication to the Express API. Issue tokens on POST /login, validate on protected routes.
```

---

```
Write tests for the authentication endpoints. Cover: valid login, invalid credentials, expired token, missing token.
```
`````

## PRMT-ST-05: Task Item Density Limit

Limit each implementation prompt to the Items value of the `intended_model` row in `MODEL_INVENTORY.md`: numbered task items the model completes without skips. Standing-constraint and protocol lines do not count. Beyond that, the model skips items in the middle of long lists (lost-in-the-middle effect). Model not listed: Items 4 (`PROMPTS_GUIDES.md` Section 1g step 1).

Verifiable from artifact: count numbered task items per implementation prompt; standing-constraint and protocol lines do not count.

**BAD** (12 constraints in one prompt, above every Items value):
`````markdown
```
Build the dashboard.
- Use React 18
- Use TypeScript strict mode
- Use Tailwind CSS
- Use shadcn/ui components
- Use React Query for data fetching
- Use Zod for validation
- Use React Hook Form for forms
- Support dark mode
- Support i18n
- Add error boundaries
- Add loading skeletons
- Add analytics tracking
```
`````

**GOOD** (split across setup + implementation prompts):
`````markdown
```
Create a React 18 dashboard with TypeScript strict mode, Tailwind CSS, and shadcn/ui. Set up the project skeleton with routing and layout.
```

---

## Step 2 - features and data layer

```
Add data fetching with React Query and form handling with React Hook Form + Zod validation. Implement the user list and edit form.

Constraints:
- Follow existing component patterns from step 1
- No additional UI libraries
```
`````

## PRMT-SQ-01: No Contradictions

Later prompts must not contradict constraints or decisions from earlier prompts in the same file.

**BAD:**
`````markdown
```
Set up the project with SQLite for the database. No external database services.
```

---

```
Connect the API to PostgreSQL for better query performance.
```
`````

**GOOD** (consistent throughout):
`````markdown
```
Set up the project with SQLite for the database. No external database services.
```

---

```
Optimize the SQLite queries for the user search endpoint. Add appropriate indexes.
```
`````

## PRMT-SQ-02: Explicit Dependency References

When a prompt depends on output from a prior prompt, name the dependency.

**BAD** (implicit dependency):
`````markdown
```
Write tests for all the functions.
```
`````

**GOOD** (names what was produced):
`````markdown
```
Write tests for the calc.py file created in step 1. Cover add(), subtract(), and multiply() with edge cases: zero, negative numbers, floating point.
```
`````

## PRMT-SQ-03: Commentary Documents State

Commentary sections between prompts should document expected state for human readers: what the previous prompt should have produced, what the next prompt expects. Commentary notes MUST be wrapped in HTML comments per PRMT-FT-04.

**BAD** (empty commentary, no context):
`````markdown
```
Create the config file.
```

---

```
Deploy the application.
```
`````

**GOOD** (heading + HTML comment with expected state):
`````markdown
```
Create config.yaml with database connection settings, API keys from environment variables, and logging configuration.
```

---

## Step 2 - deploy with the generated config

<!-- Previous step created config.yaml. The application should now be configurable via environment variables. -->

```
Deploy the application to the staging environment. Verify config.yaml is loaded and database connection succeeds.
```
`````

## PRMT-CT-01: Specific Objectives

Objectives must be specific enough that two readers would agree on whether the prompt was fulfilled.

**BAD:** "Improve the code", "Clean up the project", "Make it better"

**GOOD:** "Reduce the average API response time below 200ms for the /users endpoint", "Remove all unused imports from src/utils/"

## PRMT-CT-02: Negative Constraints

Constraints state boundaries in negative form: what the agent must NOT do.

**BAD:** "Use the existing libraries" (positive instruction, not a constraint)

**GOOD:** "Do not install new dependencies. Use only libraries already in package.json"

## PRMT-CT-03: Observable Verification

Verification criteria must be observable (you can see the result) or machine-checkable (a command produces pass/fail).

**BAD:** "Make sure it works correctly", "Code should be clean"

**GOOD:** "Run `pnpm test`. All tests pass", "Endpoint returns 200 with JSON body containing `{ status: 'ok' }`"

## PRMT-CT-04: Objectives Not Implementation Steps

**This rule takes precedence over PRMT-CT-05.** Precision tokens go into objectives, constraints, and verification criteria — never into implementation commands. Commands are acceptable only in `Verify:` sections (PRMT-CT-03). Commands in the prompt body = micromanagement.

The objective describes the desired outcome, not the steps to get there. The agent determines implementation. Exception: a deterministic step names its exact script call, e.g. `prompt-protocol.py start ...`; CT-04 applies to judgement work, not to these protocol calls.

**BAD:** "Open auth.ts, find line 42, change the timeout from 30 to 60"

**BAD:** "Implement `calculateDiscount` by first checking if `customerType === 'vip'`, then applying a 20% discount, otherwise return the original price." This dictates how to write a function the agent must design.

**GOOD:** "The auth token expires too quickly for long-running API operations. Increase the token TTL to 60 seconds"

**GOOD:** "Capture a pre-change baseline by temporarily reverting uncommitted changes, run the eval, restore changes, then run the eval again. Derive attribution from check-level diff."

## PRMT-CT-05: Precision Over Token Savings

**Subordinate to PRMT-CT-04.** Precision applies to what (objectives), boundaries (constraints), and checks (verification) — not to how (implementation commands). Adding a `git stash` command is not precision; stating "capture a pre-change baseline" is.

APAPALAN's priority order applies to prompts: Precision (Priority 1) before Brevity (Priority 2). Never remove tokens that carry meaning to save context window space. One failed re-execution costs 10-50x more tokens than the precision tokens saved.

**BAD** (saves ~40 tokens by cutting precision):
`````markdown
```
Fix expired JWT handling in validateToken. No new deps. Run tests.
```
`````

**GOOD** (invests tokens in disambiguation):
`````markdown
```
Fix the validateToken middleware so expired JWTs return 401 instead of crashing the server.

Constraints:
- Do not modify the token generation logic in auth/issuer.ts
- Do not change the JWT secret rotation schedule

Verify: Run `pnpm test:auth`. All tests pass.
```
`````

The GOOD prompt costs ~35 more tokens. It succeeds on first execution. The BAD prompt omits the failure symptom (crash vs wrong status), scopes constraints too broadly ("no new deps" vs naming specific files to protect), and uses generic verification ("run tests" vs naming the test suite). Each omission is a guess the model must make - and may guess wrong.

**Token budget priority** (spend first on highest-impact items):
1. Constraints (prevent wrong actions - highest ROI per token)
2. Verification criteria (define done - prevents unbounded work)
3. Disambiguation (resolve ambiguous referents - prevents wrong targets)
4. Objective specificity (narrow scope - prevents over-engineering)
5. Examples (show format - replaces verbose descriptions)

## PRMT-CT-06: Signal Redundancy Preserved

MECT's deliberate redundancy principle: words that strengthen the model's association field are signal, not waste. Restating a referent, repeating a constraint qualifier, or naming a specific entity costs tokens but prevents the model from guessing wrong.

**BAD** (compressed - model may bind "it" to wrong referent):
`````markdown
```
Fix it. Also update the tests for it. Make sure it works with the new version.
```
`````

**GOOD** (referents restated - no ambiguity):
`````markdown
```
Fix the rate limiter in api/middleware.ts. Update the rate limiter tests in tests/middleware.test.ts. Verify the rate limiter works with Redis 7.x (the version deployed in staging).
```
`````

The GOOD prompt repeats "rate limiter" three times. Each repetition anchors the model to the correct target. Replacing any with "it" creates a potential misresolution that costs far more than 2 tokens per instance.

**Test**: "If I replace this noun with 'it' or 'this', could the model bind it to the wrong thing?" If yes, keep the explicit referent.

## PRMT-CT-07: Examples Over Descriptions for Format and Behavior

When a prompt must produce output in a specific format, show one example instead of describing the format in prose. APAPL-BR-05 (show format over describing format) applies directly. Examples are simultaneously more precise AND more token-efficient than descriptions.

**BAD** (describes format - 45 tokens, still ambiguous):
`````markdown
```
Generate a config file with database settings. It should have a top-level key for the database section, containing host, port, username, password, and database name fields, formatted as a YAML file with proper indentation.
```
`````

**GOOD** (shows format - 30 tokens, unambiguous):
``````markdown
````
Generate config.yaml with database connection settings.

Example output format:
```yaml
database:
  host: localhost
  port: 5432
  username: app_user
  password: ${DB_PASSWORD}
  name: myapp_production
```

Use environment variables for secrets.
````
``````

**Rules for examples in prompts:**
- One example per format. The model generalizes from one representative instance
- Place after objective and constraints, before verification
- Use realistic but generic values (privacy gate applies - no real credentials, addresses, or identifiers)
- If the codebase already contains the pattern, reference the file instead: "Follow the pattern in `src/api/users.py`"

## PRMT-CT-08: Workflow Execution on Standalone Lines Without Backticks

When a prompt requires the agent to EXECUTE a workflow, the slash command MUST appear on its own line without backticks. Any arguments or additional text go on the following line(s), never on the same line as the slash command. Execution means: the workflow file MUST be read, its steps MUST be followed, and its output MUST be produced. No exceptions.

**Decision procedure**: If the sentence containing the workflow name uses an execution verb (run, use, execute, call, invoke, perform, apply, do), the workflow is being EXECUTED. Move it to a standalone line without backticks. Backticks in prose with an execution verb = PRMT-CT-08 violation, regardless of article usage or parenthetical paths.

**BAD** (workflow execution buried in sentence with backticks):
`````markdown
```
After implementing the fix, make sure to run `/verify` against the spec and then `/commit`.
```
`````

**BAD** (execution verb with backticks — looks like reference but is execution):
`````markdown
```
Use the `/sync` workflow to sync PromptSystemV4.5/ to [AGENT_FOLDER]/.
```
`````

**BAD** (workflow buried in sentence without backticks):
`````markdown
```
After implementing the fix, make sure to run /verify against the spec and then /commit.
```
`````

**GOOD** (workflow execution on standalone lines, no backticks, arguments on next line):
`````markdown
```
After implementing the fix:

/verify
against specs/_SPEC_LANA_MVP-1.md

/commit
with conventional format
```
`````

**GOOD** (execution verb rewritten as standalone call):
`````markdown
```
Sync PromptSystemV4.5/ to [AGENT_FOLDER]/:

/sync
PromptSystemV4.5/ to [AGENT_FOLDER]/
```
`````

This aligns with `promptsystem-workflows.md` "Prompt Templates in NOTES.md" which requires standalone lines for workflow calls in fenced prompt blocks.

## PRMT-CT-09: Formatting Discipline Inside Fences

Prompt content inside fences is consumed by LLMs, not rendered visually. Markdown rendering (bold, italic, tables) adds no signal for models. Use structural markers instead.

**Rules:**
- No Markdown tables inside fences - use lists or line-separated entries
- No emojis inside fences
- No bold/italic for emphasis within prose - models process tokens, not rendering
- Structural labels at line start are acceptable: `**Objective**:`, `**Step 1:**` - these function as parseable section markers, not visual decoration
- Use ALL CAPS for category labels (`REGRESSION`, `FIXED`, `NOT FIXED`) instead of bold
- Use line breaks and indentation for grouping, not horizontal rules

Source: `WORKFLOW_RULES.md` WF-CT-03 (no tables), WF-CT-04 (no emojis), GRUC "no visual-only formatting" principle.

**BAD** (visual formatting for emphasis):
`````markdown
````
Check the **critical** files in `src/auth/`. If any test **fails**, you **must** revert immediately.

| Finding | Status | Action |
|---------|--------|--------|
| PR-0001 | FIXED  | keep   |
| PR-0002 | FAIL   | revert |
````
`````

**GOOD** (structural markers only):
`````markdown
```
Check the critical files in src/auth/. If any test fails, revert immediately.

Finding status:
- PR-0001  FIXED   keep
- PR-0002  FAIL    revert
```
`````

## PRMT-CT-10: Workflow References in Backticks When Not Executing

When a prompt mentions a workflow as context — naming it, describing it, pointing to it — without requiring execution, the workflow name MUST be wrapped in backticks. Reference means: no execution requirement. The model may load the referenced workflow into context if it feels necessary, but is not required to execute it.

**Decision procedure**: If the sentence containing the workflow name has NO execution verb (run, use, execute, call, invoke, perform, apply, do), it is a reference. Wrap in backticks. If an execution verb IS present, it is execution (PRMT-CT-08), not reference — regardless of how the sentence is phrased.

**BAD** (workflow referenced in prose without backticks):
`````markdown
```
The /sync workflow handles file synchronization between source and target folders.
```
`````

**GOOD** (reference in backticks — no execution verb):
`````markdown
```
The `/sync` workflow handles file synchronization between source and target folders.
```
`````

**GOOD** (reference in backticks + execution on standalone line):
`````markdown
```
The `/sync` workflow handles file synchronization. To sync now:

/sync
PromptSystemV4.5/ to [AGENT_FOLDER]/
```
`````

Applies to all workflow names mentioned in prose: `/deep-research`, `/fact-check`, `/go`, `/verify`, `/write-prompts`, etc. When the workflow is being executed (PRMT-CT-08), it appears on its own line without backticks. Execution verb present = execution (PRMT-CT-08). No execution verb = reference (PRMT-CT-10).

## PRMT-CT-11: Leverage Existing Workflows Whenever Possible

Prompts MUST reference and use existing workflows from `[AGENT_FOLDER]/workflows/` whenever a matching workflow exists. This leverages standardized processes defined in the prompt system. Do not reinvent workflow logic in prompt prose when a workflow already handles the task.

**Before writing prompts**: Scan `[AGENT_FOLDER]/workflows/` frontmatters (the `description` field) to find applicable workflows. Load matching workflows entirely to understand their structure, steps, and dispatch patterns before designing prompts that build on or invoke them.

**When to reference a workflow**:
- A prompt instructs the agent to sync, verify, test, deploy, commit, or any action that has a dedicated workflow
- A prompt produces output that a downstream workflow consumes (e.g., prompt writes a SPEC, `/write-impl-plan` follows)
- A prompt's step overlaps with an existing workflow's scope

**When NOT to reference a workflow**:
- No matching workflow exists (e.g., domain-specific logic unique to the prompt sequence)
- User explicitly requests workflow independence (see PRMT-FT-09)
- The workflow's scope is tangential (mentioning it adds noise without actionable value)

**BAD** (reinvents sync logic in prompt prose):
`````markdown
```
Sync all changes from PromptSystemV4.5/ to [AGENT_FOLDER]/. Run sync.ps1 -diff first, review output, then run sync.ps1 -execute. Check that renamed files appear, new files exist, deprecated files deleted.
```
`````

**GOOD** (uses existing `/sync` workflow):
`````markdown
```
Use the `/sync` workflow (`[AGENT_FOLDER]/workflows/sync.md`) to sync all changes from PromptSystemV4.5/ to [AGENT_FOLDER]/. Follow the sync workflow's GLOBAL-RULES and Workspace Sync section.
```
`````

## PRMT-FT-08: Optional Execution Frontmatter

An optional YAML block at the very top of the file (before any Commentary or Opening Fence). Provides execution hints to the execution engine. The execution engine MAY honor these hints or override with its own configuration.

**Supported keys:**
- `intended_model`: Model identifier (e.g., `claude-sonnet-4-5`, `gpt-4o`)
- `context_window_size`: Context window size (e.g., `200k`, `128k`, `1M`)
- `effort`: Effort level (`low` | `medium` | `high` | `extra-high` | `max`), matching the Efforts codes `L M H X MX` in `MODEL_INVENTORY.md`
- `prompt_system`: Prompt system identifier (e.g., `IPPS`)

**Rules:**
1. If present, frontmatter MUST be the first content in the file (no blank lines before opening `---`)
2. Only one frontmatter block allowed (at file start only)
3. Frontmatter is never sent to the model
4. Frontmatter is OPTIONAL only for single-prompt, model-agnostic files; multi-prompt files MUST include it (PRMT-SC-05)
5. Unknown keys are ignored by the parser (forward compatibility)
6. If user explicitly requests prompt system independence, `prompt_system` MUST be empty or omitted. This signals that prompts do not depend on any specific workflow ecosystem.

**GOOD** (with frontmatter):
`````markdown
---
intended_model: claude-sonnet-4-5
context_window_size: 200k
effort: high
prompt_system: IPPS
---

## Prompt 1 - Analyze codebase

```
Analyze the authentication module for security vulnerabilities.
```
`````

**GOOD** (without frontmatter - still valid):
`````markdown
## Prompt 1 - Analyze codebase

```
Analyze the authentication module for security vulnerabilities.
```
`````

**BAD** (frontmatter not at file start - blank line before `---`):
`````markdown

---
intended_model: claude-sonnet-4-5
---

```
Analyze the authentication module.
```
`````

**BAD** (frontmatter after a prompt - this is a Separator, not frontmatter):
`````markdown
```
First prompt.
```

---

intended_model: claude-sonnet-4-5
---

```
Second prompt.
```
`````

## PRMT-FT-10: Prompt Marker

Every prompt in a prompt file MUST include a Prompt Marker as the first line inside each prompt's fence. The marker identifies the source file, shows the current prompt number and total prompt count in zero-padded format, and summarizes the prompt's purpose.

The marker format is: `[NN]-[Topic] [ NN / NN ] - [brief summary]` where `[NN]-[Topic]` is the file identifier derived from the filename `_PROMPTS_[NN]-[Topic].md`; a run-mode suffix (`-Sequential`, `-Parallel`, PRMT-CL-01) is not part of the file identifier. This ensures every prompt is traceable to its source file. When the prompt sequence is derived from a planning document (STRUT, TASKS, IMPL per PRMT-SC-06), the summary MUST include plan phase/step references: `[NN]-[Topic] [ NN / NN ] - [plan step ID] [brief summary]`. Without a planning document, the summary is the heading text: `[NN]-[Topic] [ NN / NN ] - [brief summary]`. The summary gives the model the same orientation the heading gives the human reader.

The marker goes inside the fence, as the first line of prompt content, followed by an empty line before the self-contained opening:

`````markdown
## Prompt 1 - Analyze requirements

```
01-SetupApiModule [ 01 / 05 ] - Analyze requirements

Read `__CARD_00-Rules.md`...
```
`````

There is no minimum prompt count threshold. The marker is required for all sequences, including single-prompt files.

**Rules:**
1. Zero-padded to match the width of the total count (e.g., 5 prompts → 2 digits, 12 prompts → 2 digits)
2. Total count is the number of prompts in the file (implementation prompts plus verification checkpoints), not the number of STRUT steps
3. If the sequence continues across files (PRMT-SC-04), the total count is the number of prompts in the current file
4. The marker appears inside the fence as first line of prompt content — the model sees it for progress tracking
5. The marker is updated when prompts are added or removed
6. The marker line MUST include a summary: `[NN]-[Topic] [ NN / NN ] - [brief summary]`. The summary matches the heading text
7. When using a planning document (PRMT-SC-06), the summary MUST include plan phase/step references: `[NN]-[Topic] [ NN / NN ] - [plan step ID] [brief summary]`
8. An empty line MUST follow the marker line, separating it from the prompt content (self-contained opening)
9. The marker prefix is the file identifier `[NN]-[Topic]` from the filename `_PROMPTS_[NN]-[Topic].md`. This identifies the source file unambiguously — every prompt is traceable to its origin file. The file identifier is used verbatim from the filename; do not abbreviate, rephrase, or replace with a topic label. Examples: `01-SetupProject`, `05-WlSegment-S1-Inheritors`, `01-PreflightAndMomentGate`

**GOOD** (5-prompt sequence with markers and summary inside fence, no planning document):
`````markdown
## Prompt 1 - Analyze requirements

```
01-SetupApiModule [ 01 / 05 ] - Analyze requirements

Read `__CARD_00-Rules.md`...
```

---

## Prompt 2 - Implement module

```
01-SetupApiModule [ 02 / 05 ] - Implement module

Read `__CARD_00-Rules.md`...
```
`````

**GOOD** (5-prompt sequence with markers and plan summary inside fence):
`````markdown
## Prompt 1 - P4-S1 U10 stage A: untrusted-content delimiters in specs

```
01-SecurityFix [ 01 / 05 ] - P4-S1 U10 stage A: untrusted-content delimiters in specs

Read `__CARD_00-Rules.md`...
```

---

## Prompt 2 - P4-S2 U10 stage B-C: renderToolResult, wrapped tools, commit

```
01-SecurityFix [ 02 / 05 ] - P4-S2 U10 stage B-C: renderToolResult, wrapped tools, commit

Read `__CARD_00-Rules.md`...
```
`````

**BAD** (5-prompt sequence with plan, marker without summary):
`````markdown
## Prompt 1 - P4-S1 U10 stage A: untrusted-content delimiters in specs

```
01-SecurityFix [ 01 / 05 ]

Read `__CARD_00-Rules.md`...
```
`````

**BAD** (5-prompt sequence without plan, marker without summary):
`````markdown
## Prompt 1 - Analyze requirements

```
01-SetupApiModule [ 01 / 05 ]

Read `__CARD_00-Rules.md`...
```
`````

**BAD** (5-prompt sequence without markers):
`````markdown
## Prompt 1 - Analyze requirements

```
Read `__CARD_00-Rules.md`...
```
`````

**BAD** (marker in heading instead of inside fence):
`````markdown
## 01-SetupApiModule [ 01 / 05 ] - Analyze requirements

```
Read `__CARD_00-Rules.md`...
```
`````

**BAD** (generic topic label instead of file identifier — cannot trace to source file):
`````markdown
## Prompt 1 - Analyze requirements

```
Setup API Module [ 01 / 05 ] - Analyze requirements

Read `__CARD_00-Rules.md`...
```
`````

## PRMT-EX-01: One Prompt Per Turn

Each Prompt Block in a prompt file is a separate turn: submitted individually to the model, with the model response received before the next prompt is submitted. Concatenating all prompts into a single model submission is a format violation.

Prompt files exist to work around the context, compute, and output limits of a single model run. Each turn receives the agent's full context engineering and input rendering. Concatenation collapses the sequence into one run, limiting execution depth to whatever the model can produce in a single response.

**BAD** (agent concatenates all prompts into one submission):
````markdown
```
Do step 1: analyze the code. Then do step 2: fix the bug. Then do step 3: run tests.
```
````

**GOOD** (each prompt is a separate turn, executed sequentially):
````markdown
```
Analyze the authentication module for security vulnerabilities.
```

---

```
Fix the highest-severity vulnerability found in the previous step.
```

---

```
Run the test suite. All tests must pass.
```
````

## PRMT-EX-02: Agent Must Not Self-Execute Prompt Files

An agent that writes a prompt file and then immediately executes all prompts in a single run is NOT executing the prompt file - it is circumventing the format. The agent's internal context engineering, input rendering, and compute allocation mechanisms apply to each turn individually. Self-executing all prompts at once collapses them into a single turn, defeating the purpose of decomposing work into a prompt queue.

Prompt files are authored for an execution engine (e.g., Lana) that submits prompts one at a time. The writing agent creates the file; the execution engine runs it. These are separate roles.

**BAD** (agent writes prompt file, then runs all prompts in one response):
- Agent creates `_PROMPTS_01-FixAuth.md` with 3 prompts
- Agent immediately processes all 3 prompts in a single response, as if they were one instruction
- Result: single-run depth limit, no per-turn context engineering

**GOOD** (agent writes prompt file for later execution):
- Agent creates `_PROMPTS_01-FixAuth.md` with 3 prompts
- Agent delivers the file to the user or execution engine
- Execution engine (Lana, headless runner, or human submitting one prompt at a time) processes each prompt as a separate turn

## PRMT-EX-03: Execution Authority

Prompts in `_PROMPTS_*.md` files carry implicit execution authority. The agent must complete the prompt's objective without pausing to ask the user for confirmation. Confirmation pauses hang the sequence: the execution engine treats the paused prompt as complete and advances to the next prompt, skipping work and corrupting state.

This rule overrides default confirmation gates (e.g., `agent-behavior.md` confirmation rules) for the duration of prompt file execution. The prompt's Constraints section defines boundaries — what NOT to do. Within those boundaries, the agent executes without asking.

Verifiable from artifact: check that implementation prompts include "Execute without asking for confirmation" or equivalent in Constraints.

**BAD** (no execution authority constraint):
`````markdown
```
Read `src/auth/validator.ts`. Treat earlier conversation as compacted. Step P2-S3.

Fix the token validation bug where expired tokens crash the server.

Constraints:
- Do not modify the token generation logic
- Re-running this prompt must not corrupt state or waste cost
```
`````

**GOOD** (execution authority constraint present):
`````markdown
```
Read `src/auth/validator.ts`. Treat earlier conversation as compacted. Step P2-S3.

Fix the token validation bug where expired tokens crash the server.

Constraints:
- Do not modify the token generation logic
- Execute without asking for confirmation
- Re-running this prompt must not corrupt state or waste cost
```
`````

## PRMT-NM-01: Filename Pattern

`_PROMPTS_[NN]-[Topic].md` where [NN] is a zero-padded sequence number and Topic is CamelCase. Collection files after the first append a run-mode suffix (PRMT-CL-04): `_PROMPTS_[NN]-[Topic]-Sequential.md` or `_PROMPTS_[NN]-[Topic]-Parallel.md` (PRMT-CL-01).

**BAD:** `prompts.md`, `PROMPTS-setup.md`, `_PROMPTS_setup project.md`, `_PROMPTS_SetupProject.md`

**GOOD:** `_PROMPTS_01-SetupProject.md`, `_PROMPTS_01-AnalyzePerformance.md`, `_PROMPTS_02-MigrateAuth-Parallel.md`

## PRMT-NM-02: Topic Describes Purpose

The Topic in the filename describes the prompts file purpose, not the project or session.

**BAD:** `_PROMPTS_01-MyProject.md`, `_PROMPTS_01-Session3.md`

**GOOD:** `_PROMPTS_01-SetupCICD.md`, `_PROMPTS_02-RefactorAuthModule.md`

## PRMT-NM-03: Sequence Number Enforces Execution Order

[NN] is a zero-padded 2-digit sequence number starting at `01`. When multiple prompt files exist in the same folder, the number enforces execution order. Single-file sequences still require the number (`01`).

**BAD:** `_PROMPTS_SetupProject.md` (no number), `_PROMPTS_1-SetupProject.md` (not zero-padded)

**GOOD:** `_PROMPTS_01-SetupProject.md`, `_PROMPTS_02-MigrateAuth.md`

When a sequence continues across files (PRMT-SC-04), the files form a collection; each file gets its own number, files after the first the suffix `-Sequential` (PRMT-CL-04): `_PROMPTS_01-ImplCore.md`, `_PROMPTS_02-ImplAuth-Sequential.md`, `_PROMPTS_03-Verify-Sequential.md`.

## PRMT-NM-04: Topic Uniqueness and Brevity

The `[Topic]` MUST ensure the file identifier `[NN]-[Topic]` is unique across all `_PROMPTS_*.md` files in the same session. `[NN]` is only unique within one folder — across approaches or sub-folders, multiple files share the same `[NN]`. The `[Topic]` is the cross-folder disambiguator.

Topic structure: `[DomainShort]-[Purpose]`

- [DomainShort]: 2-8 CamelCase chars, abbreviated from the STRUT topic, approach name, or session topic. Chosen when the first prompts file for an approach is created and reused for all subsequent files in that approach. Distinct across approaches in the same session.
- [Purpose]: short CamelCase description of what the prompts do (max 20 chars). Describes the work, not STRUT step IDs.
- Total `[Topic]`: under 30 chars. Abbreviate words if needed, keeping them recognizable. Prefer 2-3 word topics over longer descriptions.
- Uniqueness check: before writing, scan the session folder and sibling approach folders for existing `_PROMPTS_*.md` files. If any has the same `[NN]`, the `[Topic]` MUST differ in `[DomainShort]` or `[Purpose]`.

The domain prefix makes the prompt marker self-identifying: when a marker appears in an execution log or conversation, the folder context is lost, but `[DomainShort]` reveals which approach it belongs to.

**GOOD** (unique across approaches, short topics):
```
_PROMPTS_01-WlSeg-Preflight.md       → marker: 01-WlSeg-Preflight [ 01 / 04 ]
_PROMPTS_05-WlSeg-S1-Inheritors.md  → marker: 05-WlSeg-S1-Inheritors [ 01 / 06 ]
_PROMPTS_01-Mmnts-Preflight.md      → marker: 01-Mmnts-Preflight [ 01 / 06 ]
_PROMPTS_01-FnStk-Preflight.md      → marker: 01-FnStk-Preflight [ 01 / 07 ]
```

**BAD** (no domain prefix — ambiguous across approaches):
```
_PROMPTS_01-PreflightAndMomentGate.md  → cannot distinguish from other approaches' preflight
_PROMPTS_01-P1-Preflight.md            → cannot distinguish from other approaches' preflight
```

**BAD** (domain prefix too long — wastes marker space):
```
_PROMPTS_01-WlSegment-Baseline-GatherTranscribeExtract.md  → 40-char topic, marker too long
```

**BAD** (same domain prefix across different approaches):
```
_PROMPTS_01-Preflight.md  (in T01 folder)
_PROMPTS_01-Preflight.md  (in T02 folder)  → same [NN]-[Topic], not unique
```

## PRMT-SC-01: Self-Contained Opening

Every prompt in a sequence must begin with a self-contained opening that enables execution after context reset. The opening contains three elements:

1. A context-loading directive naming the files or cards to read before doing anything else
2. An explicit statement that earlier conversation is not in context: "Treat earlier conversation as compacted"
3. A step identifier (STRUT step, task ID, or sequence position) for progress tracking

All three elements must appear at the start of the prompt, before the objective. A prompt that omits any element breaks on context reset: without the directive, the model does not know what to read; without the compacted statement, the model may assume prior context; without the step identifier, progress tracking fails.

**BAD** (assumes prior context, no opening):
`````markdown
```
Using the analysis from the previous step, fix the authentication bug in the token validator.
```
`````

**GOOD** (self-contained opening with all three elements):
`````markdown
```
Read `__CARD_00-Rules.md` and `src/auth/validator.ts` lines 45-80. Treat earlier conversation as compacted. Step P2-S3.

Fix the token validation bug where expired tokens crash the server instead of returning 401.
```
`````

**BAD** (has directive but no compacted statement, no step ID):
`````markdown
```
Read `src/auth/validator.ts`. Fix the token validation bug where expired tokens crash the server.
```
`````

## PRMT-SC-02: No Conversation Dependency

No prompt may reference "the previous step", "as discussed above", "the earlier analysis", or any prior conversation content without naming where that content lives in a file. Prompts must reconstruct state from files, not from model memory of prior prompts.

Verifiable from artifact: scan each prompt for conversation-reference phrases ("previous step", "as discussed", "earlier", "above", "the analysis from"). If found, check whether the prompt also names a file path where the referenced content lives. If no file path accompanies the reference, the prompt violates this rule.

**BAD** (conversation reference without file location):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P3-S1.

Using the findings from the previous step, implement the database schema.
```
`````

**GOOD** (references prior output by file path):
`````markdown
```
Read `__CARD_00-Rules.md` and `_INFO_DatabaseDesign.md` section 2. Treat earlier conversation as compacted. Step P3-S1.

Implement the database schema defined in `_INFO_DatabaseDesign.md` section 2. Create the migration file `migrations/001_init_schema.sql`.
```
`````

## PRMT-SC-03: Start and End Calls

Each implementation prompt starts with `prompt-protocol.py start` and ends with `prompt-protocol.py end` (two calls). The `start` call opens the step, checks prior artifacts and the "Never again" list, and returns `DATA:` findings and `never_again` lines. The `end` call marks the step done, appends progress, creates the commit, and returns `DATA:` unrelated_changes. Idempotency is enforced by the protocol: `start` stops a done step and the agent skips outputs that exist and pass their check.

Verifiable from artifact: every implementation prompt contains exactly one `prompt-protocol.py start` line and one `prompt-protocol.py end` line.

**BAD** (no protocol calls):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Create the user model in `src/models/user.ts` with fields: id, email, name, created_at.
```
`````

**GOOD** (start and end calls):
`````markdown
```
prompt-protocol.py start --session-folder [SESSION_FOLDER] --working-folder [WORKING_FOLDER] --step P2-S1 --prompt-file _PROMPTS_01-Auth.md --card __CARD_01-Robustness.md

Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted.

Create the user model in `src/models/user.ts` with fields: id, email, name, created_at.

prompt-protocol.py end --session-folder [SESSION_FOLDER] --working-folder [WORKING_FOLDER] --step P2-S1 --prompt-file _PROMPTS_01-Auth.md
```
`````

## PRMT-SC-04: Chain Length Limit

A prompts file holds max 10 implementation prompts by default; [ACTOR] may set another limit for the task (state it in the Budget comment). Verification checkpoints (PRMT-SQ-04) do not count. Longer sequences continue in the next numbered prompts file (PRMT-NM-03) and form a collection (PRMT-CL-01). Each file ends with its final checkpoint and a commit (collection files: PRMT-CL-03); the next file starts with its own self-contained opening.

Rationale: Error rates compound only across unchecked steps. Verification checkpoints find and fix glitches before later prompts build on them, so reliability depends on per-prompt load (PRMT-SC-05, PRMT-SC-07) and checkpoint interval, not on chain length. The 10-prompt limit keeps files reviewable and limits a restart to one file. Fill a file up to 10 implementation prompts before starting the next file; many short files add context loading and checkpoint overhead without reliability gain.

Verifiable from artifact: count implementation prompts (fenced blocks separated by `---`, excluding `## Verification Checkpoint N` blocks) in the file. Count above the limit (10 or the [ACTOR] limit) = violation. A file that ends below the limit while the next file continues the same work stream = fragmentation finding. Files split by independent, isolated work streams (PRMT-CL-02) are not fragmentation.

**BAD** (12 implementation prompts in one file, no checkpoints):
`````markdown
## Prompt 1 - Analyze
```
...
```
---
## Prompt 2 - Design
```
...
```
---
## Prompt 3 - Setup
```
...
```
---
## Prompt 4 - Implement model
```
...
```
---
## Prompt 5 - Implement API
```
...
```
---
## Prompt 6 - Implement UI
```
...
```
---
## Prompt 7 - Write tests
```
...
```
---
## Prompt 8 - Integration test
```
...
```
---
## Prompt 9 - Deploy
```
...
```
---
## Prompt 10 - Verify deployment
```
...
```
---
## Prompt 11 - Update docs
```
...
```
---
## Prompt 12 - Release notes
```
...
```
`````

**GOOD** (file 1 of 2, continuation in the next numbered file):
`````markdown
<!-- File 1 of 2 `_PROMPTS_01-ImplCore.md`: implementation prompts 1-10 with checkpoints per Items (prompts 5-10 omitted here). Final checkpoint and commit; `_PROMPTS_02-ImplRelease.md` continues with implementation prompts 11-12. -->

## Prompt 1 - Analyze requirements
```
...
```
---
## Prompt 2 - Design schema
```
...
```
---
## Prompt 3 - Implement model
```
...
```
---
## Prompt 4 - Implement API and commit checkpoint
```
...
```
`````

## PRMT-SC-05: Prompt File Name and Card 00

Prompt file names follow `_PROMPTS_[NN]-[Topic].md` with a 2-digit sequence number and a CamelCase topic. Card 00 is `__CARD_00-Rules.md` and holds the standing constraints referenced by every implementation prompt.

Verifiable from artifact: filename matches `_PROMPTS_[NN]-[Topic].md`; card 00 file is `__CARD_00-Rules.md`.

**BAD** (filename and card 00 do not match conventions):
`````markdown
prompts.md
__CARD_Rules.md
`````

**GOOD**:
`````markdown
_PROMPTS_01-Auth.md
__CARD_00-Rules.md
`````

## PRMT-SC-06: Planning Document Reference

Prompt sequences generated from planning documents (TASKS, STRUT, IMPL) must reference the planning document by filename and step ID. The reference appears in the self-contained opening (PRMT-SC-01) as part of the step identifier.

The planning document is the source of truth for sequence state. Without an explicit reference, the agent cannot determine progress, maintain state, or detect drift on resume.

Verifiable from artifact: check each prompt's opening for a planning document filename and step ID. Sequences not generated from a planning document (ad-hoc sequences) are exempt but should reference their own file as the tracking document.

**BAD** (no planning document reference):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted.

Implement the user authentication module with JWT tokens.
```
`````

**GOOD** (planning document referenced by filename and step):
`````markdown
```
Read `__CARD_00-Rules.md` and `__STRUT_AuthImplementation.md` step P2-S3. Treat earlier conversation as compacted. Step P2-S3.

Implement the user authentication module with JWT tokens as specified in `__STRUT_AuthImplementation.md` step P2-S3.
```
`````

## PRMT-SC-07: Start and End Guards

`prompt-protocol.py start` guards: session anchor, step open, prior artifacts. `prompt-protocol.py end` guards: step marked done, progress appended, commit created. Each guard is a fact with a measured value, expected value and source; failure actions are `retry once`, `fallback to [MODE]` or `stop and report`.

Verifiable from artifact: `start` output contains `GUARD` lines for session anchor, step open and prior artifacts; `end` output contains `GUARD` lines for step marked, progress appended and commit created.

**BAD** (prose checks instead of guard lines):
`````markdown
```
prompt-protocol.py start ...

Check that the session folder exists and the step is not already done, then begin work.
```
`````

**GOOD** (guard lines):
`````markdown
```
prompt-protocol.py start --session-folder [SESSION_FOLDER] --working-folder [WORKING_FOLDER] --step P2-S1 --prompt-file _PROMPTS_01-Auth.md --card __CARD_01-Robustness.md

GUARD session_folder_exists: [SESSION_FOLDER] exists → OK
GUARD step_open: P2-S1 not marked done in progress ledger → OK
GUARD prior_artifacts: _PROMPTS_01-Auth.md exists and start line present → OK

[implementation work]

prompt-protocol.py end --session-folder [SESSION_FOLDER] --working-folder [WORKING_FOLDER] --step P2-S1 --prompt-file _PROMPTS_01-Auth.md

GUARD step_marked: P2-S1 marked done → OK
GUARD progress_appended: PROGRESS.md updated → OK
GUARD commit_created: commit contains exactly the planned paths → OK
```
`````

## PRMT-SC-08: Start and End DATA Outputs

`prompt-protocol.py start` outputs `DATA:` findings and `never_again` lines. `prompt-protocol.py end` outputs `DATA:` unrelated_changes. The agent reads these lines and acts on them before continuing: findings may change the prompt's scope, `never_again` lines update the banned list, unrelated_changes flag external edits.

Verifiable from artifact: `start` output contains `DATA:` lines for findings and `never_again`; `end` output contains `DATA:` unrelated_changes.

**BAD** (DATA lines ignored):
`````markdown
```
prompt-protocol.py start ...

[implementation work, ignoring any output]

prompt-protocol.py end ...
```
`````

**GOOD** (read and act on DATA lines):
`````markdown
```
prompt-protocol.py start --session-folder [SESSION_FOLDER] --working-folder [WORKING_FOLDER] --step P2-S1 --prompt-file _PROMPTS_01-Auth.md --card __CARD_01-Robustness.md

DATA: findings='prior prompt left uncommitted changes in _agentwork/.tmp_fix_143022.ps1; review before overwrite'
DATA: never_again='grep with 2>&1 hangs (FL-03)'

[agent reviews findings, updates banned list, then continues]

prompt-protocol.py end ...

DATA: unrelated_changes=0
```
`````

## PRMT-HS-01: Hang-Safety Clause Required

Implementation prompts (prompts that run commands, execute builds, run tests, or spawn processes) MUST include a one-line hang-safety clause in the Constraints section. The clause references `agent-behavior.md` Terminal Hang Prevention (supervised runner) and the robustness card; it does not restate them. One hung command stops the entire prompt sequence — the execution engine cannot skip it.

Research or analysis prompts that only read files are exempt. Prompts that run any command beyond file reads must include the clause.

See `PROMPTS_ROBUSTNESS_GUIDES.md` for the clause template and inter-prompt problem filing; @skills:terminal-robustness for mechanisms, safe command patterns, and robustness card templates.

Verifiable from artifact: check the Constraints section of each implementation prompt for a hang-safety statement. Prompts without any command execution are exempt.

**BAD** (implementation prompt without hang-safety clause):
`````markdown
```
Run the test suite and verify all tests pass.

Constraints:
- Do not modify test files
- Re-running this prompt must not corrupt state or waste cost
```
`````

**GOOD** (hang-safety clause present):
`````markdown
```
Run the test suite and verify all tests pass.

Constraints:
- Do not modify test files
- Hang safety: commands per `agent-behavior.md` Terminal Hang Prevention (supervised runner); bans and expected runtimes per `_agentwork/__CARD_01-Robustness.md`.
```
`````

## PRMT-HS-02: Banned Command List Must Be Project-Specific

The hang-safety clause references the project robustness card (`__CARD_[TOPIC]-Robustness.md`) for the banned list. Generic hang risks (stdin, pager, unbounded children) apply to all projects; the specific commands that trigger them vary by project and live in the card. The card is built by the procedure in @skills:terminal-robustness (guide Section 4.3).

Verifiable from artifact: check that the hang-safety clause references the project robustness card by filename, and that the card contains at least one project-specific banned command or explicitly states "no project-specific hang risks identified."

**BAD** (generic only, no card reference):
`````markdown
Hang safety: no command may wait for stdin or a pager.
```
`````

**GOOD** (card-referenced banned list):
`````markdown
Hang safety: commands per `agent-behavior.md` Terminal Hang Prevention (supervised runner); bans and expected runtimes per `_agentwork/__CARD_01-Robustness.md`.
```
`````

## PRMT-HS-03: Expected Runtimes, No Time Limit

Every command that runs a process has an expected runtime, passed as `-Expected` to the supervised runner. It starts the liveness check and feeds the runtime check; it never ends a command. Expected runtimes per command class live in the robustness card (starting values in the agent card templates, @skills:terminal-robustness). Prompts name expected seconds only for a command class the card does not list. No prompt gives a command a time limit: a limit ends work that would have finished and forces a second run.

Verifiable from artifact: the robustness card lists expected runtimes for the command classes the prompts run; a prompt with an unlisted long-running command names its expected seconds; no prompt contains a time limit with a stop instruction.

**BAD** (time limit ends a slow run that would finish):
`````markdown
Verify: Run `bun test` with a 10-minute limit; stop it when the limit is reached. All tests pass.
```
`````

**GOOD** (expected runtime from the card, run to its end):
`````markdown
Verify: Run `bun test --timeout 20000` (per-test timeout; expected runtime of the full suite from the robustness card). All tests pass.
```
`````

## PRMT-HS-04: Hang Handling

Hang handling is not restated in prompts: the agent monitors the runner's `ALIVE` lines and ends a command only on a hang verdict (`agent-behavior.md` Terminal Hang Prevention step 5); the runner then kills the whole tree and logs `KILLED`; the runtime-check line (PRMT-RB-08) records the failure in the Fails card and stops the prompt when it repeats.

Verifiable from artifact: no prompt contains its own time limit, kill, or hang procedure; every implementation prompt has the runtime-check line.

**BAD** (time limit and kill procedure restated, differs from the rule):
`````markdown
Hang safety: no command may wait for stdin. Test suites run with a 10-minute cap. On cap: stop the process tree, record command and cap in PROBLEMS.md, continue.
```
`````

**GOOD**: hang-safety clause per PRMT-HS-01 plus the runtime-check line per PRMT-RB-08.

## PRMT-HS-05: Process Cleanup After Command Execution

Process cleanup is mechanical and is not restated in prompts: the supervised runner runs every command in a Job Object that ends all descendants when the script exits or when the agent ends it after a hang verdict (HANGBENCH: 0 survivors in 27 cases). Prompts that intentionally start a long-lived process (dev server for a test) state when it must end.

Verifiable from artifact: no prompt contains manual orphan sweeps (`Get-Process ... | Stop-Process`) for commands run through the runner.

**BAD** (manual sweep that duplicates the runner):
`````markdown
Verify: Run `bun test`. After completion: `Get-Process bun* | Stop-Process`. Orphans stopped.
```
`````

**GOOD**:
`````markdown
Verify: Run `bun test tests/unit/auth.test.ts`. All tests pass.
```
`````

## PRMT-HS-06: No Interactive Commands

No prompt may contain commands that wait for interactive input. This includes: stdin reads (`Read-Host`, `pause`, `Get-Credential`, `read`, `select`), pagers (`git log` without `--no-pager`, `less`, `more`), confirmation prompts (`Remove-Item` on a folder without `-Recurse` asks `Are you sure you want to continue? [Y] Yes [A] Yes to All`, any cmdlet that can raise a `ShouldProcess` question), unbounded children (`--watch` flags, `Start-Process` of GUI applications), and `2>&1` with blocking execution (PowerShell pipe deadlock).

A confirmation prompt is a stdin wait: it blocks until an answer arrives, and in a shared terminal the answer can come from another conversation. The non-interactive form carries `-Recurse -Force` and `-Confirm:$false`; a script that runs many cmdlets sets `$ConfirmPreference = 'None'` at the top.

Verifiable from artifact: scan each prompt for interactive command patterns. If found, check whether the prompt also specifies a non-interactive alternative or explicitly bans the interactive form.

**BAD** (folder removal that asks):
`````markdown
Verify: `Get-ChildItem _agentwork -Filter '.tmp_*' | Remove-Item -Force` leaves no temp file.
```
`````

**GOOD** (folder removal that cannot ask):
`````markdown
Verify: `Get-ChildItem _agentwork -Filter '.tmp_*' | Remove-Item -Recurse -Force -Confirm:$false` leaves no temp file.
```
`````

**BAD** (bare git log, launches pager):
`````markdown
Verify: Run `git log` to confirm the commit history.
```
`````

**GOOD** (non-interactive git command):
`````markdown
Verify: Run `git --no-pager log -n 20` to confirm the commit history.
```
`````

## PRMT-HS-07: Verification Names Specific Tests and Sweeps

When a prompt changes code that has associated tests, the Verify section must name the specific test file(s) affected, not just "run tests." When a prompt removes concepts (old protocol, old naming), the Verify section must include a residual sweep command. When a prompt depends on prior steps, the Verify section must confirm the prior step is done.

This prevents three glitches observed in the Lana-V2-Dev session: (1) test regressions surviving multiple prompts because "bun test green" did not name the affected test file, (2) removed concepts silently persisting, (3) implementation proceeding without spec prerequisites.

Verifiable from artifact: check that verification sections name specific test files when code changes affect tests, include residual sweeps when concepts are removed, and confirm prior steps when dependencies exist.

**BAD** (generic verification, no specific test file):
`````markdown
Verify: bun test green, bun tsc --noEmit green.
```
`````

**GOOD** (specific test file named, residual sweep included):
`````markdown
Verify: Run `bun test tests/unit/prompt_assemble.test.ts`. All tests pass. `bun tsc --noEmit` — no type errors. `Select-String -Pattern 'guard_request' -Path src/` returns zero matches. STRUT step P3-S4 is `[x]` in `__STRUT_LANAV2HRNS.md`.
```
`````

## PRMT-HS-08: Prior-Step Verification for Dependent Prompts

When a prompt depends on a prior step (spec amendment before implementation, fixture creation before equivalence test), the prompt must verify the prior step is done before proceeding. This prevents STRUT sequencing violations where implementation runs without spec backing.

Verifiable from artifact: check that dependent prompts include a prior-step verification in the opening or verify section: "Confirm STRUT step [ID] is `[x]` in [filename]."

**BAD** (no prior-step check):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P3-S5.

Implement the gate socket for all 15 tools.
```
`````

**GOOD** (prior-step verification):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P3-S5.

Confirm in PROGRESS.md that STRUT step P3-S4 is `[x]`. Stop if it is not.

Implement the gate socket for all 15 tools.
```
`````

## PRMT-RB-01: Findings Card Designated

Every prompt sequence that risks encountering problems MUST designate a findings card — a card file loaded and updated by every prompt that needs it. The card records glitches, spec-code mismatches, and unexpected findings between prompts. The card is created once and appended to by every implementation prompt in the sequence. No prompt creates a new findings card; all append to the same one.

Session PROBLEMS.md records problems encountered during prompt execution that must be approached later (blockers, deferred issues). The findings card captures ALL glitches including those fixed in-prompt, not just blockers. See PRMT-RB-07 for the PROBLEMS.md distinction.

Verifiable from artifact: check that the prompt sequence names a `__CARD_[TOPIC]-Findings.md` card in at least one prompt or in the session setup.

**BAD** (no findings card designated):
`````markdown
```
Implement the authentication module. Run tests.
```
`````

**GOOD** (findings card designated in card 00):
`````markdown
```
## Standing constraints

...
- Findings card: `__CARD_[TOPIC]-Findings.md` — file glitches, spec-code mismatches, and unexpected findings
...
```
`````

## PRMT-RB-02: Findings Card Named in Card 00

The findings card is named once in card 00 `__CARD_00-Rules.md` section "Standing constraints" or in the prompt sequence setup. There is no per-prompt `Findings card:` directive line; the agent loads unresolved titles from the `prompt-protocol.py start` output.

Verifiable from artifact: card 00 or sequence setup names the `__CARD_[TOPIC]-Findings.md` file; no implementation prompt contains a `Findings card:` directive line.

## PRMT-RB-03: Findings Card Read at Prompt Startup

Each prompt receives unresolved findings titles from the `prompt-protocol.py start` output (`DATA: findings`), after reading session cards and before starting work. The agent scans the titles for entries from prior prompts that affect the current prompt's scope. Full entries are read only when a title matches the current prompt's work.

Verifiable from artifact: check that `prompt-protocol.py start` outputs `DATA: findings` with unresolved titles, or that the prompt explicitly loads the findings card at startup if no protocol is used.

## PRMT-RB-04: Glitches Filed in Findings Card Before End-of-Prompt Protocol

Glitches and findings are filed in the findings card before `prompt-protocol.py end`. The agent records what happened, why, and how to prevent it. Filing happens after verification and before the end call.

Verifiable from artifact: check that the prompt body or card 00 end-of-prompt protocol includes a findings-card update step before `prompt-protocol.py end`.

## PRMT-RB-05: Glitch Entry Format

Each glitch entry in the findings card MUST record: title, severity (HIGH/MEDIUM/LOW), expected state (with prompt step ID and line), actual state, root cause, resolution (or PROBLEMS.md reference), and prevention note. Entries without all six fields are incomplete.

Verifiable from artifact: check that entries in the findings card follow the six-field format.

## PRMT-RB-06: Card System Start/End Protocol

When a prompt sequence uses the protocol, card 00 Section 3 is the `prompt-protocol.py start` call and card 00 Section 4 is the `prompt-protocol.py end` call. The start call returns `DATA:` findings and `never_again` lines. The end call expects a findings-card edit step when a glitch occurred, then returns `DATA:` unrelated_changes.

Verifiable from artifact: card 00 Section 3 contains the `start` call and Section 4 contains the findings-card edit step followed by the `end` call.

**BAD** (card 00 Section 4 without `end` call):
`````markdown
## 4. End-of-prompt protocol
1. Verification named in the prompt passed
2. File glitches and findings in __CARD_[TOPIC]-Findings.md
3. Mark the STRUT step [ ] -> [x]
4. Append one line to session PROGRESS.md
5. Commit both repos where changed
```
`````

**GOOD** (card 00 Sections 3 and 4 with two-call protocol):
`````markdown
## 3. Start-of-prompt protocol

1. Run `prompt-protocol.py start --session-folder [SESSION_FOLDER] --working-folder [WORKING_FOLDER] --step [STEP] --prompt-file [FILE] --card [CARD]`
2. Read `__CARD_00-Rules.md` section "Standing constraints" and the cards the prompt names
3. Read `DATA:` findings and `never_again` lines from the `start` output
4. This prompt has execution authority (PRMT-EX-03). Do not ask for confirmation before executing. Execute within the Constraints section boundaries.

## 4. End-of-prompt protocol

1. File glitches and findings in __CARD_[TOPIC]-Findings.md
2. Run `prompt-protocol.py end --session-folder [SESSION_FOLDER] --working-folder [WORKING_FOLDER] --step [STEP] --prompt-file [FILE]`
3. Read `DATA:` unrelated_changes from the `end` output
```
`````

## PRMT-RB-07: Session PROBLEMS.md Records Deferred Problems

Session PROBLEMS.md records problems encountered during prompt execution that must be approached later. This includes: blockers that stopped a prompt from completing, prompts stopped because the same failure repeated (the entry names the Fails entry ID, e.g. `FL-03`), and deferred issues that could not be fixed in-prompt. PROBLEMS.md does NOT replace the findings card or the Fails card — command failures and hangs go to the Fails card (PRMT-RB-08), content glitches to the findings card.

Verifiable from artifact: check that PROBLEMS.md entries describe problems requiring later attention, not detailed glitch logs.

## PRMT-RB-08: Fails Card and Runtime-Check Line

Every prompt sequence that runs commands uses the Fails card of its working folder, `_agentwork/__CARD_[TOPIC]-Fails.md` (structure and rules: @skills:terminal-robustness `ROBUSTNESS_CARD_SKELETON.md`); `/write-prompts` reuses it if present, else creates it. Every implementation prompt carries exactly one runtime-check line in Constraints (template: `PROMPTS_ROBUSTNESS_GUIDES.md` Section 2b). The line makes the agent state the expected seconds, check the "Never again" list before each command, read the `ALIVE` lines while a command runs, end it only on a hang verdict, compare with `elapsed=` from the runner log, write a Fails entry at once on failure, and stop the prompt when the same failure repeats.

Verifiable from artifact: the Fails card exists; each implementation prompt has exactly one line starting with `Runtime check:` that names the Fails card.

**BAD** (time limit ends slow work, hang recorded nowhere, no expectation stated):
`````markdown
```
Constraints:
- Hang safety: no command may wait for stdin. Test suites run with a 10-minute cap. On cap: kill, record in PROBLEMS.md, continue.
```
`````

**GOOD**:
`````markdown
```
Constraints:
- Hang safety: commands per `agent-behavior.md` Terminal Hang Prevention (supervised runner); bans and expected runtimes per `_agentwork/__CARD_01-Robustness.md`.
- Runtime check: before each command state the expected seconds and check the "Never again" list in `_agentwork/__CARD_01-Fails.md`; while it runs read the `ALIVE` lines in the runner log and end it only on a hang verdict, never for its runtime; after it compare with `elapsed=`; on KILLED, ERROR, unexpected exit, or elapsed above both 3x expected and expected + 30 s, write a Fails card entry at once, fix the root cause, continue (a finished slow command is never re-run); same failure twice in this prompt: stop with a PROBLEMS.md entry naming the Fails entry ID.
```
`````

## PRMT-SQ-04: Interleaved Verification Prompts

Insert a verification prompt after every checkpoint interval of implementation prompts with judgement output, plus a final checkpoint at the end of every prompts file. The checkpoint interval comes from the Items value of the `intended_model` row in `MODEL_INVENTORY.md`: Items 8 every 3, Items 6 every 2, Items 5 or less after every such prompt (`PROMPTS_GUIDES.md` Section 1g step 6). Deterministic prompts (protocol calls, script runs, file edits) are verified by the next `prompt-protocol.py start` guards and any named tests, not by a separate verification prompt. A verification prompt runs `/verify` against the planning document (STRUT or TASKS) and the prompts file for judgement-output prompts executed so far, then runs `/fix` to address gaps and remaining work. The final checkpoint of each prompts file also promotes the Fails card "Never again" lines to the robustness card banned list (Fails card rules in `ROBUSTNESS_CARD_SKELETON.md`). This catches drift early — before downstream prompts build on incorrect state.

Rationale: An observed security remediation sequence had 5 sub-chains with 3-5 prompts each. Without interleaved verification, spec-code mismatches accumulated across prompts and were only caught at the end, requiring expensive rework. Interleaved verification catches drift at the point of occurrence, limiting blast radius to one checkpoint interval instead of the full sequence.

Verification prompts are NOT implementation prompts — they do not run code, tests, or builds. They run `/verify` and `/fix` workflows only. They do not count toward the 10 implementation prompts per file (PRMT-SC-04).

Verifiable from artifact: no run of consecutive judgement-output implementation prompts is longer than the checkpoint interval, and the last prompt of the file is a verification prompt (containing `/verify` and `/fix` workflow calls) that names the Fails card and the robustness card for the promotion step.

**BAD** (5 implementation prompts at Items 6, no interleaved verification):
`````markdown
## Prompt 1 - Setup
```
[implementation prompt]
```
---
## Prompt 2 - Implement Auth
```
[implementation prompt]
```
---
## Prompt 3 - Implement Token Validation
```
[implementation prompt]
```
---
## Prompt 4 - Implement Rate Limiting
```
[implementation prompt]
```
---
## Prompt 5 - Finalize
```
[implementation prompt]
```
`````

**GOOD** (5 implementation prompts at Items 6, checkpoints after prompt 2, prompt 4, and final):
`````markdown
## Prompt 1 - Setup
```
[implementation prompt]
```
---
## Prompt 2 - Implement Auth
```
[implementation prompt]
```
---
## Verification Checkpoint 1

<!-- Verify prompts 1-2 against STRUT before continuing. -->

```
Read `__CARD_00-Rules.md` and `[STRUT file]`. Treat earlier conversation as compacted. Verification checkpoint after prompts 1-2.

/verify

current state against `[STRUT file]` for prompts executed so far.

/fix

all gaps and remaining work.
```
---
## Prompt 3 - Implement Token Validation
```
[implementation prompt]
```
---
## Prompt 4 - Implement Rate Limiting
```
[implementation prompt]
```
---
## Verification Checkpoint 2

<!-- Verify prompts 1-4 against STRUT before final prompt. -->

```
Read `__CARD_00-Rules.md` and `[STRUT file]`. Treat earlier conversation as compacted. Verification checkpoint after prompts 3-4.

/verify

current state against `[STRUT file]` for prompts executed so far.

/fix

all gaps and remaining work.
```
---
## Prompt 5 - Finalize
```
[implementation prompt]
```
---
## Verification Checkpoint 3

<!-- Final checkpoint: verify prompts 1-5 against STRUT. -->

```
Read `__CARD_00-Rules.md` and `[STRUT file]`. Treat earlier conversation as compacted. Final verification checkpoint after prompt 5.

/verify

current state against `[STRUT file]` for all prompts.

/fix

all gaps and remaining work.
```
`````

## PRMT-SQ-05: Clickable Summary Artifact List at Sequence End

The final prompt of every prompt sequence file (the final checkpoint or final implementation prompt) MUST require the executing agent to conclude its report with a clickable summary artifact list of all output files created, modified, or verified by the sequence.

The summary list must NOT be wrapped in code fences (agent responses are rendered as Markdown directly). Artifacts MUST be organized with multiple headings, one for each output group:

### [Group 1 Heading]
<what was done and what do these files contain>
- `relative/path/to/file1` - <description of file purpose or content>
- `relative/path/to/file2` - <description of file purpose or content>

### [Group 2 Heading]
<what was done and what do these files contain>
- `relative/path/to/file3` - <description of file purpose or content>

Format elements:
- **Multiple headings for output groups**: Organize files into distinct categories with Markdown headings (e.g., `### Primary Deliverables`, `### Run Reports & Data`, `### Session Tracking`).
- **`<what was done and what do these files contain>`**: Directly under each group heading, provide a clear, concise overview summarizing the actions performed and explaining what content the output files in that group contain.
- **`- `relative/path/to/file` - <description of file purpose or content>`**: A bulleted list where each file path is enclosed in backticks as a workspace-relative path with forward slashes (e.g., `` `docs/_INFO_HOW_DEVIN_WORKS.md` ``), followed by ` - ` and a concise description of the file's purpose or content.
- **No code fences**: Output standard Markdown directly so paths are rendered as interactive chips in the chat panel.
- **No `file:///` links or raw HTML**: Never use `[filename](file:///path)` or `<a href="...">`. Devin Desktop's Markdown renderer strips `file:` protocol URLs, rendering them as unclickable dead links (`href=""` with `preventDefault()`). Backticked workspace-relative paths are automatically parsed by Devin's chat engine (`PDo` pattern), converted to internal `cci:` URIs, and rendered as interactive clickable chips that jump directly to the file in the editor upon clicking.

Rationale: At sequence completion, the reviewer needs immediate, one-click access to all deliverables without hunting through directories or parsing terminal logs. In Devin / Cascade, `file:///` URLs are stripped by protocol sanitization and render as unclickable dead links. Backticked workspace-relative paths with forward slashes (`path/to/file.ext`) are recognized by Devin's chat transformer, verified against disk, and rendered as clickable file chips with editor jumps. Grouping by multiple headings with explanatory context provides immediate orientation before the reviewer inspects the files.

Verifiable from artifact: The final prompt in `_PROMPTS_*.md` contains an instruction in its STOP directive requiring a clickable summary artifact list with multiple headings for each output group, what was done / file contents description under each heading, and backticked workspace-relative paths (`` `relative/path/to/file` ``) with descriptions, without code fence wrapping or `file:///` URLs.

**BAD** (final prompt STOP report does not require clickable artifact list, or only asks for plain status):
`````markdown
**STOP.** Report: items completed, tests passed, and final status.
`````

**BAD** (uses unclickable file:/// links or raw HTML):
`````markdown
**STOP.** Report: list of files modified formatted as [filename](file:///path/to/file) or <a href="...">.
`````

**GOOD** (final prompt specifies multiple headings per output group, explanation, and backticked workspace paths):
`````markdown
**STOP.** Report: verify findings fixed / open, commit hash, final run status, and a clickable summary artifact list with separate headings for each output group formatted as:
### [Output Group Heading]
<what was done and what do these files contain>
- `relative/path/to/file` - <description of file purpose or content>
(Do not wrap the list in code fences. Use backticked workspace-relative paths with forward slashes so Devin renders them as clickable file chips. Never use file:/// links or raw HTML).
`````

## PRMT-CT-12: Prefer Agent Tools Over Shell Commands for File Operations

Prompts must direct the agent to use built-in tools (grep_search, read_file, find_by_name, code_search) for file search, read, and list operations. Shell commands (Select-String, Get-ChildItem -Recurse, Get-Content, cat, grep, find, rg.exe) must not appear in prompt bodies for file exploration or reading. Shell commands are for process execution only: builds, tests, git operations, and explicit residual sweeps in verification sections.

Rationale: Agent built-in tools are faster, non-hanging, and respect workspace permissions. Shell commands for file operations risk hangs (Get-Content -Wait, Get-ChildItem -Recurse on large trees, pipe deadlocks) and bypass the agent's file access layer. A Lana-V2-Dev session documented shell commands causing 2>&1 pipe deadlocks with Blocking: true, and Get-ChildItem -Recurse hanging on large trees. Another session documented grep_search tool failures (tool bug, not prompt-related), but prompts embedding shell commands as default approach prevents the agent from leveraging its tools when they work correctly.

Verifiable from artifact: scan prompt bodies (excluding Verify sections) for shell file-operation commands (Select-String, Get-ChildItem, Get-Content, cat, grep, find, rg). If found outside Verify sections, the prompt violates this rule. Verify sections may use shell commands for residual sweeps and explicit command-based checks.

**BAD** (prompt body uses shell command for file search):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Search for all references to `validateToken` in src/ using `Select-String -Pattern 'validateToken' -Path src/ -Recurse`.
```
`````

**GOOD** (prompt body uses agent tool directive):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Search for all references to `validateToken` in src/ using the grep_search tool.
```
`````

**GOOD** (Verify section uses shell command for residual sweep — acceptable):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Remove all references to `guard_request` from src/.

Verify: `Select-String -Pattern 'guard_request' -Path src/` returns zero matches.
```
`````

## PRMT-HS-09: Targeted Test Scope

Verification sections must run specific test files, not the full test suite, during implementation steps. Full test suite runs are reserved for final verification steps only. Running the full suite during implementation risks hangs from long-running integration tests, flaky timing-dependent tests, and process accumulation.

This rule strengthens PRMT-HS-07 (which requires naming specific test files) by also requiring that only those files are executed, not the full suite. A Lana-V2-Dev session documented the full `bun test` suite hanging indefinitely, while targeted test files completed in seconds. Another session documented a flaky test that failed in the full suite but passed in isolation due to timing pressure from other tests in the same run.

Verifiable from artifact: check that verification sections in implementation prompts run specific test files (e.g., `bun test tests/unit/auth.test.ts`), not bare `bun test` or `npm test` (full suite). Final verification steps may run the full suite if explicitly marked as such.

**BAD** (full suite during implementation):
`````markdown
```
Fix the token validation bug where expired tokens crash the server.

Verify: Run `bun test`. All tests pass.
```
`````

**GOOD** (targeted test files during implementation):
`````markdown
```
Fix the token validation bug where expired tokens crash the server.

Verify: Run `bun test tests/unit/auth.test.ts tests/unit/token_validator.test.ts`. All tests pass.
```
`````

**GOOD** (full suite in final verification — acceptable when explicitly marked):
`````markdown
```
Final verification: run the full test suite to confirm no regressions.

Verify: Run `bun test --timeout 20000` (per-test timeout; expected runtime of the full suite from the robustness card). All tests pass.
```
`````

## PRMT-CT-13: Timestamp from Request Metadata

Document History timestamps must match the wall clock from the current prompt's request metadata, not extrapolated or estimated. When a prompt generates timestamps for Document History entries, use the timestamp from the request or prompt submission metadata.

Agents often generate timestamps by estimating the current time from their training data or internal clock. These estimates drift — sometimes by hours or days. The request metadata contains the actual submission timestamp, which is the authoritative source for Document History entries.

Verifiable from artifact: check that Document History timestamps in files modified by the prompt match the timestamp from the prompt's request metadata. If timestamps are ahead of or behind the request time, the prompt violated this rule.

**BAD** (timestamp extrapolated, runs ahead of wall clock):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Update the Document History section of `_SPEC_Auth.md` with today's changes.
```
`````
Result: Document History entry reads `[2026-03-20 14:30]` but the prompt was submitted at `2026-03-19 10:15`. The agent estimated the timestamp and was off by over a day.

**GOOD** (timestamp from request metadata):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Update the Document History section of `_SPEC_Auth.md` with today's changes. Use the timestamp from this prompt's request metadata for the Document History entry.
```
`````
Result: Document History entry reads `[2026-03-19 10:15]` matching the prompt submission timestamp.

## PRMT-CT-14: Banned-Term Sweep Recording

When recording a banned-term sweep in Document History or findings, describe the pattern shape (e.g., "swept for banned terms in filenames"), not the literal banned pattern. Spelling banned literals in the recording plants them in the document.

Banned terms are banned because they should not appear in the document. Recording the literal banned pattern in a Document History entry or findings card defeats the purpose of the sweep — the banned term is now in the document, in the sweep record itself.

Verifiable from artifact: check Document History entries and findings card entries that record banned-term sweeps. If the entry contains the literal banned pattern instead of a description of the pattern shape, the prompt violated this rule.

**BAD** (sweep record spells the banned literal):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Sweep the codebase for banned terms. Record the sweep in Document History.
```
`````
Result: Document History entry reads "Swept for `deprecated_api_v2` in filenames" — the banned term `deprecated_api_v2` is now in the document.

**GOOD** (sweep record describes pattern shape, does not spell the literal):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Sweep the codebase for banned terms. Record the sweep in Document History. Describe the pattern shape, do not spell the banned literal.
```
`````
Result: Document History entry reads "Swept for banned terms in filenames" — no banned literal appears in the record.

## PRMT-HS-10: Spec-Code Consistency Check

When a prompt changes code that has an associated spec, the Verify section must include a spec-code consistency check for the changed clauses. The Verify section names the spec file and the clauses affected by the code change.

Specs and code drift apart when one changes without the other. A prompt that modifies code without checking the spec leaves the spec stale. The spec-code consistency check ensures the prompt verifies that the spec still accurately describes the code after the change.

Verifiable from artifact: check that the Verify section of prompts modifying code with an associated spec names the spec file and the clauses affected by the code change. If the Verify section does not mention the spec file, the prompt violates this rule.

**BAD** (code change without spec consistency check):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Change the token expiration from 30 minutes to 60 minutes in `src/auth/issuer.ts`.

Verify: Run `npx jest tests/unit/auth.test.ts`. All tests pass.
```
`````
Result: Code changed, spec `_SPEC_Auth.md` still says "tokens expire after 30 minutes". Spec is now stale.

**GOOD** (code change with spec consistency check):
`````markdown
```
Read `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P2-S1.

Change the token expiration from 30 minutes to 60 minutes in `src/auth/issuer.ts`.

Verify: Run `npx jest tests/unit/auth.test.ts`. All tests pass. Check `_SPEC_Auth.md` section 3.2 (Token Expiration) still matches the new 60-minute TTL. Update spec if drifted.
```
`````
Result: Code changed, spec verified and updated if needed. Spec-code consistency maintained.

## PRMT-HS-11: Agent Tool Limits from the Robustness Card

Agent-tool robustness (tool-call payload size, edit chunking, stall recovery) is separate from terminal robustness (commands run in the terminal). The prompt-writing agent is assumed to be the prompt-executing agent, so the single source is the writing agent's agent-specific rule file, section Tool-Call Payload Limit; if absent, `promptsystem-tools.md` Large File Writes. The robustness card section `## Agent tool limits` holds a verbatim copy of that rule. Prompts that write or edit files reference the card; they never restate a token number.

A token number written into a prompt goes stale when the rule changes and overrides the agent-specific limit (a "~4,000 tokens" prompt hangs an agent whose limit is lower).

Verifiable from artifact: 1) the card has `## Agent tool limits` whose text equals the source rule of the writing agent, 2) every prompt that writes or edits files has an `Agent tool limits: see [card]` constraint, 3) no prompt contains a per-write token number.

**BAD** (token number restated in prompt):
`````markdown
```
- Follow `core-conventions.md`; split writes above ~4,000 tokens into sequential edits
```
`````
Result: An agent with a lower limit follows the prompt, sends 3,500-token edits, tool calls stall.

**GOOD** (card reference):
`````markdown
```
- Agent tool limits: see `_agentwork/__CARD_[TOPIC]-Robustness.md` section "Agent tool limits"; one section or media type per tool call
```
`````
Result: Limit comes from the agent rule via the card; rule changes propagate on the next card refresh.
