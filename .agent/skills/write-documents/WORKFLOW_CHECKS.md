# Workflow Writing Checks

Process discipline and quality improvement checks for workflow creation. Consumed by `/drift-detect` (PD items) and `/improve` (QI items). Working agent must NOT read this file during workflow creation.

**Evidence sources:** conversation logs, git history, file timestamps, workflow file content, cross-references to other workflows

## Process Discipline (PD)

PD items verify the agent followed the correct process during workflow creation. Each item: action + evidence + failure indicator.

### WF-PD-01: Required Sections Present

- Action: Agent included all required sections per IPPSWFLW-SP01 Section 4.1 (frontmatter, Goal, Why, Scope, Trigger, Required Skills, MNF, Mandatory Re-read, Parameters, Modes or Steps, GLOBAL-RULES, mode sections, CONTEXT-SPECIFIC, On Guard Failure, Quality Gate, Report)
- Evidence: Each section heading present in workflow file
- Failure indicator: Missing section (e.g., no Parameters, no Report, no Scope boundary)
- References: IPPSWFLW-FR-01 through IPPSWFLW-FR-15

### WF-PD-02: Mode Branching and Context Branching Implemented

- Action: Agent separated independent procedures (Modes) from object types inside one procedure (CONTEXT-SPECIFIC entries)
- Evidence: `Modes` list with one default exists, or `## Steps` for a single procedure; CONTEXT-SPECIFIC entries have Detect, Read, Check lines
- Failure indicator: "jump to", "return here", or steps inside a CONTEXT-SPECIFIC entry
- References: IPPSWFLW-FR-08, WF-ST-01, WF-BR-01

### WF-PD-03: Default Fallback Present

- Action: Agent defined a default for every branch with at most one exception condition
- Evidence: `Default:` lines in Modes and `Other` context under CONTEXT-SPECIFIC
- Failure indicator: A question to the user or a "No Context Match" section
- References: IPPSWFLW-FR-09, WF-BR-02

### WF-PD-04: Single GRUC Type Consumed

- Action: Agent designed workflow to consume exactly one GRUC file type
- Evidence: Workflow references only one GRUC pattern (e.g., only `*_RULES.md` for `/verify`)
- Failure indicator: Workflow references both RULES and CHECKS, or both GUIDES and RULES
- References: IPPSWFLW-FR-23, IPPSWFLW-DD-01

### WF-PD-05: No Content Replication from GRUC Files

- Action: Agent did not copy rule descriptions or examples from GRUC files into the workflow
- Evidence: Workflow references GRUC files by filename and rule ID, not by copying content
- Failure indicator: Workflow contains a rule definition that also exists in a RULES file
- References: IPPSWFLW-FR-24, WF-RF-05

### WF-PD-06: CHECKS Not Referenced in Agent Steps

- Action: Agent did not reference `*_CHECKS.md` files in steps the working agent executes
- Evidence: CHECKS files referenced only in `/drift-detect` or `/improve` workflow contexts
- Failure indicator: A workflow step says "read SKILL_CHECKS.md" during execution
- References: IPPSWFLW-FR-26, IPPSSKLS-IG-02

### WF-PD-07: Phase and Step Enumeration Correct

- Action: Phases and steps start at 1 with no gaps, sub-numbering is numeric only
- Evidence: Phase/step numbers are sequential: 1, 2, 3 (not 0, 2, 4)
- Failure indicator: Phase 0 used for pre-flight, or alphabetic sub-numbering (1a, 1b)
- References: IPPSWFLW-FR-10, WF-ST-07

### WF-PD-08: References Use Correct Format

- Action: Workflow references use inline code `/name`, skill references use `@skills:` format
- Evidence: No bare names like "verify workflow" or "write-documents skill"
- Failure indicator: Workflow says "run the verify workflow" instead of "run `/verify`"
- References: IPPSWFLW-FR-31, IPPSWFLW-FR-32, WF-RF-01, WF-RF-02

### WF-PD-09: No Hardcoded Paths

- Action: Agent used standard placeholders instead of hardcoded paths
- Evidence: Paths use `[SESSION_FOLDER]`, `[AGENT_FOLDER]`, etc.
- Failure indicator: Workflow contains `E:\Dev\IPPS\...` or `/home/user/...`
- References: IPPSWFLW-FR-33, WF-RF-03

### WF-PD-10: Acronyms Expanded on First Use

- Action: Agent wrote out acronyms on first usage in the workflow
- Evidence: First occurrence of each acronym has full form
- Failure indicator: "Check MNF items" without "MUST-NOT-FORGET (MNF)" on first use
- References: IPPSWFLW-FR-33, WF-CT-02

### WF-PD-11: Gate Checks Use Checkbox Format

