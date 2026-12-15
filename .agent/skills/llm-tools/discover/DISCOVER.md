# Discover Models

Find models missing from the registry, download single and bulk model data, search models by purpose, footprint, cost, capability, benchmark, and modality, and compare benchmark data. Every subcommand works without a key; keys only add tiers.

Read-only: `discover-models.py` never writes `model-registry.json`, `model-pricing.json`, `model-parameter-mapping.json`, `MODEL_INVENTORY.md`, or the local registry. Model data changes belong to the gated update run (`SOPS.md` SOP 5).

## Quick Start

```powershell
$venv = "[SKILL_TOOLS_FOLDER]\llm-venv\Scripts\python.exe"
$discover = "[AGENT_FOLDER]\skills\llm-tools\discover\discover-models.py"

& $venv $discover new --keys-file [API_KEYS_FILE]
& $venv $discover fetch vendor/model-x --format json
& $venv $discover search --open-weight --max-params 40000000000 --input-modality image
& $venv $discover compare vendor/model-x vendor/model-y --openrouter-benchmarks --keys-file [API_KEYS_FILE]
```

## Subcommands

### `new` - models missing from the registry

Lists candidates: models a source lists and the registry does not contain.

- Default sources: `openrouter`, `models-dev`, `epoch-eci`; `--sources` selects a subset
- Default scope: authors that map to a registry provider; `--all-providers` removes the scope
- Default window: `first_seen` on or after the registry `_updated` date; `--since YYYY-MM-DD` overrides, `--since all` removes the window
- Removes rolling aliases (`... Latest`, models.dev `~` keys) unless `--include-aliases`, and reseller copies (one candidate per `canonical_model_id`)
- `--hf-authors a,b` adds Hugging Face weight repositories (20 newest per author)
- `--retirements` adds `litellm` and lists registry models with an OpenRouter `expiration_date` or a LiteLLM `deprecation_date`
- Sort: `first_seen` descending, then `record_id`

Gap check: the default window hides a model that was first seen before the last registry edit and never added. Run `new --since all` (registry providers only) for a full gap check.

```powershell
& $venv $discover new --since all --format json
```

### `fetch` - single and bulk model data

- `fetch MODEL [MODEL ...]` returns one ModelRecord per argument; accepted forms: OpenRouter ID `author/slug`, registry `model_id`, bare slug
- One unknown or ambiguous argument fails the whole call (exit 1, no results) and lists up to 5 closest records
- `fetch --all` returns every ModelRecord of the merged sources
- `--endpoints` adds per-provider limits, prices, and quantization (single mode only)
- `--footprint` adds the Hugging Face footprint for records with `hugging_face_id`, at most `--max-hf-requests` (default 50) per run; records beyond the cap keep a null footprint and are counted
- Default output format: `json`

```powershell
& $venv $discover fetch vendor/model-x --footprint --format json
```

### `search` - filter models locally

Filters the merged ModelRecords; only sources without a same-day Snapshot are requested.

- Purpose: `--query TEXT` (name, ID, description), `--category NAME` (OpenRouter usage shortlist of the category, one remote request)
- Footprint: `--min-params N`, `--max-params N`, `--max-weight-gb N`; `--precision-bits N` turns `--max-weight-gb` into the estimate `parameter_count x N / 8`, labeled `estimate`
- Cost: `--max-input-price N`, `--max-output-price N` (USD per 1M tokens, hosted reference)
- Capability: `--tools`, `--reasoning`, `--open-weight`, `--min-context N`
- Benchmark: `--min-benchmark NAME=VALUE` (repeatable), `--min-eci N`
- Modality: `--input-modality M`, `--output-modality M` (repeatable; `text`, `image`, `audio`, `video`, `file`, `embeddings`)
- Registry: `--in-registry`, `--not-in-registry`
- `--sort FIELD` (default `record_id`), `--desc`, `--limit N` (default 50); null values sort last in both directions

Footprint filters run last: Hugging Face is asked only for records that pass every other filter, within `--max-hf-requests`. A footprint or benchmark filter excludes records whose value is null and reports their count.

```powershell
& $venv $discover search --open-weight --max-params 40000000000 --max-input-price 0.5 --sort price_input_per_1m
```

### `compare` - benchmark table

- `compare MODEL [MODEL ...]` for 1 to 20 models
- Keyless columns: Artificial Analysis indexes and Design Arena values from the `openrouter` list, Epoch ECI with its 95% interval, OpenOCR hard and easy scores
- `--openrouter-benchmarks` adds the Benchmarks API (needs `OPENROUTER_API_KEY`), with its `as_of`, version, and citation
- `--artificial-analysis` adds the Artificial Analysis free language-models list (needs `ARTIFICIAL_ANALYSIS_API_KEY`, at most 5 pages per run)
- `--undocumented` adds per-variant Artificial Analysis values from the OpenRouter site JSON
- `--benchmarks a,b` restricts the columns
- One column per benchmark, source, and version; two versions of one index never share a column
- A missing value is `-` in text and CSV and `null` in JSON, never `0`
- Every output ends with one attribution line per source that contributed a value

