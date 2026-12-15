# Prompts Example 01: Self-Contained Sequence

Demonstrates a 3-prompt self-contained sequence for a generic API module setup task.

## Context

This example shows how to write a prompt sequence where each prompt is self-contained: it carries its own context-loading directive, treats earlier conversation as compacted, and names its dependencies by file path. The sequence is anchored by a STRUT planning document and uses context cards for shared state.

The task: create a generic REST API module with user endpoints. Three prompts cover analysis, implementation, and testing. The sequence stays within 10 implementation prompts per file (PRMT-SC-04) and uses `effort: high` in frontmatter, so fewer prompts are needed.

## Card 00 Example

`````markdown
# __CARD_00-Rules.md for SetupApiModule

## Standing constraints

- Findings card: `__CARD_SetupApi-Findings.md`
- Fails card: `__CARD_SetupApi-Fails.md`
- Robustness card: `__CARD_SetupApi-Robustness.md`
- All file operations stay within the declared working folder unless an absolute path outside it is named in the prompt
- Re-running a prompt must not corrupt state or waste cost: `prompt-protocol.py start` stops a done step; valid existing outputs are skipped
- Hang safety: commands per `agent-behavior.md` Terminal Hang Prevention (supervised runner); expected runtimes and banned commands per `_agentwork/__CARD_SetupApi-Robustness.md`
- Runtime check: before each command state expected seconds, check the "Never again" list in `_agentwork/__CARD_SetupApi-Fails.md`, read `ALIVE` lines, end only on a hang verdict

## 3. Start-of-prompt protocol

1. Run `prompt-protocol.py start --session [SESSION_FOLDER] --working [WORKING_FOLDER] --step [STEP] --prompt-file [FILE] --card __CARD_SetupApi-Findings.md --prior [prior paths]`
2. Read `__CARD_00-Rules.md` section "Standing constraints" and the cards the prompt names
3. Read `DATA:` findings and `never_again` lines from the `start` output
4. This prompt has execution authority (PRMT-EX-03). Do not ask for confirmation before executing. Execute within the Constraints section boundaries.

## 4. End-of-prompt protocol

1. File glitches and findings in `__CARD_SetupApi-Findings.md`
2. Run `prompt-protocol.py end --session [SESSION_FOLDER] --working [WORKING_FOLDER] --step [STEP] --prompt-file [FILE] --paths [changed paths]`
3. Read `DATA:` unrelated_changes from the `end` output
`````

## Document

`````markdown
---
intended_model: claude-sonnet-5
context_window_size: 1M
effort: high
prompt_system: IPPS
---

## Sequence Overview

- **Why**: The project has no user API; clients cannot create or read users
- **Goal**: `src/modules/users/` serves the 5 user endpoints; `tests/modules/users.test.ts` passes
- **Why it works**: The design file fixes schemas before code; prompt 2 copies the patterns of `src/modules/`; prompt 3 tests every endpoint
- **Expects**: `__STRUT_SetupApiModule.md` exists with steps P1-S1, P2-S1, P3-S1 open
- **Needs**: `src/modules/` patterns, `npx tsc`, `npx jest`, `intended_model` claude-sonnet-5, about $5.40
- **Assumes**: The existing test framework in `tests/` runs module tests without extra setup (prompt 3 fails otherwise)
- **Writes**: `_INFO_ApiDesign.md`, `src/modules/users/routes.ts`, `src/modules/users/validator.ts`, `tests/modules/users.test.ts`
- **Done check**: `__STRUT_SetupApiModule.md` step P3-S1 is `[x]` and `tests/modules/users.test.ts` exists
- **Collection**: none
- **Run mode**: Single

<!-- Planning document: __STRUT_SetupApiModule.md, phases P1-P3
Budget (PROMPTS_GUIDES.md Section 1g): model row claude-sonnet-5, generation G08, effort high, effective rung G08, explicitness outcome, Items 6, task 1.5 HWH (Human Work Hours) (P1 0.5, P2 0.5, P3 0.5), 3 implementation prompts, estimated cost $5.40
Each prompt implements one phase of the STRUT plan.
Read the STRUT plan and __CARD_00-Rules.md before starting each prompt. -->

## Prompt 1 - Analyze API requirements

<!-- P1 [ANALYZE]: Read requirements and design the API module structure -->

```
01-ApiMod-Setup [ 01 / 03 ] - Analyze API requirements

