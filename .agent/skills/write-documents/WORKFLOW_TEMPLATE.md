# Workflow Template

Template for writing workflows with MNF, context branching, and verification.

## Workflow Structure

```markdown
---
description: [Brief description of what the verb does]
auto_execution_mode: 1
---

# [Verb Name] Workflow

[Brief description in plain English - no AGEN verb references]

**Goal**: [What this workflow produces - the expected outcome]

**Why**: [Problem this workflow solves - why it exists]

## Scope

[What this workflow does NOT do]

## Trigger

- `/[name]` - [default invocation]
- `/[name] [arg]` - [invocation with argument]

## Required Skills

- @skills:[name] for [what it provides]

## MUST-NOT-FORGET

- [Critical item 1]
- [Critical item 2]

## Mandatory Re-read

- `[FILE]` - [purpose and step number]

## Parameters

- `[PARAM]` - [source], else [default]

## Modes

- [condition] → [Mode X] (default)
- [condition] → [Mode Y]

## GLOBAL-RULES

Apply to ALL modes before any mode-specific steps.

1. [Universal rule]

## Mode X: [Name]

1. [Step]
2. runner -Script [skill script] -Expected [s] -LogFolder [W]/_agentwork [script args]
3. Read `GUARD` lines; any FAIL → On Guard Failure
4. Judgement: [input] → [output] per `[RULE_FILE]` `[RULE_ID]`
5. Report

# CONTEXT-SPECIFIC

## [Object Type A]

- Detect: [fact]
- Read: [file]
- Check: [rule ID]

## Other

- Detect: no earlier entry matched
- Read: [default file]
- Check: [default rule ID]

## On Guard Failure

- `[guard_name]` FAIL → [retry once | fallback to [MODE] | stop and report]
- `exit=2` → run `--help`, correct arguments, retry once; second exit 2 → stop and report

## Quality Gate

For judgement output only (WF-ST-04):

- [ ] [Check 1]
- [ ] [Check 2]
- [ ] Run `/verify`

## Report

- Deliverables: [path]
- Guards: [N] PASS, [N] FAIL
- Next step: [action]
```

## Optional Sections

Include based on workflow complexity:

- **Scope** - Always
- **Trigger** - Always
- **Required Skills** - Workflow uses skills
- **MUST-NOT-FORGET** - Always (even 2-3 items)
- **Mandatory Re-read** - Modifies docs/code, makes decisions
- **Parameters** - Any placeholder
- **Modes** - More than one procedure
- **GLOBAL-RULES** - Has universal rules across modes
- **Mode sections** - One per mode
- **CONTEXT-SPECIFIC** - Behavior varies by object type
- **On Guard Failure** - Script-backed workflow
- **Quality Gate** - Judgement output only
- **Report** - Always

## Complexity Tiers

**Tier 1: Simple** (30-50 lines)
- Header (desc, goal, why), Scope, Trigger, MNF, Steps, Report

**Tier 2: Standard** (50-100 lines)
- Header, Scope, Trigger, MNF, Parameters, GLOBAL-RULES, Mode, Report

**Tier 3: Complex** (100-300 lines)
- All sections as needed, including script-backed Mode sections and On Guard Failure

## Anti-Patterns

- Duplicate content from skills (reference instead)
- AGEN verbs in descriptions
- Hardcoded paths (use placeholders like `[WORKSPACE_FOLDER]`)
- Skip MNF, Scope or Report sections
- Omit Goal/Why in header
- "No Context Match" fallback or question to the user
- Multiple runner calls per phase

## Examples

- `/fail`, `/learn` - Tier 1 (simple)
- `/write-info`, `/improve` - Tier 2 (standard)
- `/verify`, `/implement`, `/transcribe` - Tier 3 (complex)
