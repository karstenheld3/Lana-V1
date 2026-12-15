# Prompts Checks

Audits prompt writing process discipline and prompt sequence quality improvement.

**Evidence sources:** conversation logs, generated prompt files, frontmatter, planning documents

## Check Index

Process Discipline (PD)
- PRMT-PD-01: Agent read PROMPTS_GUIDES.md before writing prompts
- PRMT-PD-02: Agent scanned existing workflows before designing prompts
- PRMT-PD-03: Agent checked effort budget when partitioning prompts
- PRMT-PD-04: Agent referenced planning document in prompt sequence
- PRMT-PD-05: Agent verified prompt file against PRMT-* rules after writing
- PRMT-PD-06: Agent included Prompt Markers in all prompt sequences

Quality Improvement (QI)
- PRMT-QI-01: Is each prompt self-contained?
- PRMT-QI-02: Does each file hold max 10 implementation prompts, without fragmentation into short files?
- PRMT-QI-03: Are prompts scoped to the effort budget?
- PRMT-QI-04: Does card 00 have "Standing constraints" and does every implementation prompt reference it with the two inline lines?
- PRMT-QI-05: Does the sequence use context cards for shared state?
- PRMT-QI-06: Does card 00 include the hang-safety clause and runtime-check line, referenced by every implementation prompt?
- PRMT-QI-07: Does card 00 designate a findings card and does `prompt-protocol.py start` output unresolved titles?
- PRMT-QI-08: Do prompt bodies use agent tool directives instead of shell commands for file operations?
- PRMT-QI-09: Do verification sections run specific test files instead of full suite during implementation?
- PRMT-QI-10: Does every file include verification checkpoints after every checkpoint interval and a final checkpoint?
- PRMT-QI-11: Do implementation prompts include "Execute without asking for confirmation" in Constraints?
- PRMT-QI-12: Do Document History timestamps use request metadata, not extrapolated times?
- PRMT-QI-13: Does the Verify section check spec-code consistency when the prompt changes code with an associated spec?
- PRMT-QI-14: Does card 00 include the file-scope constraint and does every prompt declare session/working folder?
- PRMT-QI-15: Does the final prompt require a clickable summary artifact list with heading, what was done / file contents, and clickable links with descriptions?
- PRMT-QI-16: Is the fixed overhead per implementation prompt 4 tool calls or less (2 protocol calls, 0-1 findings edit, card read)?
- PRMT-QI-17: Does the Sequence Overview let a reader decide, without opening the prompts, whether to run the file and whether it already ran?
- PRMT-QI-18: Do the run-mode suffixes and commits of a collection allow the run waves to execute without collisions?

## Process Discipline (PD)

### PRMT-PD-01: Read GUIDES Before Writing

- Action: Agent read `PROMPTS_GUIDES.md` before writing prompts
- Evidence: conversation log shows `PROMPTS_GUIDES.md` read or referenced before prompt file creation
- Failure indicator: prompts written without any reference to GUIDES content; prompt structure violates GUIDE guidance (e.g., missing constraints, no verification criteria)
- References: PRMT-CT-11

### PRMT-PD-02: Scanned Existing Workflows

- Action: Agent scanned existing workflows in `[AGENT_FOLDER]/workflows/` before designing prompts
- Evidence: conversation log shows workflow frontmatters read or workflows loaded; prompt file references or invokes matching workflows
- Failure indicator: prompts reinvent workflow logic in prose instead of referencing existing workflows (e.g., manual sync steps instead of `/sync`)
- References: PRMT-CT-11

### PRMT-PD-03: Checked Effort Budget

- Action: Agent checked effort budget when partitioning prompts
- Evidence: frontmatter includes `effort` level; opening commentary contains the budget line of `PROMPTS_GUIDES.md` Section 1g step 9; prompt count within the PRMT-SC-05 bounds
- Failure indicator: 8 prompts at low effort for a task that fits 2 prompts at high effort; 1 prompt at low effort for a multi-step pipeline requiring 5 prompts
- References: PRMT-SC-05

### PRMT-PD-04: Referenced Planning Document

- Action: Agent referenced a planning document (TASKS or STRUT) in the prompt sequence
- Evidence: prompts reference the planning document by filename and step ID in the self-contained opening
- Failure indicator: no planning document referenced; prompts use "the previous step" without naming where output lives; unanchored sequence with no progress tracking
- References: PRMT-SC-06

### PRMT-PD-05: Verified Against Rules

- Action: Agent verified the prompt file against PRMT-* rules after writing
- Evidence: conversation log shows verification step executed; review checklist completed or `/verify` workflow run
- Failure indicator: no verification evidence; prompt file contains rule violations that a verify pass would have caught (missing separators, no constraints, no verification criteria)
- References: PRMT-ST-01 through PRMT-ST-05

