# Domain and URL Diagnostics

Bulk registration, registrar, public-contact, visible-hosting, and passive-technology checks. Python implementation plus PowerShell wrapper. No SMTP traffic, active scanning, or hidden-origin/hidden-contact inference.

## Setup

- Python 3.11+
- Dependencies: `python -m pip install -r requirements.txt` from the hosting skill folder
- PowerShell 5.1+ or PowerShell 7+
- Input files use explicit encoding; default `utf-8-sig` accepts UTF-8 with/without BOM. Legacy files require `--input-encoding`
- Cache defaults to `.hosting-cache` beside the input file; override with `--cache-dir`

## Operations

- `exists` - Registration and DNS existence as separate evidence
- `registrar` - Registrar entities, roles/public IDs, other entities, and nameservers
- `contacts` - Every public jCard/entity property with complete entity/redaction JSON
- `hosting` - CNAME/A/AAAA and most-specific IP RDAP network attribution
- `technology` - One bounded GET per URL with header/HTML signatures and confidence

## Input

TXT: one domain or URL per line. CSV: delimiter auto-detected from first 64 KiB; recognized columns are `domain`, `url`, `email`, `recipient`, `diagnostic`, `message_path`, `sender_domain`. Original line numbers/values are preserved.

Examples:

```text
example.com
www.example.com
example.co.uk
```

## Python usage

```powershell
python .\domains\domain_tools.py exists --input-file .\domains.txt --output-file .\registration.csv
python .\domains\domain_tools.py registrar --input-file .\domains.txt --output-file .\registrar.csv
python .\domains\domain_tools.py contacts --input-file .\domains.txt --output-file .\contacts.csv --excel
python .\domains\domain_tools.py hosting --input-file .\domains.txt --output-file .\hosting.csv
python .\domains\domain_tools.py technology --input-file .\urls.txt --output-file .\technology.csv
```

## PowerShell usage

```powershell
.\domains\Invoke-DomainTools.ps1 -Operation exists -InputFile .\domains.txt -OutputFile .\registration.csv
.\domains\Invoke-DomainTools.ps1 -Operation registrar -InputFile .\domains.txt -OutputFile .\registrar.csv
.\domains\Invoke-DomainTools.ps1 -Operation contacts -InputFile .\domains.txt -OutputFile .\contacts.csv -Excel
.\domains\Invoke-DomainTools.ps1 -Operation hosting -InputFile .\domains.txt -OutputFile .\hosting.csv
.\domains\Invoke-DomainTools.ps1 -Operation technology -InputFile .\urls.txt -OutputFile .\technology.csv
```

Optional parameters for both interfaces:

- `--force` / `-Force`: replace an existing report; never replaces input
- `--excel` / `-Excel`: UTF-8 BOM and apostrophe-prefixed display cells for spreadsheet safety
- `--max-records` / `-MaxRecords`: default 1,000 rows
- `--max-requests` / `-MaxRequests`: default 2,000 operations
- `--timeout-seconds` / `-TimeoutSeconds`: default 15
- `--delay-seconds` / `-DelaySeconds`: default 1 second per origin
- `--cache-dir` / `-CacheDir`: override cache location

## Output contracts

Every CSV includes `line_number`, `input_value`, `status`, `reason`, `evidence_json`, `source_url`, `checked_at_utc`, `error_type`.

- `exists`: `query_name`, `registrable_domain`, `public_suffix`, `psl_status`, `registration_status` (as `status`), `dns_status`, `dns_evidence_json`
- `registrar`: `registrable_domain`, `registrar_json`, `other_role_entities_json`, `nameservers_json`, DNS evidence
- `contacts`: `registrable_domain`, `entity_path`, `entity_handle`, `roles_json`, `property_name`, `property_params_json`, `property_value`, `entity_json`, `redacted_json`
- `hosting`: `query_name`, `canonical_names_json`, `ip_address`, `network_name`, `network_handle`, `network_type`, `country`, `entities_json`, `origin_status=unknown`, `dnssec_status=not_validated`
- `technology`: `final_url`, `http_status`, `headers_json`, `html_evidence_json`, `technologies_json`, `origin_status=unknown`, `dnssec_status=not_validated`

Machine CSV preserves raw values. `--excel` prefixes display cells beginning with `=`, `+`, `-`, `@`, tab, CR, LF, or full-width variants with an apostrophe. Exact JSON fields remain suitable for lossless import. Spreadsheet behavior is not universal.

## Status and error behavior

- `registered`: authoritative RDAP returned a domain object
- `not_found`: authoritative RDAP returned `404`; not a recommendation to register a name
- `unknown`: missing RDAP coverage, timeout, policy refusal, malformed data, or unsupported result
- `rate_limited`: `429`; `Retry-After` is retained and that origin stops for the run
- `blocked_url`: private/special target, userinfo, unsupported scheme/port, or unsafe redirect
- `budget_exceeded`: row or network-operation cap reached; valid partial CSV is written
- `resource_limited`: response, MIME, or another resource bound was exceeded
- `invalid_input`: malformed domain/URL or bare public suffix

## Limitations and risks

- RDAP coverage varies. Missing coverage is `unknown`, not nonexistence. No WHOIS fallback is included
- PSL/bootstrap caches are limited to 24 hours. A stale cache is labeled; without PSL, a two-label heuristic is used and marked `unavailable`
- Registrar, reseller, registry, DNS operator, network registrant, and web host are different roles
- Redacted/proxied contacts cannot be recovered. Public contact data still needs purpose, lawful-basis review, retention, and access controls
- CDN/WAF/shared infrastructure hides the application origin. IP registration is not geolocation or ownership proof
- HTTP headers and HTML signatures can be absent or spoofed; technology output is evidence, not an inventory or vulnerability assessment
- Plain DNS is marked `not_validated`; no DNSSEC validation is claimed
- Default limits: 1,000 rows, 2,000 operations, 1 worker, 15 s/request, 64 KiB HTML, 100 headers, 3 redirects. PSL/IANA/RDAP documents have a separate 4 MiB cap
- No rate or implementation can guarantee that an IP will never be blocked. Stop on `429` and rerun later explicitly

## Troubleshooting

- **Missing dependencies**: run the setup command; wrappers stop before network access
- **Output exists**: choose a new path or use `--force`; original input is never overwritten
- **No RDAP service**: result is `unknown`; perform a manual registry/provider lookup
- **Rate limited**: preserve `Retry-After` and rerun later; no automatic retry occurs
- **Private URL blocked**: use only public HTTP/HTTPS targets on ports 80/443 without userinfo
- **Invalid legacy encoding**: specify `--input-encoding` explicitly; no silent replacement occurs
