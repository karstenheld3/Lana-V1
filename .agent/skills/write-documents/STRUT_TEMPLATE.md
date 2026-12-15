# STRUT Template

Template for creating STRUT plans (Structured Thinking notation) that can be embedded in any document.

**Source**: `docs/specs/SPEC_STRUT_STRUCTURED_THINKING.md [STRUT-SP01]`

## When to Use

STRUT plans go to:
- **`_STRUT_[TOPIC].md` in the working folder** when the user requests the STRUT (`/write-strut`, deliverable); **`_agentwork/__STRUT_[TOPIC].md`** when a workflow creates it (scaffolding, deleted by `/cleanup`)
- **IMPL documents** - Embedded in implementation plans
- **TASKS documents** - Embedded in task plans

NEVER embed STRUTs in tracking documents (PROGRESS.md, PROBLEMS.md, NOTES.md, FAILS.md). Tracking docs are session state, not agent operation artifacts.

## Core Rules

- Every phase, step, deliverable has unique ID: `P1`, `P1-S1`, `P1-D1`
- Steps use AGEN verbs: `[ ] P1-S1 [VERB](params)`. Verb list with meanings: @skills:promptsystem `PROMPTSYSTEM_AGENTIC_ENGLISH.md`
- Checkbox states: `[ ]` pending, `[x]` done, `[N]` done N times (retry count)
- **Objectives link to Deliverables**: `[ ] Goal ← P1-D1, P1-D2`
- Use box-drawing characters: `├─` `└─` `│` `└─>`
- IDs are unique within a STRUT plan (ephemeral, session-scoped)
- Verify STRUT plans via /verify workflow (Planning + Transition contexts)

## Phase Template

```
[ ] P1 [PHASE-NAME]: Description
├─ Objectives:
│   ├─ [ ] Goal 1 ← P1-D1, P1-D2
│   └─ [ ] Goal 2 ← P1-D3
├─ Strategy: Approach description (may include AWH estimate)
│   - Model: Claude Opus for analysis and implementation, Sonnet for fixes, Haiku for chores
│   - Sub-item if needed
├─ [ ] P1-S1 [VERB](params)
├─ [ ] P1-S2 [VERB](params)
├─ [ ] P1-S3 [VERB](params)
├─ Deliverables:
│   ├─ [ ] P1-D1: Outcome 1
│   └─ [ ] P1-D2: Outcome 2
└─> Transitions:
    - P1-D1, P1-D2 checked → [NEXT-PHASE]
    - Otherwise → P1-S2
```

## ID Formats

- **Phase ID**: `P1`, `P2`, `P3`...
- **Step ID**: `P1-S1`, `P1-S2`, `P2-S1`...
- **Deliverable ID**: `P1-D1`, `P1-D2`, `P2-D1`...

## Node Types

1. **Objectives** - Success criteria linked to Deliverables (`← P1-Dx`), checkboxes, no IDs
2. **Strategy** - Approach summary, may include AWH estimates and model hints
3. **Steps** - Actions using AGEN verbs (flat list with checkboxes and IDs)
4. **Deliverables** - Expected outputs (checkboxes with IDs)
5. **Transitions** - Flow control conditions at phase end

## Model Hints

Strategy sections may include model hints for auto model switching:

```
├─ Strategy: Analyze requirements, design solution
│   - Opus for analysis, Sonnet for implementation
```

**Source:** Model definitions and activity mappings are in `!NOTES.md` under the model switching section (Devin: `## Cascade Model Switching`).

Model hints are recommendations - agent decides based on actual task.

## Checkbox States

- `[ ]` - Not done (pending)
- `[x]` - Done (completed once)
- `[N]` - Done N times (e.g., `[2]` = executed twice, for loops/retries)

## Transition Targets

- `[PHASE-NAME]` - Next phase (e.g., `[DESIGN]`, `[IMPLEMENT]`)
- `[CONSULT]` - Escalate to [ACTOR]
- `[END]` - Plan complete

## Concurrent Blocks

Group steps that can run in parallel under a `Concurrent:` virtual step.

### Syntax

```
├─ [ ] P1-S1 [VERB](params)
├─ Concurrent: <strategy explaining why parallel>
│   ├─ [ ] P1-S2 [VERB](params)
│   ├─ [ ] P1-S3 [VERB](params)
│   └─ [ ] P1-S4 [VERB](params)
├─ [ ] P1-S5 [VERB](params)          ← implicit barrier, waits for S2-S4
```

### Rules

- `Concurrent: <strategy>` - Virtual step (no checkbox) describing parallel group
- Steps inside run concurrently
- First step after Concurrent block is implicit barrier (waits for all)
- Concurrent blocks can nest (discouraged beyond 1 level)