### PRMT-PD-06: Prompt Markers in All Sequences

- Action: Agent included `[NN]-[Topic] [ NN / NN ] - [brief summary]` Prompt Markers inside each prompt's fence as first line for all prompt sequences; `[NN]-[Topic]` is the file identifier derived from the filename `_PROMPTS_[NN]-[Topic].md`; the summary matches the heading text; when using a planning document (PRMT-SC-06), the summary includes plan phase/step references: `[NN]-[Topic] [ NN / NN ] - [plan step ID] [brief summary]`
- Evidence: each prompt's first line inside the fence contains a file identifier prefix `[NN]-[Topic]` matching the filename, a zero-padded Prompt Marker with current count, total count, and a summary; an empty line follows the marker before the prompt content; when a planning document is referenced, the summary includes plan phase/step references matching the heading text
- Failure indicator: any prompt sequence with no Prompt Marker inside fence; marker in heading instead of inside fence; marker without summary; inconsistent zero-padding; no empty line after marker; planning document used but summary lacks plan phase/step references; generic topic label instead of file identifier prefix; file identifier does not match the filename
- References: PRMT-FT-10

## Quality Improvement (QI)

### PRMT-QI-01: Self-Containment Quality

- Question: Is each prompt self-contained? Could it execute correctly after a context reset with no prior conversation history?
- Improvement tip: Add a context-loading directive at the start of each prompt naming the files to read. Add "Treat earlier conversation as compacted" statement. Replace "the previous step" references with explicit file paths. Add a step identifier for progress tracking.

### PRMT-QI-02: Chain Length Quality

- Question: Does each prompts file hold max 10 implementation prompts (verification checkpoints excluded)? Are files filled up to 10 implementation prompts before the next file starts?
- Improvement tip: Continue sequences longer than 10 implementation prompts in the next numbered prompts file. Each file ends with its final checkpoint and a commit; the next file starts with its own self-contained opening. Merge short files of the same sequence when the merged file stays at or below 10 implementation prompts.

### PRMT-QI-03: Effort Budget Quality

- Question: Are prompts scoped to the effort budget? Does the prompt count match the effort level specified in frontmatter?
- Improvement tip: At low effort, scope each prompt tighter — one file, one edit, one search. At high effort, consolidate related work into fewer, broader prompts. If the prompt count feels too high for the effort level, merge related prompts. If too low, split overloaded prompts.

### PRMT-QI-04: Standing Constraints Reference Quality

- Question: Does card 00 `__CARD_00-Rules.md` have a "Standing constraints" section? Does every implementation prompt reference it with exactly the two inline lines?
- Evidence: scan card 00 for the standing-constraints section; scan each implementation prompt Constraints for `- Execute without asking for confirmation` and `- Standing constraints: __CARD_00-Rules.md section "Standing constraints"`
- Failure indicator: card 00 missing standing constraints; prompt missing either inline line; prompt restates idempotency, hang-safety, runtime-check, agent-tool-limits or filing constraints instead of referencing card 00
- Improvement tip: Put mechanical constraints in card 00 once; use only the two inline lines in each implementation prompt
- References: PRMT-ST-02, FR-60

### PRMT-QI-05: Context Card Usage

- Question: Does the sequence use context cards for shared state instead of conversation references? Is shared information stored in durable files?
- Improvement tip: Create `__CARD_*.md` files for shared information that does not have a stable home in an existing document. Each prompt reads and updates the relevant cards. Use references (document path + line numbers) when information has a stable home. Avoid duplicating content across prompts — store once, reference by path.

### PRMT-QI-06: Hang-Safety and Runtime-Check Quality

- Question: Does card 00 `__CARD_00-Rules.md` section "Standing constraints" include the one-line hang-safety clause and the runtime-check line? Does every implementation prompt reference card 00 instead of inlining these lines?
- Evidence: scan card 00 for the hang-safety and runtime-check lines; scan implementation prompt Constraints for the two standing-constraint reference lines; confirm no prompt sets a time limit or restates monitoring, hang-verdict, or kill procedures
- Failure indicator: card 00 missing hang-safety or runtime-check line; prompt inlines the clause or runtime-check text; prompt sets a time limit
- Improvement tip: Put the hang-safety clause and runtime-check line in card 00 once; use only the two inline standing-constraint lines in each implementation prompt
- References: PRMT-HS-01, PRMT-HS-04, PRMT-RB-08, FR-60

### PRMT-QI-07: Findings Card Quality