Session: `E:\Dev\ProjectX\_2026-10-18_ApiSetup`
Working folder: `E:\Dev\ProjectX\_2026-10-18_ApiSetup`

Read `__CARD_00-Rules.md` and `__STRUT_SetupApiModule.md` step P1-S1. Treat earlier conversation as compacted. Step P1-S1.
Planning document: `__STRUT_SetupApiModule.md`, step P1-S1.

Analyze the requirements for a generic REST API module with user endpoints (GET /users, POST /users, GET /users/:id, PUT /users/:id, DELETE /users/:id). Write the API design to `_INFO_ApiDesign.md` including: endpoint list, request/response schemas, error codes, and data model.

Constraints:
- Do not write any implementation code in this step
- Do not modify existing project configuration files
- Execute without asking for confirmation
- Standing constraints: `__CARD_00-Rules.md` section "Standing constraints"

Verify: `_INFO_ApiDesign.md` exists with sections for endpoints, schemas, error codes, and data model.

Start: Run `prompt-protocol.py start --session E:\Dev\ProjectX\_2026-10-18_ApiSetup --working E:\Dev\ProjectX\_2026-10-18_ApiSetup --step P1-S1 --prompt-file _PROMPTS_01-ApiMod-Setup.md --card __CARD_SetupApi-Findings.md`

End: Run `prompt-protocol.py end --session E:\Dev\ProjectX\_2026-10-18_ApiSetup --working E:\Dev\ProjectX\_2026-10-18_ApiSetup --step P1-S1 --prompt-file _PROMPTS_01-ApiMod-Setup.md --paths _INFO_ApiDesign.md`
```

---

## Prompt 2 - Implement API module

<!-- P2 [IMPLEMENT]: Create the API module based on the design from P1 -->

```
01-ApiMod-Setup [ 02 / 03 ] - Implement API module

Session: `E:\Dev\ProjectX\_2026-10-18_ApiSetup`
Working folder: `E:\Dev\ProjectX\_2026-10-18_ApiSetup`

Read `__CARD_00-Rules.md`, `__STRUT_SetupApiModule.md` step P2-S1, and `_INFO_ApiDesign.md` section 1. Treat earlier conversation as compacted. Step P2-S1.
Planning document: `__STRUT_SetupApiModule.md`, step P2-S1.

Implement the REST API module in `src/modules/users/` based on the design in `_INFO_ApiDesign.md` section 1. Create the route handlers, validation middleware, and error handling. Write the implementation to `src/modules/users/routes.ts` and `src/modules/users/validator.ts`.

Constraints:
- Do not modify files outside `src/modules/users/`
- Do not add new npm dependencies
- Follow the existing project patterns in `src/modules/`
- Execute without asking for confirmation
- Standing constraints: `__CARD_00-Rules.md` section "Standing constraints"

Verify: `src/modules/users/routes.ts` and `src/modules/users/validator.ts` exist. Run `npx tsc --noEmit`. No type errors.

Start: Run `prompt-protocol.py start --session E:\Dev\ProjectX\_2026-10-18_ApiSetup --working E:\Dev\ProjectX\_2026-10-18_ApiSetup --step P2-S1 --prompt-file _PROMPTS_01-ApiMod-Setup.md --card __CARD_SetupApi-Findings.md --prior _INFO_ApiDesign.md`

End: Run `prompt-protocol.py end --session E:\Dev\ProjectX\_2026-10-18_ApiSetup --working E:\Dev\ProjectX\_2026-10-18_ApiSetup --step P2-S1 --prompt-file _PROMPTS_01-ApiMod-Setup.md --paths src/modules/users/routes.ts --paths src/modules/users/validator.ts`
```

---

## Prompt 3 - Write and run tests

<!-- P3 [TEST]: Write integration tests for the API module and run them -->

```
01-ApiMod-Setup [ 03 / 03 ] - Write and run tests

