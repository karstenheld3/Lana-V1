# Workflow Writing Guide

Strategic guide for creating well-structured IPPS workflows. Read BEFORE writing a workflow.

## 1. Determine Workflow Purpose

Before writing, answer:

1. What single task type does this workflow handle? (one sentence)
2. What document types or modes does it branch on?
3. Which GRUC file type does it consume? (RULES+TEMPLATE, GUIDES, CHECKS PD, or CHECKS QI)
4. What adjacent workflows already exist? (check for overlap)
5. What is the main path (default mode), what is its reasoning score and tool-call count, and what treatment does the threshold call for? (WF-EX-02)

If the workflow overlaps with an existing one, merge or split - do not create partial duplicates.

## 2. Design Mode Branching and Context Branching

Mode Branching separates independent procedures; Context Branching separates object types inside one procedure.

Decision steps:

1. List independent procedures → Modes with one default (WF-ST-01)
2. List object types inside one procedure → CONTEXT-SPECIFIC entries with Detect, Read, Check; last entry is `Other` (WF-BR-02)
3. If two contexts share 80%+ of rules, merge them with a conditional

## 3. Write Required Sections

Write sections in this order (IPPSWFLW-SP01 Section 4.1):

1. **Frontmatter**: `description` field, optional `auto_execution_mode`
2. **Goal and Why**: One line each, after title
3. **Scope**: One line, what workflow does NOT do
4. **Trigger**: Invocation patterns
5. **Required Skills**: List skills the workflow uses (`@skills:name` format)
6. **MUST-NOT-FORGET**: 3-10 items, ordered by impact, simple list
7. **Mandatory Re-read**: Only files whose content a main-path step uses (WF-ST-10)
8. **Parameters**: Every placeholder with source and default, precedence stated once (WF-ST-08)
9. **Modes or Steps**: Modes for independent procedures, `## Steps` for a single procedure (WF-ST-01)
10. **GLOBAL-RULES**: Universal rules for all contexts, numbered
11. **Mode sections**: One numbered sequence per mode from start to Report
12. **CONTEXT-SPECIFIC**: H1 section, H2 per object type with Detect/Read/Check, `Other` default (WF-BR-02)
13. **On Guard Failure**: One line per guard with action from the closed set (WF-EX-04)
14. **Quality Gate**: Checkbox format with Pass/Fail actions; only for judgement output (WF-ST-04)
15. **Report**: Deliverables, guard summary, next step (WF-EX-05)

Reference: `WORKFLOW_RULES.md` (WF-* IDs) for all rules with BAD/GOOD examples.

## 4. Design GRUC Consumption

Each workflow consumes exactly one GRUC file type. Exception: `/verify` consumes both RULES and TEMPLATE (both are structural verification files). Determine which:

- **RULES + TEMPLATE** (`*_RULES.md` and `*_TEMPLATE.md`): Workflow checks output against structural standards and template adherence. Consumer: `/verify`
- **GUIDES** (`*_GUIDES.md`): Workflow reviews strategic approach and finds gaps. Consumer: `/critique`
- **CHECKS PD** (`*_CHECKS.md` PD items): Workflow audits process discipline after execution. Consumer: `/drift-detect`
- **CHECKS QI** (`*_CHECKS.md` QI items): Workflow applies quality improvements. Consumer: `/improve`

Rules for GRUC consumption:

1. Read only the designated GRUC file type - never read multiple types (exception: `/verify` reads RULES and TEMPLATE)
2. Never copy content from GRUC files - reference by file + rule ID
3. CHECKS files must not be referenced in steps the working agent executes
4. Discover GRUC files by scanning the skill folder in Required Skills

Reference: `GRUC-IG-01`, `IPPSSKLS-IG-01`, `IPPSWFLW-FR-23`, `IPPSWFLW-FR-24`, `IPPSWFLW-FR-25`, `IPPSWFLW-FR-26`

## 5. Write Phases and Steps

### 5.1 Phase Structure

Each phase has:
- Clear input (what it receives from previous phase)
- Numbered steps (actionable, concise)
- Clear output (what it produces for next phase)
- Gate check at end (checkbox format, Pass/Fail actions)

### 5.2 Step Writing

- Numbered, starting at 1 within each phase
- Actionable: "Read SKILL.md" not "The SKILL.md should be read"
- Concise: one action per step, no multi-step steps
- Reference rules by ID: "Apply WF-ST-01" not "follow the structure rules"