- Action: Phase transitions use checkbox format with Pass/Fail actions
- Evidence: Gate Check sections have `- [ ]` items and "Pass: ... | Fail: ..." line
- Failure indicator: Gate check is prose ("Before moving on, ensure all steps are done")
- References: IPPSWFLW-FR-12, WF-BR-03

### WF-PD-12: Trigger Section Present

- Action: Agent included Trigger section with invocation patterns
- Evidence: Trigger section lists `/name [args]` patterns
- Failure indicator: No Trigger section, or section says "when user wants to..." instead of listing patterns
- References: IPPSWFLW-FR-04, WF-BR-04

### WF-PD-13: Score and Tool-Call Count Recorded

- Action: Agent recorded the main path, reasoning score and tool-call count in the review output
- Evidence: `/verify`, `/critique`, `/improve` or `/drift-detect` output names main path, score and TC
- Failure indicator: Score or TC appears in the workflow file instead of the review output, or missing after a rewrite
- References: IPPSWFLW-FR-16, WF-EX-02

### WF-PD-14: On Guard Failure Present

- Action: Script-backed workflow lists every guard with one failure action plus the exit-code-2 line
- Evidence: `## On Guard Failure` has one line per guard and an `exit=2` line
- Failure indicator: Missing guard, missing action, or prose description instead of the closed action set
- References: IPPSWFLW-FR-13, WF-EX-04

### WF-PD-15: Judgement Steps Labeled

- Action: Model-work steps start with `Judgement:` and name input, output and instruction file
- Evidence: Step text begins with `Judgement:` followed by the file and rule ID
- Failure indicator: Model work hidden inside a generic step like "Review and fix issues"
- References: IPPSWFLW-FR-11, WF-ST-09

## Quality Improvement (QI)

QI items are judgment-based improvement tips. Not binary pass/fail. Each item: quality question + improvement tip.

### WF-QI-01: Scope Boundary Clarity

- Question: Is the scope boundary one line that clearly separates this workflow from adjacent ones?
- Improvement tip: If the scope line is vague ("finds issues"), make it specific ("Logic flaws only. Use `/verify` for conventions."). The scope boundary must prevent overlap.

### WF-QI-02: MNF Item Impact

- Question: Are MUST-NOT-FORGET items the highest-impact mistakes for this workflow, not just generic best practices?
- Improvement tip: Remove items that apply to all workflows ("read the rules"). Keep items specific to this workflow's failure modes ("never modify original document" for `/fact-check`).

### WF-QI-03: Mode and Context Branching

- Question: Are independent procedures separated into Modes and object types separated into CONTEXT-SPECIFIC entries?
- Improvement tip: A Mode is a full procedure; a context entry holds only Detect, Read, Check. If contexts carry steps or routes jump in and out, restructure.

### WF-QI-04: Phase Flow Clarity

- Question: Do phases flow logically with clear inputs and outputs per phase?
- Improvement tip: Each phase should state what it receives and what it produces. If a phase has no clear output, it is probably doing too little or too much.

### WF-QI-05: Quality Gate Completeness

- Question: Does the Quality Gate catch the most common failure modes for this workflow?
- Improvement tip: Review past FAILS.md entries for this workflow type. Add gate items for each recurring failure. Remove gate items that have never caught a real issue.

### WF-QI-06: Autonomous Execution Balance

- Question: Does the workflow pause only before content lost for good or external messages?
- Improvement tip: Remove confirmation gates for creating files, extracting data, reading context, populating templates and setting defaults. Keep confirmation only for deleting or overwriting uncommitted, non-rebuildable content and for sending external messages (FR-22).

### WF-QI-07: Output Format Specificity

- Question: Is the output format specific enough that the agent knows exactly what to produce?
- Improvement tip: Show a concrete example of the output structure. If the format is "list of findings", show one finding inline. Vague format leads to inconsistent output.

### WF-QI-08: Cross-Workflow Overlap

- Question: Does this workflow overlap with any adjacent workflow?
- Improvement tip: Check if another workflow already performs any of the steps. If so, remove the overlap and reference the other workflow instead. Each step should belong to exactly one workflow.

### WF-QI-09: Treatment Matches Score

- Question: Does the chosen treatment (none / runbook / script) match the reasoning score and tool-call count?
- Improvement tip: At 8+ points or a recurring 3-point step, a script should take the deterministic work after a passed net check (FR-16, FR-17).

### WF-QI-10: Independent Guard Sources

- Question: Does every count/size/state guard compare the measured value with an independent source?
- Improvement tip: Expected values must come from a different source than the measured value; existence guards check the filesystem directly (IPPSWFLW-IG-02).

### WF-QI-11: One Script Call per Phase

- Question: Does the workflow call a script at most once per phase?
- Improvement tip: Split multiple calls into separate phases or extend the script with a new subcommand; one runner call per phase keeps TC low (FR-17, WF-EX-03).
