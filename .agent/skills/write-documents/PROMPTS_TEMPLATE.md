<!-- PROMPTS TEMPLATE
Filename: _PROMPTS_[NN]-[Topic].md (single file) or _PROMPTS_[NN]-[Topic]-Sequential.md / _PROMPTS_[NN]-[Topic]-Parallel.md (collection files after the first, PRMT-CL-01; the first file has no suffix, PRMT-CL-04)
Location: session folder (default), workspace root, or user-specified path
Topic: [DomainShort]-[Purpose] where DomainShort is 2-8 CamelCase chars from STRUT/approach name, Purpose is short CamelCase description (PRMT-NM-04). Total under 30 chars. [NN]-[Topic] must be unique across session.

Read PROMPTS_GUIDES.md BEFORE writing. Verify against all PRMT-* rules in PROMPTS_RULES.md.
Remove ALL XML comments after creating the document. First non-empty line must be frontmatter (optional), Commentary, or opening fence.
Heading recommendation (PRMT-FT-07): use `## Prompt N - [title]` before each prompt for readability.
If headings are used, ALL prompts MUST have headings (consistency enforced).
Prompt Marker (PRMT-FT-10): all prompt sequences MUST include a file identifier prefix `[NN]-[Topic] [ NN / NN ]` as first line inside each prompt's fence, where `[NN]-[Topic]` is derived from the filename `_PROMPTS_[NN]-[Topic].md`. When using a planning document (PRMT-SC-06), marker includes plan summary: `[NN]-[Topic] [ NN / NN ] - [plan step ID] [brief summary]`.

Execution model (PRMT-EX-01/02): Each prompt is a separate turn for an execution engine. NEVER self-execute prompt files by running all prompts in one response. The writing agent creates the file; the execution engine runs it. -->

<!-- Optional Execution Frontmatter (PRMT-FT-08): YAML block at file start.
Provides execution hints to the execution engine. The engine MAY honor or override.
Required for multi-prompt files (PRMT-SC-05). Omit only for single-prompt, model-agnostic files.
Supported keys: intended_model, context_window_size, effort, prompt_system -->
---
intended_model: [model identifier, e.g., claude-sonnet-5]
context_window_size: [e.g., 200k, 128k, 1M]
effort: [low | medium | high | extra-high | max]
prompt_system: [e.g., IPPS]
---

<!-- Sequence Overview (PRMT-OV-01): plain Markdown, all 10 fields, `none` when empty. Single file: Collection none, Run mode Single.
Collection file: own working folder S##_[Topic]/ (PRMT-CL-02); commits only collectively in -Sequential files (PRMT-CL-03). -->
## Sequence Overview

- **Why**: [problem the sequence solves, observable today]
- **Goal**: [what exists or is true after the last prompt]
- **Why it works**: [mechanism or evidence that makes the prompts reach the Goal]
- **Expects**: [state required before prompt 1: files, done steps, earlier collection files finished]
- **Needs**: [files, tools, API keys, intended_model, estimated cost]
- **Assumes**: [unverified premises; each names the prompt that fails if false]
- **Writes**: [files and folders created or changed]
- **Done check**: [machine-checkable test proving the sequence already ran]
- **Collection**: [COLLECTION] [ NN / NN ] - [planning document] | none
- **Run mode**: First | Sequential | Parallel | Single

<!-- Budget (PROMPTS_GUIDES.md Section 1g): model row [row], depth [D n], effort [level], effective rung [D n], explicitness [keystroke | step | outcome | goal], Items [N], task [N] HWH (Human Work Hours), [N] implementation prompts, estimated cost $[N] -->

<!-- Simple prompt: 3-backtick fence when no inner code blocks.
Heading before the fence is optional but recommended (PRMT-FT-07). -->
## Prompt 1 - [short title]

