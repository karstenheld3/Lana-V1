<PromptSystem EmojisAllowed=true />

# SOCAS Chat Output Template

Chat output of `/socas chat`, `/socas feedback` and `/socas inline`. Verdict lines, firewall, stage signals, location format and suggested-change rules: `SOCAS_TEMPLATE.md` section Reference. Report file: `SOCAS_TEMPLATE.md`.

## Table of Contents

- [1. Score Format](#1-score-format)
- [2. Labels and Status Words](#2-labels-and-status-words)
- [3. Chat and Feedback Output](#3-chat-and-feedback-output)
- [4. Feedback to the Sender](#4-feedback-to-the-sender)
- [5. Inline Summary](#5-inline-summary)
- [6. Quality Gate](#6-quality-gate)

## 1. Score Format

Every score: `[WHAT]: [ N / MAX ] <stars> ([score]) - [explanation or status]`
- `[ N / MAX ]`: only for scores computed from counts; omit for means
- `<stars>`: always 10 symbols from the Star Strings list
- `[score]`: 0.0 to 10.0, 1 decimal, rounded half up (`8.95` -> `9.0`), computed from unrounded values
- `[explanation or status]`: after ` - `, the result status with its count, or 3-10 plain words

Star Strings (use exactly):
- 0.0-0.4: `☆☆☆☆☆☆☆☆☆☆`
- 0.5-0.9: `⯪☆☆☆☆☆☆☆☆☆`
- 1.0-1.4: `★☆☆☆☆☆☆☆☆☆`
- 1.5-1.9: `★⯪☆☆☆☆☆☆☆☆`
- 2.0-2.4: `★★☆☆☆☆☆☆☆☆`
- 2.5-2.9: `★★⯪☆☆☆☆☆☆☆`
- 3.0-3.4: `★★★☆☆☆☆☆☆☆`
- 3.5-3.9: `★★★⯪☆☆☆☆☆☆`
- 4.0-4.4: `★★★★☆☆☆☆☆☆`
- 4.5-4.9: `★★★★⯪☆☆☆☆☆`
- 5.0-5.4: `★★★★★☆☆☆☆☆`
- 5.5-5.9: `★★★★★⯪☆☆☆☆`
- 6.0-6.4: `★★★★★★☆☆☆☆`
- 6.5-6.9: `★★★★★★⯪☆☆☆`
- 7.0-7.4: `★★★★★★★☆☆☆`
- 7.5-7.9: `★★★★★★★⯪☆☆`
- 8.0-8.4: `★★★★★★★★☆☆`
- 8.5-8.9: `★★★★★★★★⯪☆`
- 9.0-9.4: `★★★★★★★★★☆`
- 9.5-9.9: `★★★★★★★★★⯪`
- 10.0: `★★★★★★★★★★`

**GOOD:**
```
- SOCAS SCORE: ★★★★★★★★⯪☆ (8.8) - PARTIAL FAIL: 2 of 18 rules violated
```

**BAD** (no stars, other scale, no status):
```
- SOCAS SCORE: 78 / 100
```

## 2. Labels and Status Words

- Severity labels (SOCAS-RP-01): `LOW` = score 6, `MEDIUM` = 4, `**⚠️ HIGH**` = 2, `**⚠️ CRITICAL**` = 0. Facts, conclusions and sources from the fact-check report: `LOW` = every `SKIP`, `MEDIUM` = every `WARNING`, `**⚠️ HIGH**` = every `ERROR`. Every problem item starts with its label and a colon
- Item status: `[STATUS]: [reason]` with `OK`, `WARNING`, `ERROR`, `SKIP`; `NO INFORMATION` (SOCAS-AP-04) is written `SKIP: no information`; an unmet **Applies to** condition is `SKIP: [unmet condition, 3-8 words]`
- Result status: SOCAS `OK` / `PARTIAL FAIL` / `FAIL`; fact check `OK` / `WARNING` / `FAIL`; firewall `OK` / `FAIL`
- Bold UPPERCASE only for `**⚠️ HIGH**`, `**⚠️ CRITICAL**`, every `ERROR` status with its reason (`**ERROR: REFUTED**`, `**ERROR: NOT FOUND**`) and the result status `**FAIL**`; everything else plain. The feedback to the sender contains none of them
- Source status (SOCAS-AP-09): `OK: confirmed` - exists and says what the content claims at the cited location; `WARNING: changed` - exists but says something different (other figure, date, scope or wording); `**ERROR: NOT FOUND**` - no page, document or entry with this link, title or author exists; `SKIP: inaccessible` - exists but could not be opened after the archive retry (a dead link alone is `SKIP`); `SKIP: not checked: no web access`
- Fact-check report verdicts in section C: `confirmed` = `OK: confirmed`, `changed` = `WARNING: changed`, `not-found` = `**ERROR: NOT FOUND**`, `inaccessible` = `SKIP: inaccessible`, `refuted` = `**ERROR: REFUTED**`, `weakened` / `unsupported` / `unsourced` = `WARNING: [verdict]`, `unverifiable` = `SKIP: unverifiable`

## 3. Chat and Feedback Output

Print the Header lines and sections the mode lists, in the listed order, nothing outside the template:
- `/socas chat`: Header lines 1, 2 (SOCAS verdict), 4, sections A, B, D, E
- `/socas feedback`: Header lines 1, 2 (feedback verdict), 3, 4, 5 (only with fact-check report), sections A, B, C (only with fact-check report), D, E, F

```
Running SOCAS (Signs Of Confusion and Sloppiness) [scoring / feedback (standard) / feedback (boss)] on '[file name]' ([content type], [stage]):
- **VERDICT: [UPPERCASE WORD] - [explanation]. [action].**
- FIREWALL: [OK / **FAIL**]
- SOCAS SCORE: [stars] ([score]) - [OK / PARTIAL FAIL / **FAIL**]: [N] of [T] rules violated
- FACT-CHECK SCORE: [ confirmed / checked ] [stars] ([score]) - [OK / WARNING / **FAIL**]

A) [N] SOCAS problems found (worst first):
1. [Severity label]: [Rule name] ([ID]) - [location], "[searchable snippet]", score [score]
   > [quote, max 25 words]

   [Why this is a problem, plain words, max 20 words]
2. ...

B) [N] of [T] sources checked:
- [S-ID] - [STATUS]: [https:// link if opened, else source name] ([location], "[searchable snippet]") - [reason]: [what you found, max 15 words]

C) [N] fact-check problems found (refuted first):
3. [Severity label]: [Problem in plain words] ([F-ID]) - [fact status] - [location]
   > [quote, max 25 words]

   Evidence: [evidence named in the fact-check report, max 20 words]

[N] conclusions at risk:
4. [Severity label]: [Conclusion in plain words, max 15 words] ([C-ID]) - [conclusion status] - [location] - rests on: [F-IDs]

D) [N] rules skipped:
- [ID], [ID] - SKIP: [reason, 3-8 words]

E) How did I check this:
- Context: [content type], [audience], [purpose], [stage], field [writing / communication / specification / code]
- Rules: [N] run, [N] applicable, [N] skipped, P2 rules: not run
- Web: [N] web actions used ([N] sources, [N] searches) [or: web checks: not run]
- Counts: [N] facts checked, [N] conclusions checked, [N] opinions or predictions not checked
- [self-evaluation - only when SOCAS-AP-08 applies]

F) [feedback to the sender, section 4]
```

Chat rules:
- Section letters stay in the output so the user can refer to them; numbering continues from section A into section C
- Every list heading starts with its count; a count of 0 is `No` ("A) No SOCAS problems found."), `0 of T` is `None of T`; an empty list is one statement line ending with `.`
- Every rule appears as `[written-out name] ([ID])`, the name in sentence case: `Unsupported conclusion (SOCAS-GN-04)`; only section D uses IDs alone
- Every quote on its own line starting with `>`
- Section A: every rule scored 6 or lower, one finding per rule (its worst passage), worst score first, equal scores in rule order
- Section B: all `[T]` cited sources; `[N]` = sources opened with status `OK`, `WARNING` or `ERROR`; order `ERROR`, `WARNING`, `OK`, `SKIP`; links only to pages opened in this run. No cited source: "B) No sources found."
- Section E: one web action = opening one page or running one search; the `Counts` line only with section C (copied from the fact-check report)
- Section C and Header line 5: copied from the fact-check report; fact-check score = confirmed / checked facts x 10, capped at 4.9 when a fact is refuted or a source not found
- Answer in the language the user writes in; command only: language of the content. Translate verdict lines and labels
- Hyphens only: never an em dash or an en dash

## 4. Feedback to the Sender

Section F of `/socas feedback`. The headings and fixed lines in quotes below are output text and stay as written. Rules for both feedback modes:
- 50-150 words (links not counted), in the sender's language; the whole feedback is one Markdown quote, every line starts with `>`
- Item form: `**[Label]** - [topic, 3-6 words] ([location], "[searchable quote, 3-8 exact words]"): [text]`; label bold and translated (German `**Frage 1**`, `**Vorschlag 1**`, `**Änderung 1**`)
- Full sentences; evidence links as `https://` URLs inline, only pages opened in this run or named in the fact-check report; without a link, name the source
- Plain everyday words: no abstract verbs ("establish", "substantiate"), no shorthand, no SOCAS terms ("causal claim", "weakened"), no hidden context
- Never mention AI, rule IDs, scores, severity labels, status words or the word "slop"
- No praise, no summary of the content, no count of points, no closing line
- Points that decide, in this order: `ERROR` sources (section B), `ERROR` facts and conclusions (fact-check report), rules scored 0-2, rules scored 4, `WARNING` facts and conclusions; within a group, the point a decision rests on first. Merge findings the sender fixes with the same change
- Follow-up `b`, `boss`, `s` or `standard` after a feedback answer: output only the feedback of that mode from the same run, with its heading and without the letter `F)`

Mode `standard` (`s`, default) - max 3 questions and suggestions:
- Firewall `OK`: 0-2 optional points in the same order, then rules scored 6; 0 points: `F) No reply needed.` and no last line
- Tone: a helpful colleague who wants the document to succeed; the sender never feels accused
- Opening: "Thanks for sharing this." plus one sentence for the stage, ending with ":". `draft` and `working version`: "I may be missing some context, so here are a few things I noticed. Maybe you could help clarify:"; `final version` with 1 point: "I may be missing some context, so here is one thing I noticed. Maybe you could help clarify:"
- Stage: `draft` - items for the next version, skip typos and formatting; `working version` - items for the current review round; `final version` - only points that need a correction or an update; ask whether a correction is planned, never suggest a rewrite
- Questions first, then suggestions; a kind with more than 1 item is numbered from 1, a kind with 1 item has no number (`**Question**`)
- Each item: 1) what the text says, in plain words; 2) what you found, naming the source; 3) a friendly question or offer with "please" (German "bitte") and a concrete proposal the sender can accept with one word
- `Question` when a source does not support the content, a fact may not hold or the reasoning has a gap; `Suggestion` only when you are certain and the fix is easy (typo, broken link, inconsistent name, missing date)
- Let the sender keep face: "I found...", "The report I found says..."; never "wrong", "false", "error", "you failed" or "you should"
- Heading: `F) I drafted this reply to the sender (ready to copy):`
- Last line, outside the quote, exactly: "Respond with `b` or `boss` and I'll give you a more actionable and less polite version."

**GOOD:**
```
> **Question 1** - Support cost reduction (page 2, paragraph 3, "reduced support costs by 30%"): The text says support costs fell by 30%. I could not find the period or the starting amount. Could you please add both, for example "from EUR 200,000 in 2025 to EUR 140,000 in 2026"?
```

**BAD** (no topic, location or quote; no "please"; no proposal):
```
> Question: What supports the 30%?
```

Mode `boss` (`b`) - actionable feedback, max 3 changes:
- Goal: after the sender applies the items, the firewall is `OK`. The items contain every `ERROR` from the fact-check report, every rule scored 0-2, and enough violated rules that the SOCAS result is no longer `FAIL`. Firewall `OK`: the same optional points as mode `standard`; 0 points: `F) No reply needed.`
- Max 3 items; when the required changes do not fit, merge them into one `Rewrite` item: "Rewrite [part or whole document] to meet: 1) ..., 2) ..., 3) ..."
- Tone: direct and respectful; instructions, not questions; no blame
- Opening, exactly: "Thanks for sharing this. Here are my suggestions:"
- Item: `**[Noun] [N]** - [summary, 3-6 words] ([location], "[searchable quote]"): [what the text says]. [what the source says, with link]. [exact replacement text, exact check, or the requirements of the rewrite]`
- Nouns in this order: `Rewrite`, `Change` (replacement text), `Verification` (what to check and where), `Clarification` (offer a wording), `Addition` (what to add and where), `Alignment` (the version to keep), `Update` (current value and source), `Removal` (what to delete); number per noun when more than 1
- Heading: `F) I drafted this actionable reply to the sender (ready to copy):`; no last line

## 5. Inline Summary

Chat output of `/socas inline`, after the edits:

```
Applied SOCAS (Signs Of Confusion and Sloppiness) changes to '[file name]' ([content type], [stage]):
- **VERDICT BEFORE: [UPPERCASE WORD] - [explanation]. [action].**
- SOCAS SCORE BEFORE: [stars] ([score]) - [OK / PARTIAL FAIL / **FAIL**]: [N] of [T] rules violated
- SOCAS SCORE AFTER: [stars] ([score]) - estimate, [OK / PARTIAL FAIL / **FAIL**]: [N] of [T] rules violated

[N] changes applied:
1. [Rule name] ([ID]) - [location], "[searchable snippet of the new text]" - [change, max 12 words]

[N] changes not applied:
- [Rule name] ([ID]) - [location] - [reason: value unknown / needs the author's decision]
```

## 6. Quality Gate

Check before sending `/socas chat` and `/socas feedback`; correct the answer, never print the correction:

- [ ] You reviewed the target, never a rule file, and asked the user nothing
- [ ] Every cited source opened (`OK`, `WARNING`, `ERROR`, or `SKIP: inaccessible` after the archive retry; `SKIP: not checked: no web access` only without web access); every selected rule run
- [ ] Section E reports the web actions used; every link is a full `https://` URL opened in this run that shows the cited content
- [ ] Header first; the listed Header lines and sections in the listed order; section letters kept; nothing outside the template
- [ ] The verdict line is the listed line for the computed result; no Header score needs a correction further down
- [ ] Every score has the 10-symbol star string that matches it, 1 decimal, and an explanation after ` - `
- [ ] SOCAS result matches the violated count (`OK` 0, `PARTIAL FAIL` 1-2, `FAIL` 3+); SOCAS score = mean of the applicable rule scores
- [ ] Every rule scored 6 or lower is in section A with a `>` quote, a location (coarse and fine) and a snippet; every rule written `[written-out name] ([ID])` in sentence case
- [ ] Every cited source is in section B; every `ERROR` names what was opened or searched
- [ ] Every problem item starts with its severity label; only `**⚠️ HIGH**`, `**⚠️ CRITICAL**`, `ERROR` statuses and `**FAIL**` are bold UPPERCASE
- [ ] Every list heading starts with its count (`No` instead of `0`); empty lists are one statement line
- [ ] No score or firewall result changed because the content seems AI-written or human-written
- [ ] `/socas feedback`: max 3 items with topic, location and searchable quote, inline links, no AI, IDs, scores, severity labels, status words or "slop"; mode `standard`: "please" in every item, questions before suggestions, the `b` / `boss` line after it; mode `boss`: nouns in the listed order, the items together make the content acceptable
- [ ] No em dash and no en dash
