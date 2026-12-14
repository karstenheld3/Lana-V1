import argparse, copy, pathlib, re, sys, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import diagnostic_common as common

class DomainTools:
  def __init__(self, cache_dir, max_requests=common.DEFAULT_MAX_REQUESTS, timeout=common.DEFAULT_TIMEOUT, delay_seconds=1.0):
    self.cache_dir = pathlib.Path(cache_dir)
    self.budget = common.RequestBudget(max_requests=max_requests, delay_seconds=delay_seconds)
    self.dns = common.DnsClient(lifetime=min(timeout, 5), budget=self.budget)
    self.http = common.PinnedHttpClient(timeout=timeout, max_body=64 * 1024, budget=self.budget)
    self.rdap_http = common.PinnedHttpClient(timeout=timeout, max_body=4 * 1024 * 1024, budget=self.budget)
    self.rdap = common.RdapClient(self.rdap_http, self.cache_dir)
    self.psl_rules = None
    self.psl_status = 'not_loaded'
    self.registration_cache = {}
    self.technology_cache = {}

  def load_psl(self):
    if self.psl_rules is not None:
      return
    try:
      self.psl_rules, document = self.rdap.psl()
      self.psl_status = 'stale' if document['stale'] else 'current'
    except common.DiagnosticError:
      self.psl_rules = None
      self.psl_status = 'unavailable'

  def registrable(self, value):
    host = common.normalize_domain(value)
    self.load_psl()
    if self.psl_rules is not None:
      registrable, public_suffix = common.registrable_domain(host, self.psl_rules)
      return host, registrable, public_suffix
    labels = host.split('.')
    if len(labels) < 2:
      raise common.DiagnosticError('invalid_input', 'Single-label domain cannot be evaluated')
    return host, '.'.join(labels[-2:]), labels[-1]

  def registration(self, value):
    host, registrable, public_suffix = self.registrable(value)
    cache_key = (registrable, public_suffix, self.psl_status)
    if cache_key not in self.registration_cache:
      response = self.rdap.domain(registrable)
      response.update(registrable_domain=registrable, public_suffix=public_suffix, psl_status=self.psl_status)
      self.registration_cache[cache_key] = response
    retVal = copy.deepcopy(self.registration_cache[cache_key])
    retVal['query_name'] = host
    return retVal

  def dns_evidence(self, value):
    host = common.normalize_domain(value)
    evidence = self.dns.addresses(host)
    statuses = evidence['statuses']
    if any(result['status'] == 'nxdomain' for result in statuses.values()):
      status = 'nxdomain'
    elif evidence['addresses']:
      status = 'resolved'
    elif any(result['status'] == 'review_dns' for result in statuses.values()):
      status = 'review_dns'
    else:
      status = 'nodata'
    return host, status, evidence

  def run_exists(self, row):
    registration = self.registration(row['value'])
    host, dns_status, dns_evidence = self.dns_evidence(row['value'])
    retVal = common.make_row(row['value'], row['line_number'], registration['status'], registration['reason'], registration, registration.get('source_url', ''), registration.get('error_type', ''))
    retVal.update(query_name=host, registrable_domain=registration['registrable_domain'], public_suffix=registration['public_suffix'], psl_status=registration['psl_status'], dns_status=dns_status, dns_evidence_json=common.json_text(dns_evidence))
    return retVal

  def run_registrar(self, row):
    registration = self.registration(row['value'])
    retVal = common.make_row(row['value'], row['line_number'], registration['status'], registration['reason'], registration, registration.get('source_url', ''), registration.get('error_type', ''))
    document = registration.get('json') or {}
    registrars = []
    other_entities = []
    for entity in self.walk_entities(document):
      roles = entity.get('roles', [])
      if 'registrar' in roles:
        registrars.append(entity)
      else:
        other_entities.append(entity)
    nameservers = []
    for nameserver in document.get('nameservers', []):
      if nameserver.get('ldhName'): nameservers.append(nameserver['ldhName'])
    _, dns_status, dns_evidence = self.dns_evidence(row['value'])
    retVal.update(registrable_domain=registration['registrable_domain'], registrar_json=common.json_text(registrars), other_role_entities_json=common.json_text(other_entities), nameservers_json=common.json_text(nameservers), dns_status=dns_status, dns_evidence_json=common.json_text(dns_evidence))
    return retVal

  def contact_rows(self, row):
    registration = self.registration(row['value'])
    if registration['status'] != 'registered':
      retVal = common.make_row(row['value'], row['line_number'], registration['status'], registration['reason'], registration, registration.get('source_url', ''), registration.get('error_type', ''))
      retVal.update(registrable_domain=registration['registrable_domain'], entity_path='', entity_handle='', roles_json='[]', property_name='', property_params_json='{}', property_value='', entity_json='{}', redacted_json=common.json_text({'domain': (registration.get('json') or {}).get('redacted', []), 'entity': []}))
      return [retVal]
    retVal = []
    domain_redaction = (registration.get('json') or {}).get('redacted', [])
    for entity_path, entity in enumerate(self.walk_entities(registration.get('json') or {})):
      handle = entity.get('handle', '')
      roles = entity.get('roles', [])
      vcard = entity.get('vcardArray')
      if not vcard or len(vcard) < 2:
        output_row = common.make_row(row['value'], row['line_number'], 'no_public_contact', 'Entity has no public vCard', entity, registration.get('source_url', ''), '')
        output_row.update(registrable_domain=registration['registrable_domain'], entity_path=entity_path, entity_handle=handle, roles_json=common.json_text(roles), property_name='', property_params_json='{}', property_value='', entity_json=common.json_text(entity), redacted_json=common.json_text({'domain': domain_redaction, 'entity': entity.get('redacted', [])}))
        retVal.append(output_row)
        continue
      for property_item in vcard[1]:
        property_name = property_item[0] if len(property_item) > 0 else ''
        property_params = property_item[1] if len(property_item) > 1 else {}
        property_value = property_item[3] if len(property_item) > 3 else None
        output_row = common.make_row(row['value'], row['line_number'], 'public_contact', 'Public RDAP entity property', property_item, registration.get('source_url', ''), '')
        output_row.update(registrable_domain=registration['registrable_domain'], entity_path=entity_path, entity_handle=handle, roles_json=common.json_text(roles), property_name=property_name, property_params_json=common.json_text(property_params), property_value=common.json_text(property_value), entity_json=common.json_text(entity), redacted_json=common.json_text({'domain': domain_redaction, 'entity': entity.get('redacted', [])}))
        retVal.append(output_row)
    if not retVal:
      output_row = common.make_row(row['value'], row['line_number'], 'no_public_contact', 'RDAP response has no public entities', registration.get('json') or {}, registration.get('source_url', ''), '')
      output_row.update(registrable_domain=registration['registrable_domain'], entity_path='', entity_handle='', roles_json='[]', property_name='', property_params_json='{}', property_value='', entity_json='{}', redacted_json=common.json_text({'domain': domain_redaction, 'entity': []}))
      retVal.append(output_row)
    return retVal

  def walk_entities(self, document, depth=0):
    if depth > 10: return []
    retVal = []
    for entity in document.get('entities', []):
      if len(retVal) >= 100: break
      retVal.append(entity)
      retVal.extend(self.walk_entities(entity, depth + 1))
    return retVal[:100]

  def run_hosting(self, row):
    host, dns_status, dns_evidence = self.dns_evidence(row['value'])
    public_addresses = []
    for address in dns_evidence['addresses']:
      if common.is_public_ip(address) and address not in public_addresses:
        public_addresses.append(address)
    if not public_addresses:
      status = 'blocked_url' if dns_evidence['addresses'] else dns_status
      retVal = common.make_row(row['value'], row['line_number'], status, 'No public IP address available for hosting attribution', dns_evidence, '', 'public_ip_required')
      retVal.update(query_name=host, canonical_names_json=common.json_text(dns_evidence['canonical_names']), dnssec_status='not_validated', origin_status='unknown', ip_address='', network_name='', network_handle='', network_type='', country='', entities_json='{}')
      return [retVal]
    retVal = []
    for address in public_addresses:
      response = self.rdap.ip(address)
      network = response.get('json') or {}
      output_row = common.make_row(row['value'], row['line_number'], response['status'], response['reason'], response, response.get('source_url', ''), response.get('error_type', ''))
      output_row.update(query_name=host, canonical_names_json=common.json_text(dns_evidence['canonical_names']), dnssec_status='not_validated', origin_status='unknown', ip_address=address, network_name=network.get('name', ''), network_handle=network.get('handle', ''), network_type=network.get('type', ''), country=network.get('country', ''), entities_json=common.json_text(network.get('entities', [])))
      retVal.append(output_row)
    return retVal

  def technology_signatures(self, headers, html):
    retVal = {}
    def add(name, evidence, confidence):
      if name not in retVal: retVal[name] = {'evidence': [], 'confidence': confidence}
      retVal[name]['evidence'].append(evidence)
    server = '; '.join(headers.get('server', []))
    powered = '; '.join(headers.get('x-powered-by', []))
    via = '; '.join(headers.get('via', []))
    if server: add(server, 'Server header', 'medium')
    if powered: add(powered, 'X-Powered-By header', 'medium')
    if via: add(via, 'Via header', 'low')
    if headers.get('cf-ray'): add('Cloudflare', 'CF-Ray header', 'medium')
    if headers.get('x-vercel-id'): add('Vercel', 'x-vercel-id header', 'high')
    if headers.get('x-nf-request-id'): add('Netlify', 'x-nf-request-id header', 'high')
    if headers.get('x-github-request-id'): add('GitHub Pages', 'x-github-request-id header', 'medium')
    generator = re.search(r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)["\']', html, re.IGNORECASE)
    if generator: add(generator.group(1), 'HTML generator meta', 'high')
    if 'wp-content' in html or 'wp-includes' in html: add('WordPress', 'WordPress asset path', 'medium')
    if '/_next/static' in html or '__NEXT_DATA__' in html: add('Next.js', 'Next.js asset/data marker', 'high')
    if 'data-reactroot' in html or 'data-reactid' in html: add('React', 'React root marker', 'medium')
    if 'ng-version' in html: add('Angular', 'ng-version marker', 'high')
    if re.search(r'data-v-[0-9a-f]{6,}', html): add('Vue.js', 'Vue scoped attribute', 'medium')
    if 'Joomla!' in html: add('Joomla', 'Joomla marker', 'high')
    if 'Drupal' in html: add('Drupal', 'Drupal marker', 'high')
    return retVal

  def safe_headers(self, headers):
    retVal = {}
    sensitive = {'set-cookie', 'authorization', 'proxy-authorization', 'www-authenticate', 'x-api-key', 'x-auth-token', 'x-session-id'}
    for key, values in headers.items():
      retVal[key] = ['[redacted]'] if key.lower() in sensitive else values
    return retVal

  def redacted_url(self, url):
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path or '/', '[redacted]' if parts.query else '', ''))

  def run_technology(self, row):
    value = row['value'].strip()
    if '://' not in value: value = 'https://' + value
    parts = urllib.parse.urlsplit(value)
    if parts.username or parts.password:
      raise common.DiagnosticError('blocked_url', 'URL userinfo is not allowed')
    if parts.hostname and not re.fullmatch(r'[0-9a-fA-F:.]+', parts.hostname):
      ascii_host = common.normalize_domain(parts.hostname)
      port_suffix = f':{parts.port}' if parts.port else ''
      parts = parts._replace(netloc=ascii_host + port_suffix)
    value = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path or '/', parts.query, ''))
    if value in self.technology_cache:
      retVal = copy.deepcopy(self.technology_cache[value])
      retVal['line_number'] = row['line_number']
      retVal['input_value'] = row['value']
      return retVal
    response = self.http.get(value)
    headers = self.safe_headers(response.get('headers', {}))
    html = ''
    if response.get('body'):
      try:
        html = response['body'].decode(response.get('charset') or 'utf-8')
      except UnicodeError:
        html = ''
    technologies = self.technology_signatures(headers, html)
    status = 'fetched' if isinstance(response['status'], int) and 200 <= response['status'] < 400 else 'unknown'
    evidence = {'response_status': response['status'], 'reason': response.get('reason', ''), 'error_type': response.get('error_type', ''), 'headers': headers, 'html_bytes': len(response.get('body', b'')), 'technologies': technologies}
    source_url = self.redacted_url(response.get('url', value))
    retVal = common.make_row(row['value'], row['line_number'], status, response.get('reason', ''), evidence, source_url, response.get('error_type', ''))
    retVal.update(final_url=source_url, http_status=response['status'], headers_json=common.json_text(headers), html_evidence_json=common.json_text({'bytes': len(response.get('body', b'')), 'text_available': bool(html)}), technologies_json=common.json_text(technologies), origin_status='unknown', dnssec_status='not_validated')
    self.technology_cache[value] = retVal
    return retVal