```
[NN]-[Topic] [ 01 / NN ] - [short title]

Session: `[ABSOLUTE_SESSION_FOLDER_PATH]`
Working folder: `[ABSOLUTE_WORKING_FOLDER_PATH]`

Read [context-loading directive: files or cards to read]. Treat earlier conversation as compacted. Step [step identifier].
Planning document: [TASKS or STRUT filename], step [ID].

[Objective: what the finished state looks like (1-3 sentences)]

Constraints:
- All file operations MUST stay within the declared working folder unless an absolute path outside it is explicitly named in this prompt
- [What NOT to do]
- [Boundaries to respect]
- Execute without asking for confirmation
- Standing constraints: `__CARD_00-Rules.md` section "Standing constraints"

Verify: [Machine-checkable done criteria]

Start: Run `prompt-protocol.py start --session [SESSION_FOLDER] --working [WORKING_FOLDER] --step [STEP] --prompt-file [FILE] --card __CARD_[TOPIC]-Findings.md --prior [path1] --prior [path2]`

End: Run `prompt-protocol.py end --session [SESSION_FOLDER] --working [WORKING_FOLDER] --step [STEP] --prompt-file [FILE] --paths [path1] --paths [path2]`
```

---

<!-- Commentary: purpose of next prompt and expected state from previous step.
For human readers only - never sent to model. Wrap in HTML comments per PRMT-FT-04.
Remove if no commentary needed. -->

<!-- Prompt with inner code blocks: 4-backtick fence. Outer must exceed deepest inner fence. -->
## Prompt 2 - [short title]

<!-- [Expected state from previous step and purpose of this prompt. Max 1 sentence in final files.] -->

````
[NN]-[Topic] [ 02 / NN ] - [short title]

Session: `[ABSOLUTE_SESSION_FOLDER_PATH]`
Working folder: `[ABSOLUTE_WORKING_FOLDER_PATH]`

Read [context-loading directive: files or cards to read]. Treat earlier conversation as compacted. Step [step identifier].
Planning document: [TASKS or STRUT filename], step [ID].

[Objective referencing output from previous prompt explicitly]

Example output format:
```[language]
[Representative example showing expected structure]
```

Constraints:
- All file operations MUST stay within the declared working folder unless an absolute path outside it is explicitly named in this prompt
- [What NOT to do]
- Execute without asking for confirmation
- Standing constraints: `__CARD_00-Rules.md` section "Standing constraints"

Verify: [Observable success criteria]

Start: Run `prompt-protocol.py start --session [SESSION_FOLDER] --working [WORKING_FOLDER] --step [STEP] --prompt-file [FILE] --card __CARD_[TOPIC]-Findings.md --prior [path1] --prior [path2]`

End: Run `prompt-protocol.py end --session [SESSION_FOLDER] --working [WORKING_FOLDER] --step [STEP] --prompt-file [FILE] --paths [path1] --paths [path2]`

