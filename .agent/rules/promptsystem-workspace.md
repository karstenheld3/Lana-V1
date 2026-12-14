---
trigger: always_on
---

# PromptSystem Workspace

Workspace scenarios, folder structure, document placement, and file naming. Core definitions and the meaning of the section markers: `promptsystem-core.md`.

<!-- START: Skill: workspace-management, File: WORKSPACE-GUIDES.md -->

## Workspace Scenarios

- **Dimension 1 - Project Structure**: SINGLE-PROJECT (workspace contains one project), MONOREPO (multiple independent projects), WORKSPACE (workspace root with multiple independent repos, not monorepo; detected by presence of a `*.code-workspace` file)
- **Dimension 2 - Version Strategy**: SINGLE-VERSION (one active version, no migration), MULTI-VERSION (side-by-side versions, e.g., V1 and V2 coexisting)
<!-- END: Skill: workspace-management -->

<!-- START: Skill: session-management, File: SKILL.md -->
- **Dimension 3 - Work Mode**: SESSION-MODE (time-limited session with specific goals), PROJECT-MODE (work spans entire project without session boundaries)
<!-- END: Skill: session-management -->

<!-- START: Skill: workspace-management, File: WORKSPACE-GUIDES.md -->
- **Dimension 4 - Sync Relationship**: SYNCED (repo participates in sync dependency tree, has upstream/downstream), SELF-CONTAINED (repo manages all content locally, no sync relationships)
- **Dimension 5 - Workspace Type**: SOFTWARE-DEV (has product repo, build/test rules, runtime environment, release configuration; Dimension 1 applies), GENERAL (research, documentation, finance; no product repo, no build infrastructure, no release configuration; code allowed only in session folders (POCs, analysis scripts); defaults to IMPL-ISOLATED; Dimension 1 = N/A)

## Folder Structure

- **Single project, workspace root**: `[AGENT_FOLDER]/` (`rules/`, `workflows/`, `skills/`), `specs/` (workspace-level specs), `docs/` (INFO, research, how-tos), `src/`, `_archive_gitignore/` (archived sessions, not versioned), tracking files `!NOTES.md`, `PROBLEMS.md`, `!PROGRESS.md`, `FAILS.md`
- **Session folder** `_[SESSION_FOLDER]/` (starts with underscore): `_agentwork/`, `_INFO_*.md`, `_SPEC_*.md`, `_IMPL_*.md`, `_TEST_*.md`, `NOTES.md`, `PROBLEMS.md`, `PROGRESS.md`, `FAILS.md`
- **Monorepo**: same root, but each `[PROJECT]/` folder holds its own sessions, `src/`, and tracking files
- **Multi-Repo Workspace**: same root plus `[folder-name].code-workspace`, without `src/`; product code lives in `[PRODUCT_REPO_FOLDER]/` (`src/`, `docs/`, `README.md`), which may be outside `[WORKSPACE_FOLDER]`

<!-- END: Skill: workspace-management -->

<!-- START: Skill: workspace-management, File: WORKSPACE-RULES.md -->

## Document Placement

Two folders for workspace-level documents. Enforceable rules: WS-DP-01 through WS-DP-06.

- **specs/** - Verifiable agent instructions: _SPEC_*, _IMPL_*, _TEST_* files, and unprefixed rules files with enforceable IDs. _TASKS_* files are session-scoped and stay in session folders
- **docs/** - Explanatory knowledge: _INFO_* files and unprefixed research articles. Read for understanding, not for execution verification
- Decision rule: "Can the agent verify compliance against this document?" If yes, specs/. Does it explain why/how something works? docs/. Exception: an _INFO_* file may reside in specs/ if a _SPEC_* file in the same workspace lists it under "Depends on"
- Both folders are optional (WS-DP-06); `/prime` does not create them. Folders exist: documents MUST be placed per the rules above. No folders and no active session: workspace folder root. Active session: session-scoped documents (_IMPL_*, _TEST_*, _TASKS_*) go in the session folder
- **OPTIONS and DRAFT Placement (DRSYNART-DD-36)**: `[ID]-OPTIONS-NN_` and `[ID]-DRAFT-NN_` files are deliverables in the active working folder, never in `_agentwork/`; `/cleanup` must not delete them

<!-- END: Skill: workspace-management -->

<!-- START: Skill: promptsystem, File: PROMPTSYSTEM_AGENT_FOLDERS.md -->

## File Naming Conventions

- **Priority files (`!` prefix)**: high relevance. Must be treated with extra attention during `/prime`
- **Ignored files (`_` prefix)**: skipped by automatic priming workflows. Use for session-specific, WIP, or archived content. Single `_` prefix files are deliverables (INFO, SPEC, IMPL, TEST, TASKS); never auto-deleted
- **Scaffolding files (`__` prefix)**: process artifacts that workflows and skills auto-create during execution (STRUTs, TASKS, templates for self-tracking). Persist during active work, deleted by `/cleanup` after the goal is reached. Documents the user explicitly creates via `/write-tasks-plan`, `/write-strut`, `/write-spec`, etc. are deliverables (no `__`)
- **Temp files (`.tmp_` prefix)**: single-run temp (scripts, rebuildable folders). Deleted within the same workflow or by `/cleanup`
- **Hidden files (`.` prefix)**: Unix convention - hidden from directory listings
- **Git exclusion suffix (`_gitignore`)**: append before the extension to exclude any file or folder from git without editing `.gitignore`: `data_gitignore.json`, `_download_gitignore/`. Patterns in `.gitignore`: `*_gitignore.*`, `*_gitignore/`, `.tmp_*`, `_agentwork/`
<!-- END: Skill: promptsystem -->
