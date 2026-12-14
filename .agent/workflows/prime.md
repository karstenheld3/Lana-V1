---
auto_execution_mode: 3
description: Prime context with workspace files
---

# Prime Context Workflow

**Goal**: Workspace context loaded: rules, tracking documents, and workspace scenario.

**Why**: An agent without context repeats past mistakes and ignores project conventions.

## MUST-NOT-FORGET

- Skip `.md` files starting with `_` and all folders starting with `_` or `.tmp_`
- Read agent rules before priority (`!`) documents
- Final output is a single row: files read, code files, mode

## Step 1: Read Agent Rules

Read all .md files in the agent rules folder:
```
find_by_name Pattern="*.md" SearchDirectory="[AGENT_FOLDER]/rules" Type="file"
```
These define core conventions and system behavior.

## Step 2: Find and Read Priority Documentation (! prefix)

Search for .md files starting with "!" - these contain critical specifications:
```
find_by_name Pattern="!*.md" SearchDirectory="[WORKSPACE_FOLDER]" Type="file"
```
Read each file found and **summarize key points internally** to better remember content.

## Step 3: Find and Read Root Documentation

Search for .md files NOT starting with "_" or "!" at depth 1 (root documents only):
```
find_by_name Pattern="*.md" SearchDirectory="[WORKSPACE_FOLDER]" Type="file" Excludes=["_*", "!*"] MaxDepth=1
```

Read the root documents found. Skip subfolders; their content is loaded only when a workflow or task explicitly needs it.

## Exclusions

- Skip .md files starting with "_"
- Skip ALL folders starting with "_" or ".tmp_" (task folders, archive, temp, tools, rebuildable folders, etc.)

## Step 4: Detect Workspace Scenario

Identify active scenario from five dimensions:
1. **Project Structure**: SINGLE-PROJECT, MONOREPO, or WORKSPACE? (N/A for GENERAL)
2. **Version Strategy**: SINGLE-VERSION or MULTI-VERSION? (N/A for GENERAL)
   - In WORKSPACE mode: detect per repo independently. Read each repo's NOTES.md for version strategy. Report as "RepoA=SINGLE-VERSION, RepoB=MULTI-VERSION" etc.
3. **Work Mode**: SESSION-MODE or PROJECT-MODE?
4. **Sync Relationship**: SYNCED or SELF-CONTAINED?
5. **Workspace Type**: SOFTWARE-DEV or GENERAL?

## Final Output

Answer in single row: "Read [a] .md files ([b] priority), [c] code files ( [d] .py, [e] ...). Mode: [scenario]"

Example: "Read 5 .md files (2 priority), 12 code files (10 .py, 2 .html). Mode: SINGLE-PROJECT + SINGLE-VERSION + SESSION-MODE + SYNCED + SOFTWARE-DEV"

Example (WORKSPACE): "Read 5 .md files (2 priority), 12 code files (10 .py, 2 .html). Mode: WORKSPACE + DevRepo=SINGLE-VERSION,ProductRepo=MULTI-VERSION + SESSION-MODE + SYNCED + SOFTWARE-DEV"