```powershell
& $venv $discover compare vendor/model-x vendor/model-y --benchmarks aa_intelligence_index,epoch_eci
```

## Sources and Tiers

- **Tier 0 - keyless, documented**: `openrouter` (models list, endpoints), `models-dev`, `litellm`, `epoch-eci`, `huggingface`, `openocr`
- **Tier 1 - keyless, undocumented**: `openrouter-site` (opt-in with `--undocumented`; can change without notice)
- **Tier 2 - OpenRouter key**: `openrouter-benchmarks`
- **Tier 3 - own key with free quota**: `artificial-analysis` (100 requests per 24 hours, at most 5 per run)

Fallback for bulk data: `openrouter`, then `models-dev`, then `litellm`. When every requested bulk source fails, the next source of that order replaces them. A failed source with an older Snapshot uses that Snapshot and marks it STALE with its age in days. Complement sources (`epoch-eci`, `huggingface`, `openocr`, `openrouter-endpoints`) never replace the bulk chain; their failure leaves their fields null with a warning.

## Keys

`--keys-file PATH` reads `NAME=value` lines. Discover uses three names and ignores all others:

- `OPENROUTER_API_KEY` - Benchmarks API
- `ARTIFICIAL_ANALYSIS_API_KEY` - Artificial Analysis V2 free list
- `HF_TOKEN` - higher Hugging Face quota and gated repositories

No keys file, or a missing file, gives one warning and a keyless run. Presence is checked without a validation request. HTTP 401 or 403 disables that key for the rest of the run and the source is skipped; an Artificial Analysis 403 means the plan does not include the endpoint, so the key stays enabled. Key values never appear in output, logs, cache files, or URLs.

## Cache

Snapshots live in `_download_gitignore/llm-discover/` below the current working folder (`--cache-folder` overrides). One body file and one meta file per source and day: `YYYY-MM-DD_[source].json` (`.csv` for Epoch), parameterized requests add a slug (`YYYY-MM-DD_huggingface_vendor--model-x.json`).

- A Snapshot of the same local date is reused without a request; `--refresh` forces new requests
- `--offline` uses only existing Snapshots and makes no request; `--offline` with `--refresh` exits 1
- Only a body that parses becomes a Snapshot; files are written atomically
- The newest 3 Snapshots per source and parameter value stay; older ones are deleted
- A source that answers with fewer records than its last Snapshot keeps the old Snapshot

## Output Contract

- `--format text` (default for `new`, `search`, `compare`), `json` (default for `fetch`), `csv`
- Data goes to stdout; progress, warnings, and the summary go to stderr
- `--output-file PATH` writes the JSON form of the result regardless of `--format`; the parent folder must exist
- Exit codes: `0` result produced (warnings allowed), `1` invalid arguments or an unresolvable model argument, `2` no data at all
- Last stderr line: `RESULT: [OK|PARTIAL|FAIL] [subcommand] results=[n] sources=[ok]/[requested] stale=[n]`
  - `OK` - every requested documented source answered fresh or from a same-day Snapshot
  - `PARTIAL` - a result exists but a requested documented source failed, was replaced by the fallback, or is STALE
  - `FAIL` - exit code 1 or 2

## Terms and Attribution

- **OpenRouter** - Data API under CC BY 4.0; attribute "Data: OpenRouter (openrouter.ai)"; do not re-serve the data as a competing API
- **Artificial Analysis** - free tier 100 requests per 24 hours, attribution required, redistribution only by contract; attribute "Benchmark data: Artificial Analysis (artificialanalysis.ai)", also when the value is relayed by OpenRouter
- **Epoch AI** - attribute "Epoch AI, Epoch Capabilities Index (epoch.ai)"
- **OpenOCR** - attribute "OpenOCR (open-ocr.com)"
- **Design Arena** - attribute "Design Arena via OpenRouter"
- **Benchmarks API** - print the `meta.citation` text verbatim

Snapshots stay local in a `_gitignore` folder. Discover never publishes, re-serves, or uploads source data.

## Value Rules

- Aggregator values are candidates, never canonical: `context_window` and `max_output` are the aggregator values, and vendor limits can differ
- Prices are hosted reference prices in USD per 1M tokens, never vendor list prices
- `release_date` comes only from models.dev; the OpenRouter `created` date is `catalog_added`
- A differing value from a lower source is kept in `conflicts[]` with both values and sources
- Benchmark values are display data; they never set a generation rung

## Outside the Script

- Vendor model-list APIs and exact vendor limits: the model registry update run (`SOPS.md` SOP 5)
- HTML leaderboards (arena.ai, Vals AI, SWE-bench, LiveBench): `@skills:ms-playwright-mcp`
- Writing model data: the update run, never discover