### 5.3 Enumeration Rules

- Phases start at 1, no gaps (no Phase 0)
- Sub-numbering numeric only: `1.1`, `1.2` (not `1a`, `1b`)
- Same for Steps, Stages, Parts

Reference: `WORKFLOW_RULES.md` WF-ST-07

## 6. Write Gate Checks and Quality Gate

### 6.1 Phase Gate Checks

At each phase transition:

```
## Gate Check: [FROM]→[TO]

- [ ] All steps from Phase N completed
- [ ] Output matches expected format
- [ ] No errors recorded

Pass: Proceed to Phase N+1 | Fail: Continue Phase N
```

### 6.2 Final Quality Gate

Before workflow completion, only for judgement output (WF-ST-04):

```
## Quality Gate

- [ ] All phases completed
- [ ] Output produced in correct location
- [ ] Stuck detection not triggered
- [ ] `/verify` passed
```

## 7. Write Autonomous Execution Rules

### 7.1 Confirmation Gates

Only request confirmation before deleting or overwriting content that is lost for good - neither committed in git nor named rebuildable or scaffolding (`.tmp_` prefix, `__` prefix, `_agentwork/` folder) - and before sending external messages (emails, posts) (FR-22).

For ambiguous cases, take the default with its one exception condition and state the interpretation once before Step 1.

Do NOT pause for:
- Creating new files
- Extracting data
- Reading context
- Populating templates
- Setting defaults

### 7.2 Stuck Detection

Define threshold and actions:

```
## Stuck Detection

If 3 consecutive attempts fail:
1. Add a PROBLEMS.md entry with the failing step and last error
2. Default: stop and report
3. Exception: independent items remain → defer this item and continue with the next
```

Failure actions for guards: retry once, fallback to [MODE], stop and report; second failure of a retry → stop and report; same guard failing in 3 runs → stop and report plus a PROBLEMS.md entry (WF-EX-04).

### 7.3 Output Format

Show expected output structure inline:

```
## Output

`Executed: [item] | Result: OK/FAIL | Remaining: [N]`
```

## 8. GRUC File Set for Workflows

Workflows do not have their own GRUC files. Workflows consume GRUC files from skills. However, the `write-documents` skill provides:

- `WORKFLOW_RULES.md` - Rules for workflow document structure (consumed by `/verify`)
- `WORKFLOW_GUIDES.md` (this file) - Strategic guidance for writing workflows (consumed by `/critique`)
- `WORKFLOW_CHECKS.md` - Process discipline and quality checks for workflow creation (consumed by `/drift-detect` and `/improve`)
- `WORKFLOW_TEMPLATE.md` - Optional skeleton structure for new workflow documents (consumed by `/verify` alongside `WORKFLOW_RULES.md`)

When writing a new workflow, the agent reads this GUIDE before starting. After completion, `/verify` checks the workflow against `WORKFLOW_RULES.md` and `WORKFLOW_TEMPLATE.md` (if it exists), `/critique` reviews the approach against this GUIDE, and `/drift-detect` audits the process against `WORKFLOW_CHECKS.md` PD items.

If the workflow has a template, `/verify` checks instantiated workflows against both `WORKFLOW_RULES.md` and `WORKFLOW_TEMPLATE.md`.

## 9. Review Checklist

Before publishing:

- [ ] Frontmatter has `description` field
- [ ] Goal and Why present after title
- [ ] MUST-NOT-FORGET section (3-10 items, simple list)
- [ ] Parameters with sources and defaults (WF-ST-08)
- [ ] Modes or Steps (WF-ST-01)
- [ ] `Judgement:` labels for model work (WF-ST-09)
- [ ] On Guard Failure for script-backed workflows (WF-EX-04)
- [ ] Quality Gate only for judgement output (WF-ST-04)
- [ ] Score and tool-call count recorded in the review output (WF-EX-02)
- [ ] Scope boundary (one line, what workflow does NOT do)
- [ ] Workflow consumes exactly one GRUC file type (exception: `/verify` reads RULES + TEMPLATE per `GRUC-IG-01`)
- [ ] No content replication from GRUC files
- [ ] References use `/name` for workflows, `@skills:name` for skills
- [ ] No hardcoded paths (uses standard placeholders)
- [ ] Acronyms expanded on first use
- [ ] Gate checks use checkbox format with Pass/Fail
- [ ] Trigger section with invocation patterns
