---
trigger: always_on
---

# File and Data Conventions

Rules for handling files and data values: privacy, originals, placement, encoding, literals, dates, filenames.

## Pre-Write Privacy Gate

**BEFORE every file create or edit**, determine the privacy boundary. Either of two independent dimensions triggers the gate:

**Dimension 1 - Document purpose:** a general-purpose document (reusable or shareable; makes sense to a reader with no knowledge of the current project) holds **only generic values**: no real identifiers, addresses, names, or project-specific references.
- General-purpose: files in `[AGENT_FOLDER]/rules/`, `skills/`, `workflows/`; `README.md`, `CONTRIBUTING.md`, `.github/`; HOW-TOs, guides, templates; INFO documents about general topics
- Project-specific (real data allowed): tracking files (NOTES.md, PROBLEMS.md, PROGRESS.md, FAILS.md), project data files, conversation files, project-specific analysis

**Dimension 2 - Content role:** ILLUSTRATIVE content (BAD/GOOD blocks, code snippets with sample values, template placeholders, "how X works" demonstrations) is generic even inside project-specific documents. OPERATIONAL content (actual addresses, IBANs, tax IDs, quotes of official documents, real case numbers, dates, amounts, tracking entries) may be real there.

**Pre-write check, when the gate is triggered:**
1. Does old_string or new_string contain real identifiers, addresses, postal codes, names, dates linked to a person or project? → replace with generic values
2. Stranger test: would a reader learn anything about the user's identity, location, family, finances, or ongoing projects? → rewrite

**Generic replacement examples:** IBAN `DE89370400440532013000` (Bundesbank test IBAN), address `Rua da Liberdade, 42, 3.o Esq.`, postal code `1000-001`, tax ID `123456789`, name `Jane Smith` / `Max Mustermann`, date `2026-01-15`

Violation = `[CRITICAL]` in FAILS.md. No humorous examples: LLMs read them as desired quality.

## Preserve Originals

- Before a destructive change (compress, convert, repair, overwrite), copy the original to `[NAME]_vNN.[ext]` in the same folder. Keep it until [ACTOR] confirms the goal
- Small tasks use suffixes, not subfolders or moves (no `_backup/`)
- A limit ("under 800 KB") is an upper bound: use the gentlest setting that meets it

## File Placement

Agent-created files (helper scripts, intermediate data, temp artifacts) MUST reside in context-appropriate locations:

- `_agentwork/` of the working folder (`[SESSION_FOLDER]` in SESSION-MODE, `[WORKSPACE_FOLDER]` in PROJECT-MODE) - temp, analysis, and download helper scripts
- `_download_gitignore/` of the working folder - downloaded raw data. `[SESSION_FOLDER]/_poc/` - POCs, prototypes, test scripts
- `[SRC_FOLDER]` - only production code, never temp artifacts

Forbidden: System temp (`%TEMP%`, `$env:TEMP`, `/tmp/`), user home, Program Files, or any location outside workspace/session/target scope. No exceptions.

### Agent-Created Folders

Single definition of the utility folders the agent creates. Role descriptions, allowed parents, extension by modules, migration: @skills:promptsystem `PROMPTSYSTEM_AGENT_FOLDERS.md`.

- **Name anatomy**: `[lifecycle prefix][base name][_qualifier][git suffix]`. Prefix `_` or `.tmp_` (required); base name = lower case role word, one per role; optional qualifier `_[word]` for an instance (`_poc_login-flow`); optional suffix `_gitignore`
- **Prefix and suffix semantics are invariant** (no module may redefine them): `_` = persistent, skipped by `/prime`. `.tmp_` = rebuildable content only; deleted by `/cleanup` without a gate, skipped by `/prime`, ignored by git; never for a file that a later step reads or that is kept after the run. `_gitignore` = never versioned; no suffix = tracked-eligible
- **Core roles** (closed set, default form): `_agentwork/`, `_archive_gitignore/`, `_export_gitignore/`, `_sources/`, `_download_gitignore/`, `_assets/`, `_markdown/`, `.tmp_jpgs/`, `.tmp_extracted/`, `_attachments_gitignore/`, `_attachments_markdown/`, `_bugfixes/`, `_poc/`, `_backup/`, `_test/`. Another folder needed: nest it inside a core folder; a new base name only when no core role fits

#### `_agentwork/` Folder

Every working folder (session root, `T##_*` or `S##_*` subfolder, bug folder; `[WORKSPACE_FOLDER]` in PROJECT-MODE) has an `_agentwork/` subfolder for all operational artifacts that can be deleted without losing final output.