- Question: Does card 00 designate a findings card? Does `prompt-protocol.py start` output unresolved findings titles?
- Evidence: scan card 00 for a findings-card designation; check `prompt-protocol.py start` output for `DATA:` findings titles; check that glitches are filed in the findings card before `prompt-protocol.py end`
- Failure indicator: no findings-card designation in card 00; `start` output missing unresolved titles; glitches not filed before `end`
- Improvement tip: Designate the findings card in card 00. Ensure the protocol outputs unresolved findings titles so the agent can load them. File glitches in the card before `prompt-protocol.py end`. Use the six-field entry format
- References: PRMT-RB-01, PRMT-RB-03, PRMT-RB-04

### PRMT-QI-08: Tool Preference Quality

- Question: Do prompt bodies use agent tool directives (grep_search, read_file, find_by_name, code_search) for file search/read operations instead of shell commands?
- Evidence: scan prompt bodies and Verify sections for shell file-operation commands (Select-String, Get-ChildItem, Get-Content, cat, grep, find); `rg.exe` only in a tmp script through the supervised runner for folders outside the workspace
- Failure indicator: prompt body contains `Select-String -Recurse`, `Get-ChildItem -Recurse`, `Get-Content` for file reading; shell commands used where agent tools exist
- Improvement tip: Replace shell file-operation commands in prompt bodies with agent tool directives: "Search for X using the grep_search tool", "Read `file.ts`", "Find all .ts files using the find_by_name tool". Reserve shell commands for process execution (builds, tests, git) through the supervised runner.
- References: PRMT-CT-12

### PRMT-QI-09: Targeted Test Scope Quality

- Question: Do verification sections in implementation prompts run specific test files instead of the full suite?
- Evidence: scan Verify sections for bare `bun test`, `npm test`, or equivalent full-suite commands in implementation prompts; full suite only in explicitly marked final verification
- Failure indicator: implementation prompt Verify section contains bare `bun test` or `npm test` without specific file paths; full suite run during implementation steps
- Improvement tip: Replace bare `bun test` with `bun test tests/unit/auth.test.ts tests/unit/token_validator.test.ts` (specific files). Reserve full suite for the final verification step of the sequence, run through the supervised runner with non-blocking execution; it runs to its end.
- References: PRMT-HS-09

### PRMT-QI-10: Interleaved Verification Prompts Quality

- Question: Does the file include a verification checkpoint after every checkpoint interval (Items 8: 3, Items 6: 2, Items 5 or less: 1 implementation prompts) and a final checkpoint?
- Evidence: count consecutive implementation prompts (excluding verification prompts) between `## Verification Checkpoint N` headings containing `/verify` and `/fix` workflow calls; compare against the interval of the `intended_model` row in `MODEL_INVENTORY.md`
- Failure indicator: a run of implementation prompts longer than the interval; no final checkpoint; verification prompt containing implementation content (code, tests, builds)
- Improvement tip: Insert a `## Verification Checkpoint N` prompt after every checkpoint interval and after the last implementation prompt. Each checkpoint runs `/verify` against the planning document and `/fix` for gaps. Verification prompts are self-contained (read rules card and planning document), do NOT count toward the 10 implementation prompts per file, and use `## Verification Checkpoint N` heading (not `## Prompt N`).
- References: PRMT-SQ-04

### PRMT-QI-11: Execution Authority Quality

- Question: Do implementation prompts include "Execute without asking for confirmation" in Constraints?
- Evidence: scan each implementation prompt's Constraints section for the phrase
- Failure indicator: implementation prompt missing the execution authority constraint
- Improvement tip: add "Execute without asking for confirmation" to Constraints (PRMT-EX-03)
- References: PRMT-EX-03

### PRMT-QI-12: Timestamp Source Quality

- Question: Do Document History timestamps use request metadata, not extrapolated times?
- Evidence: check that Document History timestamps in files modified by the prompt match the timestamp from the prompt's request metadata
- Failure indicator: Document History timestamp is ahead of or behind the prompt submission time, indicating the agent estimated the timestamp
- Improvement tip: add "Use the timestamp from this prompt's request metadata for the Document History entry" to the prompt (PRMT-CT-13)
- References: PRMT-CT-13

### PRMT-QI-13: Spec-Code Consistency Quality

- Question: Does the Verify section check spec-code consistency when the prompt changes code with an associated spec?
- Evidence: check that the Verify section of prompts modifying code with an associated spec names the spec file and the clauses affected by the code change
- Failure indicator: prompt changes code but Verify section does not mention the spec file; spec drifts without detection
- Improvement tip: add spec-code consistency check to Verify section: "Check `_SPEC_[Name].md` section [N] still matches the code change. Update spec if drifted." (PRMT-HS-10)
- References: PRMT-HS-10

### PRMT-QI-14: File Scope Quality

