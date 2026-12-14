import argparse, email.parser, email.policy, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import diagnostic_common as common

ATOM_PATTERN = re.compile(r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*$")
ENHANCED_PATTERN = re.compile(r'\b([245]\.\d{1,3}\.\d{1,3})\b')
SMTP_PATTERN = re.compile(r'\b([245]\d{2})\b')
EMAIL_PATTERN = re.compile(r"([A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")

class EmailTools:
  def __init__(self, max_requests=common.DEFAULT_MAX_REQUESTS, timeout=common.DEFAULT_TIMEOUT, delay_seconds=1.0):
    self.budget = common.RequestBudget(max_requests=max_requests, delay_seconds=delay_seconds)
    self.dns = common.DnsClient(lifetime=min(timeout, 5), budget=self.budget)

  def validate_email(self, value):
    trimmed = common.normalize_text(value)
    retVal = {'normalized_email': trimmed, 'domain': '', 'syntax_status': 'invalid_format', 'notes': ''}
    if not trimmed:
      retVal['notes'] = 'Address is empty'
      return retVal
    if re.search(r'[\x00-\x1f\x7f]', trimmed):
      retVal['notes'] = 'Address contains a control character'
      return retVal
    if re.search(r'[<>()]', trimmed):
      retVal.update(syntax_status='review_syntax', notes='Display-name or comment syntax needs review')
      return retVal
    separator = trimmed.rfind('@')
    if separator < 1 or separator == len(trimmed) - 1:
      retVal['notes'] = 'A nonempty local part and domain are required'
      return retVal
    local_part = trimmed[:separator]
    domain_part = trimmed[separator + 1:]
    if '[' in domain_part or ']' in domain_part:
      retVal.update(syntax_status='review_syntax', notes='Domain-literal syntax needs review')
      return retVal
    if any(ord(char) > 127 for char in local_part):
      retVal.update(syntax_status='review_syntax', notes='Non-ASCII local part requires SMTPUTF8 support review')
      return retVal
    if '"' in local_part or '\\' in local_part:
      retVal.update(syntax_status='review_syntax', notes='Quoted or escaped local part needs review')
      return retVal
    if '@' in local_part or len(local_part) > 64:
      retVal['notes'] = 'Local part has multiple @ separators or exceeds 64 characters'
      return retVal
    try:
      ascii_domain = common.normalize_domain(domain_part)
    except common.DiagnosticError as error:
      retVal['notes'] = error.reason
      return retVal
    retVal['domain'] = ascii_domain
    retVal['normalized_email'] = local_part + '@' + ascii_domain
    if len(retVal['normalized_email']) > 254:
      retVal['notes'] = 'Normalized address exceeds 254 characters'
      return retVal
    if len(ascii_domain.split('.')) < 2:
      retVal.update(syntax_status='review_syntax', notes='Single-label domain needs routing review')
      return retVal
    if not ATOM_PATTERN.fullmatch(local_part):
      retVal['notes'] = 'Local part has invalid characters, edge dots, or consecutive dots'
      return retVal
    retVal['syntax_status'] = 'plausible'
    retVal['notes'] = 'Syntax is plausible; mailbox existence is not checked'
    return retVal

  def mail_route(self, domain):
    mx = self.dns.query(domain, 'MX')
    evidence = {'mx': mx}
    if mx['status'] == 'nxdomain':
      return {'domain_status': 'domain_not_found', 'mx_json': common.json_text(mx['records']), 'route_evidence_json': common.json_text(evidence)}
    if mx['status'] == 'review_dns':
      return {'domain_status': 'review_dns', 'mx_json': common.json_text(mx['records']), 'route_evidence_json': common.json_text(evidence)}
    if mx['status'] == 'nodata':
      addresses = self.dns.addresses(domain)
      evidence['addresses'] = addresses
      if addresses['addresses']:
        return {'domain_status': 'implicit_mail_route', 'mx_json': '[]', 'route_evidence_json': common.json_text(evidence)}
      if any(result['status'] == 'review_dns' for result in addresses['statuses'].values()):
        return {'domain_status': 'review_dns', 'mx_json': '[]', 'route_evidence_json': common.json_text(evidence)}
      return {'domain_status': 'no_mail_route', 'mx_json': '[]', 'route_evidence_json': common.json_text(evidence)}
    root_records = []
    targets = []
    malformed = False
    for record in mx['records']:
      exchange = record.get('exchange', '').rstrip('.').lower()
      preference = record.get('preference')
      if preference is None:
        malformed = True
      if exchange in ('', '.'):
        root_records.append(record)
      elif not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*', exchange):
        malformed = True
      elif exchange not in targets:
        targets.append(exchange)
    if len(mx['records']) == 1 and len(root_records) == 1 and root_records[0].get('preference') == 0 and not malformed:
      return {'domain_status': 'domain_accepts_no_mail', 'mx_json': common.json_text(mx['records']), 'route_evidence_json': common.json_text(evidence)}
    if root_records or malformed:
      return {'domain_status': 'review_configuration', 'mx_json': common.json_text(mx['records']), 'route_evidence_json': common.json_text(evidence)}
    route_found = False
    route_unknown = False
    evidence['targets'] = {}
    for target in targets:
      addresses = self.dns.addresses(target)
      evidence['targets'][target] = addresses
      if addresses['addresses']:
        route_found = True
      if any(result['status'] == 'review_dns' for result in addresses['statuses'].values()):
        route_unknown = True
    if route_found:
      status = 'mail_route_found'
    elif route_unknown:
      status = 'review_dns'
    else:
      status = 'no_mail_route'
    return {'domain_status': status, 'mx_json': common.json_text(mx['records']), 'route_evidence_json': common.json_text(evidence)}

  def run_email_exists(self, row, seen):
    validation = self.validate_email(row['value'])
    duplicate_key = validation['normalized_email'] or row['value']
    duplicate_of = seen.get(duplicate_key, '')
    if not duplicate_of: seen[duplicate_key] = row['line_number']
    route = {'domain_status': 'review_syntax', 'mx_json': '[]', 'route_evidence_json': '{}'}
    if validation['syntax_status'] == 'plausible':
      route = self.mail_route(validation['domain'])
    retVal = common.make_row(row['value'], row['line_number'], route['domain_status'], validation['notes'], route, '', '')
    retVal.update(normalized_email=validation['normalized_email'], domain=validation['domain'], syntax_status=validation['syntax_status'], is_duplicate=bool(duplicate_of), duplicate_of_line=duplicate_of, mx_json=route['mx_json'], route_evidence_json=route['route_evidence_json'], mailbox_status='unknown', notes=validation['notes'])
    return retVal

  def classify_status(self, enhanced_status, smtp_code, diagnostic):
    class_value = enhanced_status[0] if enhanced_status else smtp_code[0] if smtp_code else ''
    delivery_class = {'2': 'success', '4': 'temporary', '5': 'permanent'}.get(class_value, 'unknown')
    detail = enhanced_status or ''
    exact = {
      '1.1': ('recipient_or_policy', 'Verify recipient spelling and receiving policy; do not infer mailbox absence'),
      '1.2': ('recipient_domain', 'Review recipient domain and DNS/mail routing'),
      '1.3': ('invalid_syntax', 'Correct recipient address syntax'),
      '1.6': ('recipient_moved', 'Request a current address from the recipient'),
      '1.7': ('sender_syntax', 'Correct sender address syntax'),
      '1.8': ('sender_domain', 'Review sender domain and return-path routing'),
      '1.10': ('recipient_null_mx', 'Recipient domain declares no mail; use an alternate contact channel'),
      '2.1': ('mailbox_disabled', 'Ask recipient/administrator to re-enable the mailbox'),
      '2.2': ('mailbox_full', 'Retry later or ask recipient to free quota'),
      '2.3': ('message_too_large', 'Reduce message size and retry'),
      '3.1': ('mail_system', 'Review destination mail-system status and logs'),
      '4.1': ('rate_or_content', 'Review sending rate and content policy'),
      '4.2': ('network_or_connection', 'Retry later and review network connectivity'),
      '4.3': ('routing', 'Review mail routing and relay configuration'),
      '4.4': ('protocol', 'Review SMTP protocol compatibility'),
      '4.5': ('mail_system', 'Review destination mail system'),
      '4.6': ('content', 'Review message content and attachment policy'),
      '4.7': ('policy_or_auth', 'Review sender authentication and receiver policy'),
      '5.0': ('authentication', 'Review SPF, DKIM, and DMARC configuration'),
      '7.1': ('policy', 'Review sender/receiver policy and block reason'),
      '7.2': ('content', 'Review content and attachment policy'),
      '7.3': ('security', 'Review TLS, certificate, and security policy'),
      '7.4': ('protocol', 'Review SMTP protocol and feature support'),
      '7.7': ('authentication', 'Review sender authentication and signing'),
      '7.8': ('authentication', 'Review sender authentication and signing'),
      '7.20': ('authentication', 'Review SPF, DKIM, and DMARC alignment'),
      '7.27': ('sender_null_mx', 'Do not send from a domain that publishes Null MX')
    }
    category = 'unknown'
    action = 'Preserve the original diagnostic and review provider logs'
    confidence = 'low'
    if detail:
      parts = detail.split('.')
      key = '.'.join(parts[1:]) if len(parts) == 3 else ''
      if key in exact:
        category, action = exact[key]
        confidence = 'medium' if key in ('1.1', '4.1', '7.1') else 'high'
      elif len(parts) == 3:
        category = {1: 'address', 2: 'mailbox', 3: 'mail_system', 4: 'network', 5: 'protocol', 6: 'content', 7: 'policy', 8: 'authentication'}.get(parts[1], 'unknown')
    elif diagnostic:
      lowered = diagnostic.lower()
      if 'greylist' in lowered or 'try again later' in lowered:
        category = 'temporary_policy'
        action = 'Retry later; do not treat as invalid'
        confidence = 'medium'
    if delivery_class == 'temporary' and category == 'unknown':
      action = 'Retry later; preserve original diagnostic'
    elif delivery_class == 'permanent' and category == 'unknown':
      action = 'Review recipient/sender configuration and provider logs before retry'
    return {'delivery_class': delivery_class, 'category': category, 'suspected_cause': category, 'confidence': confidence, 'recommended_action': action, 'status_registry_version': '2026-12-08'}

  def parse_eml(self, message_path, base_dir):
    base = base_dir.resolve()
    candidate = (base / message_path).resolve() if not pathlib.Path(message_path).is_absolute() else pathlib.Path(message_path).resolve()
    if not candidate.is_relative_to(base):
      raise common.DiagnosticError('input_blocked', 'Message path is outside the input directory')
    if not candidate.is_file() or candidate.stat().st_size > 2 * 1024 * 1024:
      raise common.DiagnosticError('input_blocked', 'Message is missing or exceeds 2 MiB')
    data = candidate.read_bytes()
    message = email.parser.BytesParser(policy=email.policy.default).parsebytes(data)
    text_parts = []
    part_count = [0]
    def collect(part, depth=0):
      if depth > 10:
        raise common.DiagnosticError('parse_review', 'MIME nesting exceeds 10')
      part_count[0] += 1
      if part_count[0] > 100:
        raise common.DiagnosticError('parse_review', 'MIME parts exceed 100')
      content_type = part.get_content_type()
      for key, value in part.items():
        if key.lower() in ('final-recipient', 'original-recipient', 'action', 'status', 'diagnostic-code', 'reporting-mta', 'remote-mta', 'original-envelope-id', 'disposition', 'last-attempt-date', 'final-log-id', 'x-failed-recipients'):
          text_parts.append(f'{key}: {value}')
      if content_type in ('message/delivery-status', 'text/plain'):
        payload = part.get_payload(decode=True)
        if payload is not None:
          charset = part.get_content_charset() or 'utf-8'
          try:
            text_parts.append(payload.decode(charset)[:65536])
          except UnicodeError as error:
            raise common.DiagnosticError('parse_review', f'Cannot decode MIME part with {charset}: {error}')
      if part.is_multipart():
        for child in part.get_payload():
          collect(child, depth + 1)
    collect(message)
    return {'text': '\n'.join(text_parts), 'authentication_results': message.get_all('Authentication-Results', []), 'from': message.get('From', ''), 'defects': [str(defect) for defect in getattr(message, 'defects', [])]}

  def sender_authentication(self, sender_domain):
    if not sender_domain:
      return {}
    spf = self.dns.query(sender_domain, 'TXT')
    dmarc = self.dns.query('_dmarc.' + sender_domain, 'TXT')
    return {'spf': spf, 'dmarc': dmarc}

  def dsn_blocks(self, diagnostic):
    matches = list(re.finditer(r'Final-Recipient:\s*(?:rfc822;\s*)?([^\r\n]+)', diagnostic, re.IGNORECASE))
    if len(matches) < 2: return []
    retVal = []
    for index, match in enumerate(matches):
      end = matches[index + 1].start() if index + 1 < len(matches) else len(diagnostic)
      block = diagnostic[match.start():end]
      status_match = re.search(r'Status:\s*([245]\.\d{1,3}\.\d{1,3})', block, re.IGNORECASE)
      retVal.append((match.group(1).strip(), status_match.group(1) if status_match else '', block))
    return retVal

  def run_diagnose(self, row, input_dir, allow_blocks=True):
    raw = row['raw_fields']
    diagnostic = raw.get('diagnostic') or row['value']
    parsed = raw.get('_parsed_message', {'authentication_results': [], 'from': '', 'defects': []})
    message_path = raw.get('message_path', '')
    if message_path or row['value'].lower().endswith('.eml'):
      parsed = self.parse_eml(message_path or row['value'], input_dir)
      diagnostic = parsed['text']
    if not diagnostic:
      retVal = common.make_row(row['value'], row['line_number'], 'unknown', 'No diagnostic evidence supplied', {'delivery_evidence': 'not_observed'}, '', 'no_evidence')
      retVal.update(delivery_class='unknown', category='no_evidence', suspected_cause='no_evidence', confidence='low', recommended_action='Review provider logs or a separate wanted confirmation', original_diagnostic='', authenticity='not_verified')
      return retVal
    if allow_blocks:
      blocks = self.dsn_blocks(diagnostic)
      if blocks:
        retVal = []
        for recipient, enhanced_status, block in blocks:
          block_raw = dict(raw)
          block_raw.pop('message_path', None)
          block_raw['_parsed_message'] = parsed
          block_raw['recipient'] = recipient
          block_raw['diagnostic'] = block
          retVal.append(self.run_diagnose({'value': block, 'line_number': row['line_number'], 'raw_fields': block_raw}, input_dir, allow_blocks=False))
        return retVal
    enhanced_match = ENHANCED_PATTERN.search(diagnostic)
    smtp_match = SMTP_PATTERN.search(diagnostic)
    enhanced_status = enhanced_match.group(1) if enhanced_match else ''
    smtp_code = smtp_match.group(1) if smtp_match else ''
    classification = self.classify_status(enhanced_status, smtp_code, diagnostic)
    recipient = raw.get('recipient') or raw.get('email', '')
    if not recipient:
      match = EMAIL_PATTERN.search(diagnostic)
      recipient = match.group(1) if match else ''
    recipient_domain = recipient.rsplit('@', 1)[-1] if '@' in recipient else ''
    route = {'domain_status': 'not_evaluated', 'mx_json': '[]', 'route_evidence_json': '{}'}
    if recipient_domain:
      try:
        recipient_domain = common.normalize_domain(recipient_domain)
        route = self.mail_route(recipient_domain)
      except common.DiagnosticError:
        route = {'domain_status': 'invalid_domain', 'mx_json': '[]', 'route_evidence_json': '{}'}
    sender_domain = raw.get('sender_domain', '')
    if not sender_domain and parsed.get('from'):
      match = EMAIL_PATTERN.search(parsed['from'])
      if match: sender_domain = match.group(1).rsplit('@', 1)[-1]
    authentication = self.sender_authentication(common.normalize_domain(sender_domain)) if sender_domain else {}
    evidence = {'route': route, 'authentication': authentication, 'parser_defects': parsed['defects'], 'authentication_results': parsed['authentication_results'], 'enhanced_status': enhanced_status, 'smtp_code': smtp_code}
    retVal = common.make_row(row['value'], row['line_number'], classification['delivery_class'], classification['category'], evidence, '', '')
    retVal.update(recipient=recipient, recipient_domain=recipient_domain, smtp_code=smtp_code, enhanced_status=enhanced_status, delivery_class=classification['delivery_class'], category=classification['category'], suspected_cause=classification['suspected_cause'], confidence=classification['confidence'], recommended_action=classification['recommended_action'], original_diagnostic=diagnostic, authenticity='not_verified', status_registry_version=classification['status_registry_version'], route_status=route['domain_status'], route_evidence_json=route['route_evidence_json'], authentication_evidence_json=common.json_text(authentication))
    return retVal

def process_rows(rows, tools, operation, max_records, input_dir):
  retVal = []
  seen = {}
  for index, row in enumerate(rows):
    if index >= max_records:
      retVal.append(common.make_row(row['value'], row['line_number'], 'budget_exceeded', f'Row budget exceeded: {max_records}', {}, '', 'row_limit'))
      continue
    try:
      if operation == 'exists':
        retVal.append(tools.run_email_exists(row, seen))
      else:
        result = tools.run_diagnose(row, input_dir)
        if isinstance(result, list):
          retVal.extend(result)
        else:
          retVal.append(result)
    except common.BudgetExceeded as error:
      if error.scope == 'origin':
        retVal.append(common.make_row(row['value'], row['line_number'], 'rate_limited', error.reason, {}, '', 'origin_rate_limit'))
        continue
      retVal.append(common.make_row(row['value'], row['line_number'], error.status, error.reason, {}, '', 'request_budget'))
      for remaining in rows[index + 1:]:
        retVal.append(common.make_row(remaining['value'], remaining['line_number'], 'budget_exceeded', error.reason, {}, '', 'request_budget'))
      break
    except common.DiagnosticError as error:
      retVal.append(common.make_row(row['value'], row['line_number'], error.status, error.reason, {}, '', 'diagnostic_error'))
    except Exception as error:
      retVal.append(common.make_row(row['value'], row['line_number'], 'unknown', f'{type(error).__name__}: {error}', {}, '', 'unexpected_error'))
  return retVal

def build_parser():
  parser = argparse.ArgumentParser(description='Safe bulk email routing and supplied-delivery diagnostics without SMTP')
  parser.add_argument('operation', choices=['exists', 'diagnose'])
  parser.add_argument('--input-file', required=True)
  parser.add_argument('--output-file', required=True)
  parser.add_argument('--input-encoding', default='utf-8-sig')
  parser.add_argument('--force', action='store_true')
  parser.add_argument('--excel', action='store_true')
  parser.add_argument('--max-records', type=int, default=common.DEFAULT_MAX_RECORDS)
  parser.add_argument('--max-requests', type=int, default=common.DEFAULT_MAX_REQUESTS)
  parser.add_argument('--timeout-seconds', type=int, default=common.DEFAULT_TIMEOUT)
  parser.add_argument('--delay-seconds', type=float, default=1.0)
  return parser

def main(argv=None):
  arguments = build_parser().parse_args(argv)
  try:
    preference = ['email', 'recipient'] if arguments.operation == 'exists' else ['diagnostic', 'message_path', 'recipient', 'email']
    rows = common.read_input_rows(arguments.input_file, arguments.input_encoding, preference)
    common.validate_output_path(arguments.output_file, arguments.input_file, arguments.force)
    tools = EmailTools(arguments.max_requests, arguments.timeout_seconds, arguments.delay_seconds)
    output_rows = process_rows(rows, tools, arguments.operation, arguments.max_records, pathlib.Path(arguments.input_file).resolve().parent)
    common.write_csv_rows(arguments.output_file, output_rows, arguments.input_file, arguments.force, arguments.excel)
    print(f"Wrote operation='{arguments.operation}' rows={len(output_rows)} output='{arguments.output_file}'")
    return 0
  except common.DiagnosticError as error:
    print(f'{error.status}: {error.reason}', file=sys.stderr)
    return 2

if __name__ == '__main__':
  sys.exit(main())