- **In**: `_PROMPTS_*`; `__STRUT_*`, `__TASKS_*` scaffolding; `__CARD_*` cards (all, no exceptions); `__DRIFT_*`, `DRIFTS.md`; `__INFO_*` blocker analyses; `.tmp_*` temp scripts, data, and command output files
- **Out**: tracking documents; deliverables (`_INFO_*`, `_SPEC_*`, `_IMPL_*`, `_TEST_*`); review and improve outputs (`*_CRITIQUE.md`, `*_FACT-CHECK.md`, `_vN` backups, `*_DEFERRED_IMPROVEMENTS.md`), which belong beside the document they concern
- `.tmp_[purpose]_[HHmmss].[ext]` = single-run temp (local time; same second: append a letter), e.g. `.tmp_fix_quotes_143022.ps1`. Deleted as soon as consumed; `/cleanup` catches leftovers
- `__` prefix = multi-run scaffolding auto-created by workflows, e.g. `__STRUT_TOPIC.md`. Deleted by `/cleanup` after goal reached
- Never committed: `_agentwork/`, `.tmp_*`, `__*.md`. `/cleanup` deletes `_agentwork/` recursively

## Encoding

- Always assume UTF-8 encoding.
- When writing in non-English languages, use native special characters (e.g., German Umlaute: ae → ä, oe → ö, ue → ü, ss → ß). Never substitute with ASCII approximations.
- When non-UTF-8 encoding is detected, document in workspace or session NOTES.md: 1) file path, 2) detected encoding (e.g., ISO-8859-1, Windows-1252), 3) how to preserve the encoding (e.g., which PowerShell `[System.IO.File]::` encoding parameters). Test the PowerShell snippet on a copy of the file before recording 3)

## Authoritative Literals

Some values are **lexical, not semantic** - every character matters. Addresses, IBANs, reference numbers, registration codes, and official names must be reproduced exactly as recorded. GenAI systematically introduces format drift on these values.

- Values marked `[LITERAL]` MUST be copied character-for-character: no Unicode substitution (`o` stays `o`, not `º`; comma stays comma, not dash), no abbreviation or expansion, no reformatting of punctuation, spacing, or casing
- Source of truth for new literals: official documents (government registrations, contracts, bank confirmations) - never secondary documents. Outbound communication (emails, letters, forms) copies from the `[LITERAL]`-marked source
- Corruption categories with BAD/GOOD examples: @skills:write-documents `APAPALAN_RULES.md` APAPL-PR-13

**Marking format** - tag values in-place where they are already defined (no separate section, no duplication); optional source after colon:
```
- **Street**: Rua da Liberdade, 42, 3.o Esq. [LITERAL: registration certificate 2026-01-15]
- **IBAN**: DE89370400440532013000 [LITERAL]
- **Tax ID**: 123456789 (obtained 2026-03-10) [LITERAL]
```

## Date and Time Format

- **In documents**: `YYYY-MM-DD HH:MM` - `2026-03-19 14:30`
- **In logging**: `YYYY-MM-DD HH:MM:SS` - `2026-03-19 14:30:23`
- **In filenames and session folders discovered by date**: `YYYY-MM-DD` prefix - `2026-03-19_ServerMigration.md`, `_2026-03-19_FixAuthBug/`
- **In serial filenames discovered by name**: `YYYY-MM-DD` suffix, after the stable title/ID - `OpenAI-Model-Prices_2026-06-20.md`, `OpenAI-Model-Prices_2026-06-21.md`
- **In temp file names**: `_HHmmss` suffix - `.tmp_fix_quotes_143022.ps1`
- **In Document History**: `[YYYY-MM-DD HH:MM]` - `**[2026-03-19 14:30]**`
- **For months**: `YYYY-MM` - `2026-03`

Never use locale-dependent formats (`03/19/2026`, `19.03.2026`, `March 19, 2026`).

## Filename Schemes for External Documents

- date-dependent documents (conversation related, attachments): `<isodate>_<sender_organization>_<title_or_subject>_<external_id>_<recipient_or_subject_organization>.<ext>`
- typed documents: `<isodate>_<sender_organization>_<type>_<title_or_subject>_<external_id>_<recipient_organization>.<ext>`
  - Examples for `<type>`: email, meeting, contract, receipt, offer, quote, proposal, order, report, statement, certificate, memo, invoice
  - omit `<title_or_subject>` when `<type>` alone is specific enough (receipts, orders, invoices)
  - omit `<recipient_organization>` when there is no counterparty (meeting notes, certificates)
- papers / reports / books (cited elsewhere): `<aucid>_<title_or_subject>_<external_id>.<ext>`

`<isodate>` uses the `YYYY-MM-DD` format above; each named segment is PascalCase. Preserve spaces, hyphens, or other separator characters as single hyphens only when they are relevant; otherwise keep the token concatenated.

`<aucid>` (Author Citation ID) = 3-7 uppercase letters (author surname or organization) + hyphen + 2-4 uppercase letters (title) + 2-4 digit year, e.g. `ORWELL-NEFO1949`. Unique within the collection; used to cite the document from other documents.

Example: `2026-03-19_AcmeCorp_invoice_Ref-2026-A-1234_OmegaLtd.pdf`, `ORWELL-NEFO1949_Nineteen-Eighty-Four_1949-06-08.pdf`