**STOP.** Report: items completed, final run status, and a clickable summary artifact list with multiple headings for each output group formatted as:
### [Output Group Heading]
<what was done and what do these files contain>
- `relative/path/to/file` - <description of file purpose or content>
(Do not wrap the list in code fences. Use backticked workspace-relative paths with forward slashes so Devin renders them as clickable file chips. Never use file:/// links or raw HTML).
````

<!-- EXAMPLE: Reference only. Do not copy into new documents. Shows a completed 2-prompt file with optional frontmatter and headings (PRMT-FT-07/08). -->

## Full Example (2-prompt sequence, markers required (PRMT-FT-10))

`````markdown
---
intended_model: claude-sonnet-5
context_window_size: 1M
effort: high
prompt_system: IPPS
---

## Sequence Overview

- **Why**: The authentication module has unreviewed security weaknesses; no findings list exists
- **Goal**: `_INFO_SecurityAnalysis.md` lists findings with severity; the highest-severity finding is fixed and `pnpm test:auth` passes
- **Why it works**: A read-only analysis prompt fixes the target before any edit; `pnpm test:auth` proves the fix
- **Expects**: `__STRUT_SecurityFix.md` exists with steps P1-S1 and P2-S1 open
- **Needs**: `src/auth/`, `pnpm`, `intended_model` claude-sonnet-5, about $3.60
- **Assumes**: `pnpm test:auth` covers token validation (prompt 2 cannot prove the fix otherwise)
- **Writes**: `_INFO_SecurityAnalysis.md`, `src/auth/issuer.ts`
- **Done check**: `__STRUT_SecurityFix.md` steps P1-S1 and P2-S1 are `[x]`
- **Collection**: none
- **Run mode**: Single

<!-- Budget (PROMPTS_GUIDES.md Section 1g): model row claude-sonnet-5, generation G08, effort high, effective rung G08, explicitness outcome, Items 6, task 1.0 HWH, 2 implementation prompts, estimated cost $3.60 -->

## Prompt 1 - Security analysis

```
01-SecFix-Analysis [ 01 / 02 ] - Security analysis

Session: `E:\Dev\ProjectX\_2026-10-18_SecurityRemediation`
Working folder: `E:\Dev\ProjectX\_2026-10-18_SecurityRemediation`

Read `src/auth/` directory and `__CARD_00-Rules.md`. Treat earlier conversation as compacted. Step P1-S1.
Planning document: `__STRUT_SecurityFix.md`, step P1-S1.

Analyze the authentication module in src/auth/ for security vulnerabilities.
Focus on: token validation, session management, and password hashing.

Constraints:
- Do not modify any code in this step
- Limit analysis to src/auth/ directory only
- Execute without asking for confirmation
- Standing constraints: `__CARD_00-Rules.md` section "Standing constraints"

Verify: Output a numbered list of findings with severity (HIGH/MEDIUM/LOW) and file location.

Start: Run `prompt-protocol.py start --session E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --working E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --step P1-S1 --prompt-file _PROMPTS_01-SecFix-Analysis.md --card __CARD_SecFix-Findings.md`

End: Run `prompt-protocol.py end --session E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --working E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --step P1-S1 --prompt-file _PROMPTS_01-SecFix-Analysis.md --paths _INFO_SecurityAnalysis.md`
```

---

## Prompt 2 - Fix highest-severity finding

<!-- Previous step produced a numbered findings list. Fix the highest-severity item. -->

````
01-SecFix-Analysis [ 02 / 02 ] - Fix highest-severity finding

Session: `E:\Dev\ProjectX\_2026-10-18_SecurityRemediation`
Working folder: `E:\Dev\ProjectX\_2026-10-18_SecurityRemediation`

Read `src/auth/` and the findings list from `_INFO_SecurityAnalysis.md`. Treat earlier conversation as compacted. Step P1-S2.
Planning document: `__STRUT_SecurityFix.md`, step P1-S2.

Fix the highest-severity vulnerability identified in `_INFO_SecurityAnalysis.md`.

Example fix pattern:
```typescript
try {
  const token = jwt.verify(input, secret, { algorithms: ['HS256'] })
} catch (err) {
  return res.status(401).json({ error: 'Invalid token' })
}
```

Constraints:
- Fix only the single highest-severity issue
- Do not change the public API of any exported function
- Do not add new dependencies
- Execute without asking for confirmation
- Standing constraints: `__CARD_00-Rules.md` section "Standing constraints"

Verify: Run `pnpm test:auth`. All tests pass. The specific vulnerability from step 1 is no longer present.

Promote the "Never again" lines of `_agentwork/__CARD_SecFix-Fails.md` to the banned list of `_agentwork/__CARD_SecFix-Robustness.md` (Fails card rules: `ROBUSTNESS_CARD_SKELETON.md`).

Start: Run `prompt-protocol.py start --session E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --working E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --step P2-S1 --prompt-file _PROMPTS_01-SecFix-Analysis.md --card __CARD_SecFix-Findings.md --prior _INFO_SecurityAnalysis.md`

End: Run `prompt-protocol.py end --session E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --working E:\Dev\ProjectX\_2026-10-18_SecurityRemediation --step P2-S1 --prompt-file _PROMPTS_01-SecFix-Analysis.md --paths src/auth/issuer.ts`

**STOP.** Report: test pass status, final run status, and a clickable summary artifact list with multiple headings for each output group formatted as:
### [Output Group Heading]
<what was done and what do these files contain>
- `relative/path/to/file` - <description of file purpose or content>
(Do not wrap the list in code fences. Use backticked workspace-relative paths with forward slashes so Devin renders them as clickable file chips. Never use file:/// links or raw HTML).
````
`````
