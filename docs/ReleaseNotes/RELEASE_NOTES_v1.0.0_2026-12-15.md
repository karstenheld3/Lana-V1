# Release Notes: v1.0.0

## Summary

Lana 1.0.0 is the first public release: an ACP-compatible AI agent that runs as a Windows CLI and as an IDE agent, driven by a rules/workflows/skills prompt system on OpenAI, Anthropic, and Z.AI models. It ships as one self-contained `lana.exe` that embeds Python, the prompt library, and the model configuration.

## Highlights

- **Agent core** -- multi-turn tool loop with 15 built-in tools, checkpoint compaction, and append-only JSONL session persistence with full-recall resume
- **Three providers** -- OpenAI (Responses API), Anthropic (Messages API with prompt caching), and Z.AI
- **ACP frontend** -- JSON-RPC 2.0 over stdio for Devin Desktop and Devin Next (`--acp`), with permission and elicitation bridges
- **Command safety** -- three execution policies (manual/auto/turbo), an un-bypassable denylist, shell-wrapper detection, and workspace-boundary checks on writes
- **Headless automation** -- single prompt (`-p`), JSON Lines event output, and multi-prompt queues from fenced markdown files (`--prompt-file`)
- **Debug console** -- a second console window streaming LLM, tool, and ACP timing (`--debug-console`)
- **Selftest** -- `/selftest` with six categories covering environment, configuration, prompt system, and live model sweeps
- **Distribution** -- PyApp single-binary pipeline with optional code signing, SHA256 checksums, and a post-build smoke test

## What Ships

### Prompt system

The bundled `.agent/` library carries 63 workflows, 22 skills, and 12 rule files. Workflows cover context loading (`/prime`), planning (`/write-spec`, `/write-impl-plan`, `/write-test-plan`), execution (`/implement`, `/test`, `/fix`), review (`/verify`, `/critique`, `/socas`, `/fact-check`), sessions (`/session-new` through `/session-archive`), and release (`/project-release`).

### Tools

15 tools are registered with the default unified search: `read_file`, `list_dir`, `edit`, `multi_edit`, `write_to_file`, `run_command`, `command_status`, `todo_list`, `skill`, `ask_user_question`, `search_web`, `read_url_content`, `view_content_chunk`, `trajectory_search`, and `search`. Setting `unified_file_search_tool: false` restores the separate `grep_search` and `find_by_name` tools (16 total).

### Interfaces

- **Interactive CLI** -- `>` prompt with workflow dispatch, `/help`, `/cost`, `/exit`
- **Headless** -- `-p`, `--output-format jsonl`, `--prompt-file`; exit codes 0/2/3/4
- **ACP** -- `--acp` for IDE integration
- **Debug** -- `--debug`, `--debug-console`, `--log-dir`, `--show-thinking`

## Statistics

- **Commits**: 18
- **Files changed**: 1,121
- **Source files**: 39 Python modules in `src/lana/`
- **Test files**: 43
- **Tests**: 369 passing (offline suite, no API keys)
- **Workflows**: 63
- **Skills**: 22
- **Rule files**: 12
- **Specifications**: 11 component triplets (SPEC + IMPL + TEST)

## Requirements

- Windows x64
- An API key for every provider your configured models use; the shipped defaults need Z.AI and OpenAI

## Known Limitations

- Windows only -- shell commands, binary distribution, and path handling are Windows-specific
- No Google adapter -- `model-registry.json` lists enabled Google models, but selecting one raises `ProviderError`
- The default summarizer and web search model, `gpt-4.1-mini`, is deprecated by OpenAI and retires 2027-01-14
- `rule_block_max_chars` defaults to 6000, which truncates the largest always-on rules in the system prompt
