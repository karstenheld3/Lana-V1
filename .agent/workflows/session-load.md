---
description: Resume a development session
auto_execution_mode: 3
---

# Load Session Workflow

**Goal**: Session state restored from the session tracking files.

**Why**: Resuming from memory instead of documents loses context and repeats work.

Scope: read-only. This workflow writes nothing. Session state updates while working in the session belong to the working steps and `/session-save`.

## Required Skills

- @skills:session-management for session file structure

## MUST-NOT-FORGET

- Run `/prime` workflow BEFORE reading session documents
- `/prime` loads FAILS.md, ID-REGISTRY.md, !NOTES.md - critical workspace context
- Read set defined in Step 3

## Step 1: Identify Session

Check if user provided a session path:
- If path provided with NOTES.md, PROGRESS.md, PROBLEMS.md: Use that session
- If no path provided: Find most recently modified session folder:

```powershell
Get-ChildItem -Path "[SESSIONS_FOLDER]" -Directory -Filter "_*" | Where-Object { Test-Path "$($_.FullName)\NOTES.md" } | Sort-Object { (Get-Item "$($_.FullName)\NOTES.md").LastWriteTime } -Descending | Select-Object -First 1 -ExpandProperty FullName
```

**Topic Folder Detection:** Run @skills:session-management **Topic Folder Detection** procedure. If target matches `T##_*`, load parent session context before proceeding.

## Step 2: Load Context

Run `/prime` workflow now, unless the conversation already holds the primed context (rules and root documents read in this conversation). Already primed: state it once and continue.

## Step 3: Read Session Documents

Read all session documents (NOTES.md, PROGRESS.md, PROBLEMS.md, and any INFO/SPEC/IMPL/TASK files).

Read necessary files. Exclude those starting with `_`.

Restore phase state from NOTES.md "Current Phase" section.

## Step 4: Summarize and Propose
Start with single row: "Read [a] .md files ([b] priority), [c] code files ( [d] .py, [e] ...). Mode: [scenario]"

Example: "Read 5 .md files (2 priority), 12 code files (10 .py, 2 .html). Mode: SINGLE-PROJECT + SINGLE-VERSION + SESSION-MODE"

Then:
- Summarize findings and propose next steps.
- Answer with max 20 short lines of text.

## Quality Gate

- [ ] MNF items above verified
- [ ] Read set matches Step 3
- [ ] No file written

## Report

`Read: [N] files | Writes: 0 | Next: [step]`