Session: `E:\Dev\ProjectX\_2026-10-18_ApiSetup`
Working folder: `E:\Dev\ProjectX\_2026-10-18_ApiSetup`

Read `__CARD_00-Rules.md`, `__STRUT_SetupApiModule.md` step P3-S1, `_INFO_ApiDesign.md` section 2, and `src/modules/users/routes.ts`. Treat earlier conversation as compacted. Step P3-S1.
Planning document: `__STRUT_SetupApiModule.md`, step P3-S1.

Write integration tests for the user API endpoints in `tests/modules/users.test.ts`. Cover: valid request for each endpoint, invalid input validation, not found cases, and error response format. Run the test suite after writing.

Constraints:
- Do not modify the implementation files in `src/modules/users/`
- Do not modify existing test files
- Use the existing test framework and patterns in `tests/`
- Execute without asking for confirmation
- Standing constraints: `__CARD_00-Rules.md` section "Standing constraints"

Verify: Run `npx jest tests/modules/users.test.ts`. All tests pass. Test file covers all 5 endpoints with success and error cases.

Start: Run `prompt-protocol.py start --session E:\Dev\ProjectX\_2026-10-18_ApiSetup --working E:\Dev\ProjectX\_2026-10-18_ApiSetup --step P3-S1 --prompt-file _PROMPTS_01-ApiMod-Setup.md --card __CARD_SetupApi-Findings.md --prior src/modules/users/routes.ts --prior src/modules/users/validator.ts`

End: Run `prompt-protocol.py end --session E:\Dev\ProjectX\_2026-10-18_ApiSetup --working E:\Dev\ProjectX\_2026-10-18_ApiSetup --step P3-S1 --prompt-file _PROMPTS_01-ApiMod-Setup.md --paths tests/modules/users.test.ts`
```
`````

## Key Decisions

- **3 prompts at high effort instead of 6 at low effort**: The effort level in frontmatter is `high`, so each prompt can handle a broader scope. Analysis, implementation, and testing each fit one prompt at this effort level. At low effort, each would need 2 prompts (PRMT-SC-05).
- **STRUT planning document as anchor**: Every prompt references `__STRUT_SetupApiModule.md` by filename and step ID. This enables progress tracking and resume after context reset (PRMT-SC-06).
- **Context card for shared rules**: `__CARD_00-Rules.md` is read at the start of every prompt. This avoids repeating standing rules in each prompt body and keeps prompt density under 8 instructions (PRMT-ST-05).
- **Design document as inter-prompt dependency**: Prompt 2 and 3 reference `_INFO_ApiDesign.md` by filename and section, not "the previous step". This satisfies the no-conversation-dependency rule (PRMT-SC-02).
- **Idempotency via protocol**: `prompt-protocol.py start` stops a done step; each prompt skips outputs that already exist and pass validation. Task constraints focus on what NOT to do (PRMT-SC-03).
- **5-backtick outer fence**: The document uses 5 backticks for the outer fence because the inner prompts use 3-backtick fences. This satisfies PRMT-FT-02 (outer exceeds deepest inner).
- **Execution authority** (PRMT-EX-03): All 3 prompts include "Execute without asking for confirmation" in Constraints.
- **Standing constraints in card 00**: Hang-safety, runtime checks, findings card, and file-scope rules live in `__CARD_00-Rules.md` section "Standing constraints". Each prompt references the section with one line (PRMT-ST-02, PRMT-HS-01, PRMT-RB-02).
- **Start/End protocol calls**: Every implementation prompt calls `prompt-protocol.py start` before work and `prompt-protocol.py end` before finishing, with `--prior` and `--paths` values (PRMT-RB-06, FR-55).
- **Sequence Overview** (PRMT-OV-01): The file states why it exists, what it needs, what it writes, and a Done check before the first prompt. Single file: no run-mode suffix, `Collection: none`, `Run mode: Single` (PRMT-OV-03).
- **Session and working folder**: All 3 prompts declare `Session:` and `Working folder:` with absolute paths after the Prompt Marker. The file-scope rule lives in card 00 (PRMT-SC-08).