def process_rows(rows, tools, operation, max_records):
  retVal = []
  handlers = {'exists': tools.run_exists, 'registrar': tools.run_registrar, 'contacts': tools.contact_rows, 'hosting': tools.run_hosting, 'technology': tools.run_technology}
  for index, row in enumerate(rows):
    if index >= max_records:
      retVal.append(common.make_row(row['value'], row['line_number'], 'budget_exceeded', f'Row budget exceeded: {max_records}', {}, '', 'row_limit'))
      continue
    try:
      result = handlers[operation](row)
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
  parser = argparse.ArgumentParser(description='Safe bulk domain, hosting, and URL diagnostics without SMTP')
  parser.add_argument('operation', choices=['exists', 'registrar', 'contacts', 'hosting', 'technology'])
  parser.add_argument('--input-file', required=True)
  parser.add_argument('--output-file', required=True)
  parser.add_argument('--input-encoding', default='utf-8-sig')
  parser.add_argument('--force', action='store_true')
  parser.add_argument('--excel', action='store_true')
  parser.add_argument('--max-records', type=int, default=common.DEFAULT_MAX_RECORDS)
  parser.add_argument('--max-requests', type=int, default=common.DEFAULT_MAX_REQUESTS)
  parser.add_argument('--timeout-seconds', type=int, default=common.DEFAULT_TIMEOUT)
  parser.add_argument('--delay-seconds', type=float, default=1.0)
  parser.add_argument('--cache-dir')
  return parser

def main(argv=None):
  arguments = build_parser().parse_args(argv)
  try:
    preference = ['url'] if arguments.operation == 'technology' else ['domain', 'url']
    rows = common.read_input_rows(arguments.input_file, arguments.input_encoding, preference)
    common.validate_output_path(arguments.output_file, arguments.input_file, arguments.force)
    cache_dir = arguments.cache_dir or str(pathlib.Path(arguments.input_file).resolve().parent / '.hosting-cache')
    tools = DomainTools(cache_dir, arguments.max_requests, arguments.timeout_seconds, arguments.delay_seconds)
    output_rows = process_rows(rows, tools, arguments.operation, arguments.max_records)
    common.write_csv_rows(arguments.output_file, output_rows, arguments.input_file, arguments.force, arguments.excel)
    print(f"Wrote operation='{arguments.operation}' rows={len(output_rows)} output='{arguments.output_file}'")
    return 0
  except common.DiagnosticError as error:
    print(f'{error.status}: {error.reason}', file=sys.stderr)
    return 2

if __name__ == '__main__':
  sys.exit(main())
