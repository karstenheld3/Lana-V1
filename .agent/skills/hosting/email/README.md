# Email Routing and Delivery Diagnostics

Bulk syntax/mail-route screening and supplied delivery-failure analysis. Python implementation plus PowerShell wrapper. **No SMTP connections, recipient enumeration, test messages, or catch-all probes.**

## Setup

- Python 3.11+
- Dependencies: `python -m pip install -r requirements.txt` from the hosting skill folder
- PowerShell 5.1+ or PowerShell 7+
- Optional: set `HOSTING_PYTHON` to a specific Python executable when multiple environments exist
- Input files use explicit encoding; default `utf-8-sig` accepts UTF-8 with/without BOM. Legacy files require `--input-encoding`

## Operations

- `exists` - Screens address syntax, duplicates, and domain mail routing; mailbox remains `unknown`
- `diagnose` - Parses supplied TXT/CSV diagnostics and `.eml` files, enhanced status codes, recipient routing, and sender-authentication context

## Input

TXT: one email address or raw diagnostic per line. CSV columns recognized: `recipient`, `email`, `diagnostic`, `message_path`, `sender_domain`, `domain`, `url`. `message_path` must remain inside the input file's directory and each message is limited to 2 MiB.

Example addresses:

```text
person@example.com
person+project@example.org
```

Example diagnostic CSV:

```csv
recipient,diagnostic,sender_domain
person@example.com,"550 5.1.1 User unknown",example.org
```

## Python usage

```powershell
python .\email\email_tools.py exists --input-file .\emails.txt --output-file .\email-routing.csv
python .\email\email_tools.py diagnose --input-file .\diagnostics.csv --output-file .\delivery-analysis.csv --excel
```

## PowerShell usage

```powershell
.\email\Invoke-EmailTools.ps1 -Operation exists -InputFile .\emails.txt -OutputFile .\email-routing.csv
.\email\Invoke-EmailTools.ps1 -Operation diagnose -InputFile .\diagnostics.csv -OutputFile .\delivery-analysis.csv -Excel
```

Optional parameters for both interfaces:

- `--force` / `-Force`: replace an existing report; never replaces input
- `--excel` / `-Excel`: UTF-8 BOM and apostrophe-prefixed display cells
- `--max-records` / `-MaxRecords`: default 1,000 rows
- `--max-requests` / `-MaxRequests`: default 2,000 operations
- `--timeout-seconds` / `-TimeoutSeconds`: default 15
- `--delay-seconds` / `-DelaySeconds`: default 1 second per origin

## Output contracts

Every CSV includes `line_number`, `input_value`, `status`, `reason`, `evidence_json`, `source_url`, `checked_at_utc`, `error_type`.

`exists` adds:

- `normalized_email`, `domain`, `syntax_status`, `is_duplicate`, `duplicate_of_line`
- `domain_status` (as `status`), `mx_json`, `route_evidence_json`
- `mailbox_status=unknown`, `notes`

`diagnose` adds:

- `recipient`, `recipient_domain`, `smtp_code`, `enhanced_status`
- `delivery_class`: `success`, `temporary`, `permanent`, or `unknown`
- `category` / `suspected_cause`, `confidence`, `recommended_action`
- `original_diagnostic`, `authenticity=not_verified`, `status_registry_version`
- `route_status`, `route_evidence_json`, `authentication_evidence_json`

Machine CSV preserves raw values. `--excel` sanitizes display cells beginning with `=`, `+`, `-`, `@`, tab, CR, LF, or full-width variants using an apostrophe. Exact JSON fields remain suitable for lossless import. Spreadsheet behavior is not universal.

## Interpretation and limitations

- Plausible syntax and a DNS route do not prove a mailbox, identity, ownership, permission, engagement, or final delivery
- MX is queried first. A/AAAA fallback applies only when MX is absent; broken explicit MX is never repaired with a website address
- Valid Null MX means no mail. Mixed Null MX is `review_configuration`
- Catch-all, forwarding, deferred filtering, greylisting, tarpitting, and policy replies make SMTP verification unreliable; this module does not use SMTP
- `5.1.1` can mean nonexistent or blocked recipient: category is `recipient_or_policy`, not proof of absence
- Unknown/vendor codes preserve class/subject and original text rather than receiving invented meanings
- SPF/DKIM/DMARC assess sender identities and alignment, not recipient mailboxes or message quality
- Supplied bounces and authentication headers are unverified and may be edited. Current DNS may differ from the original delivery time
- No bounce, no reply, and no read receipt do not prove delivery or undeliverability
- MIME is limited to 2 MiB, 100 parts, and depth 10. Attachments are never executed or opened by path
- Temporary DNS failures are not permanent invalidity and are not cached as permanent negatives
- Public contact/message data needs purpose, lawful-basis review, retention, and access controls; sensitive values are not printed to console
- No rate or implementation can guarantee that an IP will never be blocked. Stop on `429` and rerun later explicitly

## Troubleshooting

- **Missing dependencies**: run the setup command; wrappers stop before network access
- **Output exists**: choose a new path or use `--force`; original input is never overwritten
- **Unsupported address form**: `review_syntax` means manual review or SMTPUTF8/display/quoted support is needed, not categorical invalidity
- **DNS review**: timeout, refusal, SERVFAIL, or resolver failure means uncertain; rerun later explicitly
- **Rate limited**: preserve `Retry-After` and stop that origin for the run
- **Message blocked**: keep `message_path` inside the input directory, below 2 MiB, with at most 100 parts and depth 10
- **Invalid legacy encoding**: specify `--input-encoding` explicitly; no silent replacement occurs