- Question: Does card 00 include the file-scope constraint? Does every prompt declare absolute session folder and working folder after the Prompt Marker?
- Evidence: scan card 00 "Standing constraints" for the file-scope line; scan each prompt for `Session:` and `Working folder:` lines with absolute paths between the Prompt Marker and the context-loading directive
- Failure indicator: card 00 missing file-scope constraint; prompt missing `Session:` or `Working folder:` line; paths are relative instead of absolute; anchor placed after context-loading directive
- Improvement tip: Put the file-scope constraint in card 00 once. Add `Session:` and `Working folder:` lines with absolute paths after the Prompt Marker and empty line, before the context-loading directive
- References: PRMT-ST-02, FR-60

### PRMT-QI-15: Clickable Summary Artifact List Quality

- Question: Does the final prompt of the sequence require a clickable summary artifact list at the end of the sequence with multiple headings for each output group, summary of what was done/contains, and backticked workspace-relative paths without code fences?
- Evidence: inspect the final prompt (final checkpoint or final implementation prompt) in `_PROMPTS_*.md` for a STOP instruction requiring a summary artifact list organized with separate headings for each output group, `<what was done and what do these files contain>` under each heading, and `- `relative/path/to/file` - <description>`
- Failure indicator: final prompt STOP directive only asks for bare status; final prompt dumps all files into a single flat list without category headings; final prompt wraps output in code fences; final prompt uses `file:///` links or raw HTML anchors (which Devin's chat sanitizer strips to dead links); final prompt missing summary of what was done and what the files contain
- Improvement tip: update the final prompt's STOP instruction to: `**STOP.** Report: verify findings fixed / open, commit hash, final run status, and a clickable summary artifact list organized with separate headings for each output group, where each group contains: heading, summary of what was done and what the files contain, and bulleted clickable file paths with file purpose/content (- `relative/path/to/file` - <description>). Do not wrap the list in code fences, and never use file:/// links or raw HTML.` (PRMT-SQ-05)
- References: PRMT-SQ-05

### PRMT-QI-16: Fixed Tool-Call Overhead Quality

- Question: Is the fixed overhead per implementation prompt 4 tool calls or less (2 protocol calls, 0-1 findings edit, card read)?
- Evidence: count non-task tool calls in each implementation prompt: `prompt-protocol.py start`, `prompt-protocol.py end`, read `__CARD_00-Rules.md`, optional `prompt-protocol.py end` guard-triggered findings-card edit
- Failure indicator: more than 4 fixed-overhead calls per prompt; redundant card reads or multiple protocol start/end pairs
- Improvement tip: Use exactly one `start` and one `end` call per prompt; read card 00 once; let `start` output carry findings titles instead of loading the findings card separately
- References: IPPSWFLW-NFR-01, PRMT-SC-03, PRMT-RB-03

### PRMT-QI-17: Sequence Overview Quality

- Question: Does the Sequence Overview let a reader decide, without opening the prompts, whether to run the file and whether it already ran?
- Evidence: `## Sequence Overview` before the first fence with the 10 list items in order; `Writes` matches the paths in the `end --paths` and `--commit-paths` values; Done check names a checkbox, file content, test command, or commit
- Failure indicator: field missing or empty instead of `none`; Done check needs judgement ("works correctly"); `Why it works` restates the Goal instead of naming a mechanism or evidence; `Writes` omits a path a prompt changes; `Expects` does not name the earlier collection files whose output the file reads
- Improvement tip: Write the overview after the prompts; derive `Writes` from the prompts' changed paths and the Done check from the last step's checkbox plus one output artifact
- References: PRMT-OV-01, PRMT-OV-02, PRMT-OV-03

### PRMT-QI-18: Collection Run-Wave Quality

- Question: Do the run-mode suffixes and commits of a collection allow the run waves to execute without collisions?
- Evidence: list collection files with suffixes; group into run waves (the first file or one `-Sequential` file, plus following `-Parallel` files); compare `Writes` within each run wave; scan `start`/`end` calls for `--commit-paths` and `--paths`
- Failure indicator: collection file after the first without suffix; first file with a suffix or without `Run mode: First` (PRMT-CL-04); last file `-Parallel`; overlapping `Writes` in one run wave; `-Parallel` file reads output of its own run wave; `end --paths` in a `-Parallel` file or in a non-last prompt; `-Sequential` file after a run wave with `-Parallel` files without `--commit-paths` in its first prompt; `--commit-paths` after a run wave without `-Parallel` files; two collection files share a working folder without a reason in `Assumes`; more than 20 implementation prompts in one work stream although independent streams exist
- Improvement tip: Give each file its own working folder; use `-Parallel` for independent work streams with disjoint `Writes`; let each `-Sequential` file collect the `-Parallel` files of the previous run wave at start (only if there are any) and commit its own `Writes` at end
- References: PRMT-CL-01, PRMT-CL-02, PRMT-CL-03, PRMT-CL-04