### Step Dependencies

Use `← Px-Sy` suffix for explicit dependencies within or after Concurrent blocks.

```
├─ Concurrent: Services layer
│   ├─ [ ] P1-S2 [IMPLEMENT](password hashing)
│   ├─ [ ] P1-S3 [IMPLEMENT](JWT tokens) ← P1-S2
│   └─ [ ] P1-S4 [IMPLEMENT](email service)
├─ [ ] P1-S5 [IMPLEMENT](login endpoint) ← P1-S2, P1-S3
```

**Dependency syntax:**
- `← P1-S2` - Wait only for S2 (starts when S2 completes)
- `← P1-S2, P1-S3` - Wait for S2 AND S3
- No arrow after Concurrent block = wait for ALL steps in block
- No arrow within Concurrent block = no dependencies (truly parallel)

### Example: Auth System with Mixed Dependencies

```
[ ] P1 [IMPLEMENT]: Build auth system
├─ [ ] P1-S1 [IMPLEMENT](User model)
├─ Concurrent: Independent services, build in parallel
│   ├─ [ ] P1-S2 [IMPLEMENT](password hashing)
│   ├─ [ ] P1-S3 [IMPLEMENT](JWT tokens) ← P1-S2
│   └─ [ ] P1-S4 [IMPLEMENT](email service)
├─ [ ] P1-S5 [IMPLEMENT](login endpoint) ← P1-S2, P1-S3
├─ [ ] P1-S6 [IMPLEMENT](register endpoint) ← P1-S4, P1-S5
├─ [ ] P1-S7 [TEST]
```

**Execution order:**
1. S1 runs first (sequential)
2. S2, S4 start concurrently (S3 waits for S2)
3. S3 starts when S2 completes
4. S5 starts when S2 AND S3 complete (S4 may still be running)
5. S6 starts when S4 AND S5 complete
6. S7 starts when S6 completes (default sequential)

## STRUTs for Multiple Prompt Sequences

When a STRUT is executed by more than one prompts file (a collection, `PROMPTS_RULES.md` PRMT-CL-01), these defaults apply unless [ACTOR] says otherwise:

1. **Isolation of phases, steps, and tasks**: each prompt sequence gets an isolated scope so sequences do not interfere with each other (PRMT-CL-02)
   - Own working folder: session subfolder `S[NN]_[Topic]/` per prompt sequence, `[NN]` = number of its prompts file
   - Own artifacts: outputs only inside the own working folder or in paths no other sequence writes
   - Own cards: findings and Fails card per sequence topic
   - Cross-sequence input only as read-only output of a finished sequence, named by path
2. **Parallel execution for larger work**: above 20 implementation prompts in total, cut phases into independent work streams (chains of prompts that read no output of each other) of max 10 implementation prompts each (PRMT-SC-04 default; [ACTOR] may set another limit) and place independent streams in one `Concurrent:` block
   - One prompt sequence per work stream; one STRUT step range per sequence
   - `Concurrent:` block = one run wave: first sequence `-Sequential` (no suffix if it is the first file of the collection, PRMT-CL-04), the others `-Parallel`
   - First step after the block (barrier) = next `-Sequential` sequence; it commits the `-Parallel` output (PRMT-CL-03)

Example (32 implementation prompts, 3 independent services):

```
[ ] P2 [IMPLEMENT]: Build services
├─ Strategy: 3 isolated work streams, max 10 implementation prompts each, run in parallel
├─ Concurrent: Services share no files; each sequence works in its own S## folder
│   ├─ [ ] P2-S1 [IMPLEMENT](auth service)       → _PROMPTS_02-Svc-Auth-Sequential.md, S02_SvcAuth/
│   ├─ [ ] P2-S2 [IMPLEMENT](billing service)    → _PROMPTS_03-Svc-Billing-Parallel.md, S03_SvcBilling/
│   └─ [ ] P2-S3 [IMPLEMENT](reporting service)  → _PROMPTS_04-Svc-Reports-Parallel.md, S04_SvcReports/
├─ [ ] P2-S4 [VERIFY](integration)               → _PROMPTS_05-Svc-Verify-Sequential.md, S05_SvcVerify/
├─ Deliverables:
│   └─ [ ] P2-D1: 3 services implemented and committed
└─> Transitions:
    - P2-D1 checked → [END]
```

## Example: Simple Hotfix

