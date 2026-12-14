---
trigger: always_on
---

# PromptSystem Tools

Tool locations, chat output, file-write limits, and command handling. Workflows and skills: `promptsystem-workflows.md`.

## Tool Locations

Executable tools outside the workspace:

- **Python venv**: `[WORKSPACE_FOLDER]/../.tools/llm-venv/Scripts/python.exe`
- **processkit** (supervisor for `run-supervised.ps1`): `[WORKSPACE_FOLDER]/../.tools/llm-venv/Scripts/processkit.exe` - install and removal: @skills:terminal-robustness `SETUP.md` and `UNINSTALL.md` (`processkit-py==1.5.0` into the venv, version tested in HANGBENCH)
- **API keys**: `[WORKSPACE_FOLDER]/../.tools/.api-keys.txt` (default; override in session or workspace NOTES.md)
- **Poppler** (PDF): `[WORKSPACE_FOLDER]/../.tools/poppler/Library/bin/`
- **Ghostscript**: `[WORKSPACE_FOLDER]/../.tools/gs/bin/`
- **QPDF**: `[WORKSPACE_FOLDER]/../.tools/qpdf/bin/`
- **7-Zip**: `[WORKSPACE_FOLDER]/../.tools/7z/`
- **ImageMagick**: `[WORKSPACE_FOLDER]/../.tools/magick/`
- **gogcli config**: `[WORKSPACE_FOLDER]/../.tools/gogcli-client-secret.json`

## Chat Output

The Devin / Cascade chat panel renders a backticked workspace-relative path as a clickable chip.

- Deliverables first: when the request produces files (documents, prompts, code, reports), the final message starts with a `Deliverables` list, before method, decisions, and details. One bullet per main output file (the files [ACTOR] asked for or must open next): clickable path + 5-10 word purpose. One `Next step` line follows (e.g. the command or prompt to run). Helper, tracking, and scratch files: one short `Also changed` line, or omitted. Keep the rest short; no long "What I created" inventories
- Clickable paths (EVERY message that names a file, including answers to "where is the file"): one path per bullet, inline single backticks, workspace-relative, forward slashes, e.g. - `docs/guides/_PROMPTS_01-Example.md` - purpose. Never in fenced code blocks, never a bare absolute `[DRIVE]:\` path, never `file:///` links: all render as plain text. File outside the workspace root: state that and give the absolute path in inline backticks. State the file's session or folder in the purpose when it differs from the file the user has open

## Large File Writes

- If a single file write exceeds ~4000 tokens, MUST split it into multiple smaller edits (e.g., create file with first part, append remaining parts via follow-up edits)
- Reason: large single writes frequently fail, forcing re-generation of the entire content. Smaller edits fail less and cost less to retry
- If a multi-edit tool is available, prefer it: multiple small edits in one tool call are more reliable than one large write
- The agent-specific rule file may override this section in its section Tool-Call Payload Limit
- This section (or the agent-specific override) is the single source for agent-tool limits. Prompt sequences copy it verbatim into the robustness card `## Agent tool limits` (PRMT-HS-11); prompts never restate token numbers

## Unicode and Encoding

**Goal**: Keep non-ASCII characters intact across file reads, writes, tool calls, and folder creation.

Unicode and encoding rules live in @skills:coding-conventions `UNICODE_RULES.md` (file I/O, BOM, normalization, process boundaries). Reference that skill when writing, reviewing, or debugging code that handles non-ASCII text.

## Batch Operations

- Before processing multiple files: run `tool --help` or read source, execute on a single file first, verify output location and format, then scale to full batch
- Use absolute paths (PowerShell jobs lose relative context) and non-blocking execution for parallel tasks
- Run every hang-risk-class command through the supervised runner (`agent-behavior.md` Terminal Hang Prevention)
- Bulk file operations carry `-Recurse -Force -Confirm:$false`: a cmdlet that can ask a question blocks on stdin (hard ban 4 in `agent-behavior.md`)
- After first job completes, verify output before assuming rest will succeed

## Long-Running Commands (over 60 seconds)

Applies to git filter-repo, full-repo gc/repack, mass file operations, pip/npm installs, large downloads - anything expected to run over 60 seconds. Step numbers refer to `agent-behavior.md` Terminal Hang Prevention.

- Before starting: state the estimated duration to the user and that the terminal will appear busy meanwhile. A silent multi-minute command is indistinguishable from a hang
- Repo-wide operations (filter-repo, gc, reflog expire) end with reset --hard + reflog expire + gc: check for concurrent activity first (running git/python processes via Get-Process, non-empty `git status`, other active sessions committing to the same repo). Never run while another session works in the repo
- Run through the supervised runner. The runner sets no time limit: a long run that shows progress is never ended
- During execution: do not poll with fixed waits and no new information. Read the runner `_log.txt` (`ALIVE` lines: CPU time, output size) and `_out.txt` between waits; output is live (the runner sets `PYTHONUNBUFFERED`). End the command only on a hang verdict (step 5)
- After canceling or completing: verify the process is dead. A canceled step leaves the process tree running in the background; its line stays in `_agentwork/.tmp_kill_[TOPIC].ps1` (step 8)
- After history rewrites: verify HEAD, refs, `git status`, and worktree content before any push
