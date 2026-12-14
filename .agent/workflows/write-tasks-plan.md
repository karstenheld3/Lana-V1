---
description: Create tasks plan document from IMPL/TEST
auto_execution_mode: 3
---

# Write Tasks Plan Workflow

Create partitioned task documents from IMPL plans.

## Required Skills

- @skills:write-documents for TASKS template and document structure, `TASKS_GUIDES.md` for HWH (Human Work Hours) estimation and model-aware task sizing
- @skills:llm-tools `MODEL_INVENTORY.md` for model data

## MUST-NOT-FORGET

- Final message starts with `Deliverables`: clickable workspace-relative paths (backticked, forward slashes) of main output files + short purpose (`agent-behavior.md` Deliverables first)
- **NEVER modify tracking documents** (PROGRESS.md, PROBLEMS.md, NOTES.md, FAILS.md). Write-* workflows create NEW files only. Tracking docs are session state, not agent operation artifacts.
- Pre-Write Privacy Gate (`file-and-data-conventions.md`): General-purpose documents → all content generic. ILLUSTRATIVE content in any file → examples generic. Assess context BEFORE writing.

## Prerequisites

- IMPL plan exists (`_IMPL_[TOPIC].md`)
- Optionally: TEST plan exists (`_TEST_[TOPIC].md`)

## Steps

1. **Partition IMPL into tasks**
   - Split IMPL steps into discrete, independently executable tasks
   - Apply STRATEGY if specified
   - Estimate and size every task per `TASKS_GUIDES.md` Sections 1-3

2. **Create Tasks Plan File**
   - Create `TASKS_[TOPIC].md` in session folder
   - Header block with Doc ID, Goal, Source documents

3. **Write Task Sections**
   - Group tasks by phase or component
   - Include dependencies between tasks
   - Mark parallel vs sequential tasks

4. **Add Verification Criteria**
   - Each task references test cases from TEST plan
   - Or defines temporary verification method

5. **Update PROGRESS.md**
   - Copy task list to "To Do" section
   - Link to TASKS document for details

## Document Structure

```markdown
# TASKS: [TOPIC] Tasks Plan

**Doc ID (TDID)**: [TOPIC]-TK01
**Feature**: [FEATURE_SLUG]
**Goal**: Partitioned tasks for [TOPIC] implementation
**Source**: `IMPL_[TOPIC].md [TOPIC-IP01]`, `TEST_[TOPIC].md [TOPIC-TP01]`
**Strategy**: PARTITION-[STRATEGY]

## Task Overview

- Total tasks: N
- Estimated total: X HWH
- Parallelizable: M tasks

## Task 1 - Baseline (MANDATORY)

Run before starting any implementation:
- [ ] Run existing tests, record pass/fail baseline
- [ ] Note pre-existing failures (not caused by this feature)

## Tasks

### Phase/Component Name

- [ ] **[TOPIC]-TK-001** - Description
  - Files: [files affected]
  - Done when: [specific completion criteria]
  - Verify: [commands to run]
  - Guardrails: [must not change X]
  - Depends: none
  - Parallel: [P] or blank
  - Est: 0.5 HWH

- [ ] **[TOPIC]-TK-002** - Description
  - Files: [files affected]
  - Done when: [specific completion criteria]
  - Verify: [commands to run]
  - Depends: TK-001
  - Est: 0.25 HWH

## Task N - Final Verification (MANDATORY)

Run after all tasks complete:
- [ ] Compare test results to Task 1 baseline
- [ ] New failures = regressions (must fix)
- [ ] Run /verify workflow
- [ ] Update PROGRESS.md - mark complete

## Dependency Graph

TK-001 ─> TK-003
TK-002 ─> TK-003
TK-003 ─> TK-004

## Document History

**[YYYY-MM-DD HH:MM]**
- Initial tasks plan created from IMPL/TEST
```