```
[ ] P1 [IMPLEMENT]: Fix and verify
├─ Objectives:
│   └─ [ ] Bug no longer reproduces ← P1-D2, P1-D3
├─ Strategy: Locate bug, apply minimal fix, test, commit
├─ [ ] P1-S1 [ANALYZE](stack trace)
├─ [ ] P1-S2 [IMPLEMENT](null check fix)
├─ [ ] P1-S3 [TEST]
├─ [ ] P1-S4 [FIX](if tests fail)
├─ [ ] P1-S5 [COMMIT]("fix: null check in getUserById")
├─ Deliverables:
│   ├─ [ ] P1-D1: Root cause identified
│   ├─ [ ] P1-D2: Fix implemented
│   ├─ [ ] P1-D3: Tests pass
│   └─ [ ] P1-D4: Committed
└─> Transitions:
    - P1-D1 - P1-D4 checked → [END]
    - Tests fail after 3 attempts → [CONSULT]
```

## Example: Multi-Phase Feature

```
[ ] P1 [EXPLORE]: Understand requirements
├─ Objectives:
│   ├─ [ ] Know what to build ← P1-D3
│   └─ [ ] Assess complexity ← P1-D1, P1-D2
├─ Strategy: Ready for design in 5min AWH
├─ [ ] P1-S1 [GATHER](requirements from ticket)
├─ [ ] P1-S2 [ANALYZE](existing code)
├─ [ ] P1-S3 [ASSESS](complexity)
├─ Deliverables:
│   ├─ [ ] P1-D1: Workflow = BUILD
│   ├─ [ ] P1-D2: Complexity determined
│   └─ [ ] P1-D3: Requirements list
└─> Transitions:
    - P1-D1 - P1-D3 checked → P2 [DESIGN]

[ ] P2 [DESIGN]: Plan implementation
├─ Objectives:
│   └─ [ ] SPEC, IMPL, TEST ready ← P2-D1, P2-D2, P2-D3
├─ Strategy: TBD based on P1 findings
├─ [ ] P2-S1 [WRITE-SPEC]
├─ [ ] P2-S2 [WRITE-IMPL-PLAN]
├─ [ ] P2-S3 [WRITE-TEST-PLAN]
├─ Deliverables:
│   ├─ [ ] P2-D1: SPEC created
│   ├─ [ ] P2-D2: IMPL plan created
│   └─ [ ] P2-D3: TEST plan created
└─> Transitions:
    - P2-D1 - P2-D3 checked → P3 [IMPLEMENT]
```

## Example: Research Task (Single Phase)

```
[ ] P1 [EXPLORE]: Research OAuth providers
├─ Objectives:
│   ├─ [ ] Understand OAuth landscape ← P1-D1, P1-D2, P1-D3
│   └─ [ ] Make recommendation ← P1-D4
├─ Strategy: Gather, research, define criteria, evaluate, recommend
├─ [ ] P1-S1 [GATHER](provider list)
├─ [ ] P1-S2 [RESEARCH](Auth0, Okta, Firebase)
├─ [ ] P1-S3 [DEFINE](criteria: price, docs, SDKs)
├─ [ ] P1-S4 [EVALUATE](each provider)
├─ [ ] P1-S5 [RECOMMEND](winner)
├─ Deliverables:
│   ├─ [ ] P1-D1: Providers identified
│   ├─ [ ] P1-D2: Criteria defined
│   └─ [ ] P1-D3: Recommendation made
└─> Transitions:
    - P1-D1 - P1-D3 checked → [END]
```

## Usage

**Creating:** Phase header → Objectives → Strategy → Steps → Deliverables → Transitions

**Executing:** Start at P1-S1, execute steps, check Deliverables, follow Transitions until `[END]`

**Resuming:** Find first unchecked Deliverable, read Strategy, continue

## Execution Rules

Summary in `promptsystem-core.md` section STRUT Execution. Full rules:

### Execution Algorithm

1. **Locate current position**: Find first unchecked step `[ ] Px-Sy`
2. **Execute step**: Perform the verb action with given parameters
3. **Update checkbox**: Mark `[x]` on success, increment `[N]` on retry
4. **Check deliverables**: After step completion, verify if any `Px-Dy` can be checked
5. **At phase boundary**: Run `/verify` to evaluate transition conditions
6. **Follow transition**: Go to next phase, `[CONSULT]`, or `[END]`

### Verification Gates

- **Planning time**: Run `/verify` after creating STRUT plans to validate structure
- **Phase transitions**: deliverables that are facts (files exist, tests green, guard lines `OK.`) pass on checkboxes plus guard lines; run `/verify` before a transition after a phase with judgement output

### Resuming Interrupted Plans

1. Read PROGRESS.md or document containing STRUT plan
2. Find first unchecked deliverable `[ ] Px-Dy`
3. Identify which steps feed that deliverable
4. Continue from first unchecked step

## Embedding in Documents

When inserting STRUT into documents:
1. Add under a section heading (e.g., `## Plan`, `## Phase Plan`)
2. Maintain existing document structure
3. STRUT IDs are local to the plan (not TDID system)
