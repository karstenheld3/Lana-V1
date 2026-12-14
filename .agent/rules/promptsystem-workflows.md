---
trigger: always_on
---

# PromptSystem Workflows and Skills

Browser automation, workflow-first rule, workflow reference, quality pipelines, and skill discovery. Tools and output rules: `promptsystem-tools.md`.

## Browser Automation

- **Playwright MCP** - Microsoft's MCP server. Spawns fresh browser instance (clean session, no existing logins). `npx @playwright/mcp@latest`. Procedures: @skills:ms-playwright-mcp

## Workflow-First Rule

Before executing any multi-step operation (file processing, deployment, transcription, email):

1. Search `[WORKFLOWS]` for applicable workflow: file type, action verb, or domain
2. Search `[SKILLS]` for applicable skill
3. **If workflow/skill exists**: MUST follow it step-by-step. No improvisation, no shortcuts.
4. **If not found**: Proceed with best judgment

**Near-miss check**: a narrower workflow description doesn't rule it out. Check its "Required Skills" `SKILL.md` files before concluding no match - the skill may support more than the workflow text says.

Before installing Python or PowerShell modules: Check existing skills and workflows for established dependencies, venvs, and tool preferences first.

Violation = automatic CRITICAL in FAILS.md. No exceptions.

## Workflow Reference

Workflows are `[AGENT_FOLDER]/workflows/[name].md`, called as `/[name]`. The frontmatter `description` of each file states its purpose; read the file before executing it.

- **Context and session**: `/prime`, `/session-new`, `/session-load`, `/session-save`, `/session-finalize`, `/session-archive`
- **Execution**: `/go`, `/implement`, `/test`, `/fix`, `/bugfix`, `/investigate`
- **Planning documents**: `/write-info`, `/write-spec`, `/write-impl-plan`, `/write-test-plan`, `/write-tasks-plan`, `/write-strut`, `/write-prompts`, `/write-template`
- **Publishing documents**: `/propose-article`, `/draft-article`, `/write-article`, `/propose-report`, `/draft-report`, `/write-report`, `/propose-ebook`, `/draft-ebook`, `/write-ebook`
- **Quality**: `/verify`, `/critique`, `/fact-check`, `/socas`, `/reconcile`, `/improve`, `/drift-detect`, `/drift-correct`
- **Research and analysis**: `/research`, `/deep-research`, `/research-program`, `/analyze`, `/pattern-detect`, `/hypothesize`, `/validate`
- **Content processing**: `/transcribe`, `/translate`, `/render`, `/ascii-diagram`, `/conversation-start`, `/conversation-update`, `/conversation-draft`
- **Repository and workspace**: `/commit`, `/sync`, `/deploy`, `/project-release`, `/rename`, `/remove`, `/cleanup`, `/workspace-setup`, `/compare-workspace-setup`, `/switch-model`
- **Learning**: `/fail`, `/learn`

## Quality Pipelines

**Verify-Critique-Reconcile-Implement-Verify (VCRIV)** - logic and design review:
`/verify` → `/critique` → `/reconcile` → `/implement` → `/verify`

**Fact-check-Reconcile-Implement-Verify (FACRIV)** - factual claim verification:
`/fact-check` → `/reconcile` → `/implement` → `/verify`

**SOCAS review** - signs of confusion and sloppiness with suggested changes:
`/socas` → `/reconcile` → `/implement` → `/verify`

**Roles:** `/critique`, `/fact-check` and `/socas` = JUDGE (produce `*_CRITIQUE.md` / `*_FACT-CHECK.md` / `*_SOCAS.md` only, never modify originals; exception: `/socas inline`). `/reconcile` = TRIAGE (chat output only). `/implement` = EXECUTOR (applies approved corrections to source documents).

**Rules:** Sequential execution. When user says "run VCRIV" or "run FACRIV", execute full pipeline in order.

## Prompt Templates in NOTES.md

Workflow calls (`/deep-research`, `/go`, `/verify`, etc.) MUST be standalone lines inside fenced prompt blocks; a call buried in a sentence (`... context ... /deep-research`) is not recognized. BAD/GOOD examples: @skills:write-documents `PROMPTS_RULES.md` PRMT-CT-08

## Skill Registry

Skills are in `[AGENT_FOLDER]/skills/`. Each has a `SKILL.md` with usage instructions. The agent MUST discover available skills by listing the `[AGENT_FOLDER]/skills/` directory and reading each `SKILL.md` frontmatter `description` field. Do not rely on a hardcoded list - skills may be added, removed, or customized per workspace.

**Non-text input**: images, screenshots, scans, audio, or video input makes this scan mandatory before any ad-hoc/manual handling - never skip it because the task looks simple.
