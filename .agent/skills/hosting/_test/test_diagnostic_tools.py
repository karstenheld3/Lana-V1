import copy, csv, http.server, importlib.util, io, json, os, pathlib, shutil, socket, ssl, subprocess, sys, threading, unittest.mock, urllib.parse
import pytest
import diagnostic_common as common
import domains.domain_tools as domain_tools

EMAIL_MODULE_PATH = pathlib.Path(__file__).resolve().parent.parent / 'email/email_tools.py'
EMAIL_MODULE_SPEC = importlib.util.spec_from_file_location('hosting_email_tools', EMAIL_MODULE_PATH)
email_tools = importlib.util.module_from_spec(EMAIL_MODULE_SPEC)
EMAIL_MODULE_SPEC.loader.exec_module(email_tools)

PSL_URL = 'https://publicsuffix.org/list/public_suffix_list.dat'
DNS_URL = 'https://data.iana.org/rdap/dns.json'
IPV4_URL = 'https://data.iana.org/rdap/ipv4.json'
IPV6_URL = 'https://data.iana.org/rdap/ipv6.json'

def response(status, body=b'', url='', headers=None, json_value=None, reason=''):
  if isinstance(body, str): body = body.encode('utf-8')
  retVal = {'status': status, 'reason': reason, 'headers': headers or {'content-type': ['application/rdap+json']}, 'body': body, 'url': url, 'charset': 'utf-8', 'error_type': ''}
  if json_value is not None: retVal['json'] = json_value
  return retVal

class FakeHttp:
  def __init__(self, routes):
    self.routes = routes
    self.calls = []

  def get(self, url):
    self.calls.append(url)
    host = urllib.parse.urlsplit(url).hostname
    if hasattr(self, 'budget'): self.budget.allow(host)
    if url not in self.routes: raise common.DiagnosticError('unknown', f'Unexpected URL: {url}')
    result = copy.deepcopy(self.routes[url])
    if result['status'] == 429 and hasattr(self, 'budget'):
      self.budget.rate_limit(host, '; '.join(result['headers'].get('retry-after', [])))
    return result

  def get_json(self, url):
    return self.get(url)

class FakeDns:
  def __init__(self, routes):
    self.routes = routes
    self.calls = []
    self.network_calls = []

  def query(self, name, rdtype):
    self.calls.append((name, rdtype))
    if (name, rdtype) not in self.routes: raise AssertionError(f'Unexpected DNS query: {name} {rdtype}')
    if not hasattr(self, 'cache'): self.cache = {}
    if (name, rdtype) not in self.cache:
      self.network_calls.append((name, rdtype))
      self.cache[(name, rdtype)] = copy.deepcopy(self.routes[(name, rdtype)])
    return copy.deepcopy(self.cache[(name, rdtype)])

  def addresses(self, name):
    retVal = {'addresses': [], 'statuses': {}, 'canonical_names': []}
    for rdtype in ('A', 'AAAA'):
      result = self.query(name, rdtype)
      retVal['statuses'][rdtype] = result
      if result['status'] == 'success': retVal['addresses'].extend(result['records'])
      if result['canonical_name'] != name: retVal['canonical_names'].append(result['canonical_name'])
    return retVal

def dns_result(status='success', records=None, canonical_name=''):
  return {'status': status, 'records': records or [], 'canonical_name': canonical_name, 'error_type': ''}

def domain_document():
  registrar = {'objectClassName': 'entity', 'handle': 'REG-1', 'roles': ['registrar'], 'publicIds': [{'type': 'IANA Registrar ID', 'identifier': '1'}], 'vcardArray': ['vcard', [['version', {}, 'text', '4.0'], ['fn', {}, 'text', 'Example Registrar']]]}
  registrant = {'objectClassName': 'entity', 'handle': 'REG-2', 'roles': ['registrant'], 'vcardArray': ['vcard', [['version', {}, 'text', '4.0'], ['fn', {}, 'text', 'Privacy Proxy'], ['email', {'type': 'work'}, 'text', 'contact@example.net'], ['x-custom', {'type': 'work'}, 'text', '=1+1']]]}
  registrant['redacted'] = [{'name': {'type': 'email'}, 'type': 'empty'}]
  registrant['entities'] = [{'objectClassName': 'entity', 'handle': 'TECH-1', 'roles': ['technical'], 'vcardArray': ['vcard', [['version', {}, 'text', '4.0'], ['tel', {'type': 'work'}, 'uri', 'tel:+1-555-555-1234']]]}]
  return {'objectClassName': 'domain', 'ldhName': 'example.com', 'entities': [registrar, registrant], 'nameservers': [{'ldhName': 'ns1.example.net'}], 'redacted': [{'name': {'type': 'email'}, 'type': 'removal'}]}

def routes():
  return {
    PSL_URL: response(200, 'com\nco.uk\n*.ck\n!www.ck\n', PSL_URL, {'content-type': ['text/plain']}),
    DNS_URL: response(200, json.dumps({'services': [[['com', 'net'], ['https://rdap.test/']]]}), DNS_URL),
    IPV4_URL: response(200, json.dumps({'services': [[['93.184.216.0/24'], ['https://iprdap.test/']], [['104.18.0.0/16'], ['https://iprdap.test/']]]}), IPV4_URL),
    IPV6_URL: response(200, json.dumps({'services': []}), IPV6_URL),
    'https://rdap.test/domain/example.com': response(200, url='https://rdap.test/domain/example.com', json_value=domain_document()),
    'https://rdap.test/domain/missing.com': response(404, url='https://rdap.test/domain/missing.com', json_value={'errorCode': 404}),
    'https://rdap.test/domain/rate.com': response(429, url='https://rdap.test/domain/rate.com', json_value={'errorCode': 429}, headers={'content-type': ['application/rdap+json'], 'retry-after': ['120']}),
    'https://iprdap.test/ip/93.184.216.34': response(200, url='https://iprdap.test/ip/93.184.216.34', json_value={'name': 'NET-ONE', 'handle': 'NET-1', 'type': 'ALLOCATION', 'country': 'ZZ', 'entities': []}),
    'https://iprdap.test/ip/104.18.26.120': response(200, url='https://iprdap.test/ip/104.18.26.120', json_value={'name': 'NET-TWO', 'handle': 'NET-2', 'type': 'ASSIGNMENT', 'country': 'YY', 'entities': []})
  }

def domain_tool(tmp_path, dns_routes=None, http_routes=None):
  tool = domain_tools.DomainTools(tmp_path, delay_seconds=0)
  tool.http = FakeHttp(http_routes or routes())
  tool.http.budget = tool.budget
  tool.rdap.http_client = tool.http
  tool.dns = FakeDns(dns_routes or {
    ('example.com', 'A'): dns_result(records=['93.184.216.34'], canonical_name='example.com'),
    ('example.com', 'AAAA'): dns_result(status='nodata', canonical_name='example.com'),
    ('example.com', 'MX'): dns_result(records=[{'preference': 10, 'exchange': 'mail.example.net'}], canonical_name='example.com'),
    ('mail.example.net', 'A'): dns_result(records=['104.18.26.120'], canonical_name='mail.example.net'),
    ('mail.example.net', 'AAAA'): dns_result(status='nodata', canonical_name='mail.example.net'),
    ('example.net', 'A'): dns_result(records=['104.18.26.120'], canonical_name='example.net'),
    ('example.net', 'AAAA'): dns_result(status='nodata', canonical_name='example.net')
  })
  tool.budget.delay_seconds = 0
  return tool

def email_tool(dns_routes):
  tool = email_tools.EmailTools(delay_seconds=0)
  tool.dns = FakeDns(dns_routes)
  return tool

def test_tc01_input_output_unicode_csv(tmp_path):
  source = tmp_path / 'input.csv'
  source.write_text('url\nhttps://example.com\n=1+1\n', encoding='utf-8-sig')
  rows = common.read_input_rows(source)
  assert rows[1]['value'] == '=1+1'
  destination = tmp_path / 'report.csv'
  common.write_csv_rows(destination, [common.make_row('Café ő 東京 €', 1, 'public_contact', 'ok', {'nested': '=1+1'})], source, excel=True)
  assert destination.read_bytes().startswith(b'\xef\xbb\xbf')
  with open(destination, encoding='utf-8-sig', newline='') as stream:
    values = list(csv.DictReader(stream))
  assert values[0]['input_value'] == 'Café ő 東京 €'
  assert values[0]['evidence_json'].startswith('{')

def test_tc02_empty_input_header_only(tmp_path):
  source = tmp_path / 'empty.txt'
  source.write_text('\n\n', encoding='utf-8')
  rows = common.read_input_rows(source)
  assert rows == []
  destination = tmp_path / 'empty.csv'
  common.write_csv_rows(destination, rows, source)
  assert destination.read_text(encoding='utf-8').strip() == '"line_number","input_value","status","reason","evidence_json","source_url","checked_at_utc","error_type"'

def test_tc03_invalid_input_column(tmp_path):
  source = tmp_path / 'bad.csv'
  source.write_text('name,city\nAlice,Paris\n', encoding='utf-8')
  with pytest.raises(common.DiagnosticError, match='CSV must contain'):
    common.read_input_rows(source)

def test_tc04_output_collision_and_force(tmp_path):
  source = tmp_path / 'input.txt'
  source.write_text('example.com\n', encoding='utf-8')
  with pytest.raises(common.DiagnosticError, match='Input and output paths must differ'):
    common.validate_output_path(source, source)
  destination = tmp_path / 'report.csv'
  destination.write_text('original', encoding='utf-8')
  with pytest.raises(common.DiagnosticError, match='Output exists'):
    common.validate_output_path(destination, source)
  common.write_csv_rows(destination, [common.make_row('example.com', 1)], source, force=True)
  assert destination.read_text(encoding='utf-8').startswith('"line_number"')

def test_tc05_excel_prefixes():
  for prefix in common.DANGEROUS_PREFIXES:
    assert common.excel_cell(prefix + 'value') == "'" + prefix + 'value'
  assert common.excel_cell('safe') == 'safe'

def test_tc06_row_and_request_budgets(tmp_path):
  rows = [{'value': str(index), 'line_number': index, 'raw_fields': {}} for index in range(2)]
  tool = domain_tool(tmp_path)
  output = domain_tools.process_rows(rows, tool, 'technology', 1)
  assert output[1]['status'] == 'budget_exceeded'
  budget = common.RequestBudget(max_requests=1, delay_seconds=0)
  budget.allow('example.com')
  with pytest.raises(common.BudgetExceeded):
    budget.allow('example.com')

def test_tc07_rate_limit_stops_origin():
  budget = common.RequestBudget(delay_seconds=0)
  budget.rate_limit('rdap.test', '120')
  assert 'rdap.test' in budget.blocked_origins
  assert budget.retry_after_by_origin['rdap.test'] == '120'
  with pytest.raises(common.BudgetExceeded):
    budget.allow('rdap.test')

def test_tc08_bootstrap_miss(tmp_path):
  local_routes = routes()
  local_routes[DNS_URL] = response(200, json.dumps({'services': []}), DNS_URL)
  tool = domain_tool(tmp_path, http_routes=local_routes)
  result = tool.rdap.domain('example.com')
  assert result['status'] == 'unknown'
  assert result['error_type'] == 'rdap_unsupported'
  local_routes[DNS_URL] = response(200, json.dumps({'services': [[['com'], ['http://rdap.test/']]]}), DNS_URL)
  insecure_tool = domain_tool(tmp_path / 'insecure', http_routes=local_routes)
  insecure = insecure_tool.rdap.domain('example.com')
  assert insecure['status'] == 'unknown'
  assert insecure['error_type'] == 'rdap_insecure'

def test_tc09_authoritative_404(tmp_path):
  tool = domain_tool(tmp_path)
  result = tool.rdap.domain('missing.com')
  assert result['status'] == 'not_found'

def test_tc10_public_suffix_patterns():
  rules = common.parse_psl('com\nco.uk\n*.ck\n!www.ck\n')
  assert common.registrable_domain('www.example.com', rules)[0] == 'example.com'
  assert common.registrable_domain('example.co.uk', rules)[0] == 'example.co.uk'
  assert common.registrable_domain('foo.ck', rules)[0] == 'foo.ck'
  assert common.registrable_domain('www.ck', rules)[0] == 'www.ck'
  assert common.registrable_domain('a.www.ck', rules)[0] == 'a.www.ck'
  with pytest.raises(common.DiagnosticError):
    common.registrable_domain('co.uk', rules)

def test_tc11_registrar_and_nameservers(tmp_path):
  tool = domain_tool(tmp_path)
  result = tool.run_registrar({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  registrars = json.loads(result['registrar_json'])
  others = json.loads(result['other_role_entities_json'])
  assert registrars[0]['handle'] == 'REG-1'
  assert any(entity['handle'] == 'REG-2' for entity in others)
  assert json.loads(result['nameservers_json']) == ['ns1.example.net']

def test_tc12_contacts_all_fields(tmp_path):
  tool = domain_tool(tmp_path)
  rows = tool.contact_rows({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  properties = {(row['entity_handle'], row['property_name']) for row in rows}
  assert ('REG-2', 'x-custom') in properties
  assert ('TECH-1', 'tel') in properties
  custom = next(row for row in rows if row['property_name'] == 'x-custom')
  assert json.loads(custom['property_value']) == '=1+1'
  redaction = json.loads(custom['redacted_json'])
  assert redaction['domain'][0]['type'] == 'removal'
  assert redaction['entity'][0]['type'] == 'empty'

def test_tc13_registration_and_dns_separate(tmp_path):
  tool = domain_tool(tmp_path)
  result = tool.run_exists({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  assert result['status'] == 'registered'
  assert result['dns_status'] == 'resolved'
  assert result['registrable_domain'] == 'example.com'

def test_tc14_hosting_multiple_networks(tmp_path):
  dns_routes = {
    ('example.com', 'A'): dns_result(records=['93.184.216.34', '104.18.26.120'], canonical_name='example.com'),
    ('example.com', 'AAAA'): dns_result(status='nodata', canonical_name='example.com')
  }
  tool = domain_tool(tmp_path, dns_routes=dns_routes)
  rows = tool.run_hosting({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  assert len(rows) == 2
  assert {row['network_name'] for row in rows} == {'NET-ONE', 'NET-TWO'}
  assert all(row['origin_status'] == 'unknown' for row in rows)

def test_tc15_technology_signatures(tmp_path):
  tool = domain_tool(tmp_path)
  local_routes = routes()
  local_routes['https://example.com/'] = response(200, '<html><head><meta name="generator" content="WordPress 6.5"><script src="/wp-content/app.js"></script></head></html>', 'https://example.com/', {'content-type': ['text/html'], 'server': ['nginx'], 'x-powered-by': ['PHP/8.2'], 'via': ['1.1 proxy'], 'set-cookie': ['secret-session']})
  local_routes['https://xn--bcher-kva.example/'] = response(200, '<html></html>', 'https://xn--bcher-kva.example/', {'content-type': ['text/html']})
  tool.http = FakeHttp(local_routes)
  tool.http.budget = tool.budget
  tool.rdap.http_client = tool.http
  row = tool.run_technology({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  duplicate = tool.run_technology({'value': 'example.com', 'line_number': 2, 'raw_fields': {}})
  assert duplicate['line_number'] == 2
  assert len(tool.http.calls) == 1
  technologies = json.loads(row['technologies_json'])
  assert 'WordPress 6.5' in technologies
  assert 'nginx' in technologies
  assert 'WordPress' in technologies
  assert technologies['1.1 proxy']['confidence'] == 'low'
  assert row['origin_status'] == 'unknown'
  assert json.loads(row['headers_json'])['set-cookie'] == ['[redacted]']
  idn_row = tool.run_technology({'value': 'bücher.example', 'line_number': 3, 'raw_fields': {}})
  assert idn_row['final_url'] == 'https://xn--bcher-kva.example/'

def test_tc16_dnssec_not_validated(tmp_path):
  tool = domain_tool(tmp_path)
  rows = tool.run_hosting({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  row = rows[0]
  assert row['dnssec_status'] == 'not_validated'
  bogus = domain_tool(tmp_path, {('example.com', 'A'): dns_result(status='review_dns', canonical_name='example.com'), ('example.com', 'AAAA'): dns_result(status='review_dns', canonical_name='example.com')})
  rows = bogus.run_hosting({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  assert rows[0]['status'] == 'review_dns'

def test_tc17_private_addresses_blocked():
  client = common.PinnedHttpClient()
  for address in ('127.0.0.1', '169.254.169.254', '::ffff:127.0.0.1', '64:ff9b::a9fe:a9fe'):
    with pytest.raises(common.DiagnosticError, match='No allowed public address'):
      client.resolve_public_addresses(address, 80)

class QuietHandler(http.server.BaseHTTPRequestHandler):
  def do_GET(self):
    if self.path == '/redirect':
      self.send_response(302)
      self.send_header('Location', 'http://169.254.169.254/')
      self.end_headers()
      return
    body = b'<html><head><meta name="generator" content="WordPress 6.5"></head><body>ok</body></html>'
    if self.path == '/large': body = b'x' * 2048
    self.send_response(200)
    self.send_header('Content-Type', 'text/html; charset=utf-8')
    self.send_header('Server', 'nginx')
    self.send_header('Content-Length', str(len(body)))
    self.end_headers()
    self.wfile.write(body)

  def log_message(self, format, *args):
    return

def run_server(handler=QuietHandler, tls_context=None):
  server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
  if tls_context: server.socket = tls_context.wrap_socket(server.socket, server_side=True)
  thread = threading.Thread(target=server.serve_forever, daemon=True)
  thread.start()
  return server, thread

def stop_server(server, thread):
  server.shutdown()
  server.server_close()
  thread.join(timeout=5)

def test_tc18_private_redirect_blocked():
  server, thread = run_server()
  try:
    client = common.PinnedHttpClient(allow_private=True)
    with pytest.raises(common.DiagnosticError, match='No allowed public address'):
      client.get(f'http://127.0.0.1:{server.server_port}/redirect')
  finally:
    stop_server(server, thread)

def test_tc19_single_resolution_and_pinning():
  calls = []
  def fake_getaddrinfo(host, port, family, protocol):
    calls.append((host, port, family, protocol))
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', port))]
  client = common.PinnedHttpClient(timeout=0.01)
  with unittest.mock.patch('socket.getaddrinfo', new=fake_getaddrinfo), unittest.mock.patch('socket.create_connection', side_effect=OSError('simulated offline')):
    result = client.get('http://example.com/')
  assert result['status'] == 'unknown'
  assert len(calls) == 1

def make_test_certificate(tmp_path):
  shell = shutil.which('pwsh') or shutil.which('powershell')
  assert shell, 'PowerShell is required to generate the local test certificate'
  command = "$certificate = New-SelfSignedCertificate -DnsName 'example.com' -CertStoreLocation 'Cert:\\CurrentUser\\My'; " \
    "$public = $certificate.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert); " \
    "$private = $certificate.PrivateKey.ExportPkcs8PrivateKey(); " \
    "function Write-Pem([string]$Path, [string]$Label, [byte[]]$Bytes) { " \
    "$base64 = [Convert]::ToBase64String($Bytes); $lines = @(); for ($index = 0; $index -lt $base64.Length; $index += 64) { $lines += $base64.Substring($index, [Math]::Min(64, $base64.Length - $index)) }; " \
    "$text = \"-----BEGIN $Label-----`n\" + ($lines -join \"`n\") + \"`n-----END $Label-----`n\"; [System.IO.File]::WriteAllText($Path, $text, [System.Text.UTF8Encoding]::new($false)) }; " \
    "Write-Pem -Path (Join-Path $PWD 'example-com.crt') -Label 'CERTIFICATE' -Bytes $public; " \
    "Write-Pem -Path (Join-Path $PWD 'example-com.key') -Label 'PRIVATE KEY' -Bytes $private"
  result = run_process([shell, '-NoProfile', '-Command', command], cwd=tmp_path)
  assert result.returncode == 0, result.stderr
  assert (tmp_path / 'example-com.crt').is_file()
  assert (tmp_path / 'example-com.key').is_file()
  return tmp_path

def test_tc20_tls_original_hostname(tmp_path):
  cert_folder = make_test_certificate(tmp_path)
  context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
  context.load_cert_chain(str(cert_folder / 'example-com.crt'), str(cert_folder / 'example-com.key'))
  server, thread = run_server(tls_context=context)
  def fake_getaddrinfo(host, port, family, protocol):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', port))]
  client = common.PinnedHttpClient(allow_private=True, ssl_context=ssl.create_default_context(cafile=str(cert_folder / 'example-com.crt')))
  try:
    with unittest.mock.patch('socket.getaddrinfo', new=fake_getaddrinfo):
      result = client.get(f'https://example.com:{server.server_port}/')
    assert result['status'] == 200
    wrong_client = common.PinnedHttpClient(allow_private=True, ssl_context=ssl.create_default_context(cafile=str(cert_folder / 'example-com.crt')))
    with unittest.mock.patch('socket.getaddrinfo', new=fake_getaddrinfo):
      wrong = wrong_client.get(f'https://wrong.example:{server.server_port}/')
    assert wrong['status'] == 'unknown'
  finally:
    stop_server(server, thread)

def test_tc21_response_limit():
  server, thread = run_server()
  try:
    client = common.PinnedHttpClient(allow_private=True, max_body=16)
    result = client.get(f'http://127.0.0.1:{server.server_port}/large')
    assert result['status'] == 'resource_limited'
    assert len(result['body']) == 16
  finally:
    stop_server(server, thread)

def test_tc22_email_syntax():
  tool = email_tool({})
  assert tool.validate_email('person+tag@example.com')['syntax_status'] == 'plausible'
  assert tool.validate_email('user@bücher.example')['domain'] == 'xn--bcher-kva.example'
  assert tool.validate_email('jörg@example.com')['syntax_status'] == 'review_syntax'
  assert tool.validate_email('"quoted"@example.com')['syntax_status'] == 'review_syntax'
  assert tool.validate_email('Name <person@example.com>')['syntax_status'] == 'review_syntax'
  assert tool.validate_email('not-an-email')['syntax_status'] == 'invalid_format'

def test_tc23_mail_routes():
  routes = {
    ('example.com', 'MX'): dns_result(status='nodata', canonical_name='example.com'),
    ('example.com', 'A'): dns_result(records=['93.184.216.34'], canonical_name='example.com'),
    ('example.com', 'AAAA'): dns_result(status='nodata', canonical_name='example.com'),
    ('null.example', 'MX'): dns_result(records=[{'preference': 0, 'exchange': ''}], canonical_name='null.example'),
    ('mixed.example', 'MX'): dns_result(records=[{'preference': 0, 'exchange': ''}, {'preference': 10, 'exchange': 'mail.example.net'}], canonical_name='mixed.example'),
    ('mixed.example', 'A'): dns_result(records=['93.184.216.34'], canonical_name='mixed.example'),
    ('mixed.example', 'AAAA'): dns_result(status='nodata', canonical_name='mixed.example'),
    ('broken.example', 'MX'): dns_result(records=[{'preference': 10, 'exchange': 'broken.example.net'}], canonical_name='broken.example'),
    ('broken.example.net', 'A'): dns_result(status='nodata', canonical_name='broken.example.net'),
    ('broken.example.net', 'AAAA'): dns_result(status='nodata', canonical_name='broken.example.net'),
    ('missing.example', 'MX'): dns_result(status='nxdomain', canonical_name='missing.example')
  }
  tool = email_tool(routes)
  assert tool.mail_route('example.com')['domain_status'] == 'implicit_mail_route'
  assert tool.mail_route('null.example')['domain_status'] == 'domain_accepts_no_mail'
  assert tool.mail_route('mixed.example')['domain_status'] == 'review_configuration'
  assert tool.mail_route('broken.example')['domain_status'] == 'no_mail_route'
  assert tool.mail_route('missing.example')['domain_status'] == 'domain_not_found'

def test_tc24_duplicate_domain_cache():
  routes = {}
  for index in range(12):
    domain = f'domain{index}.example'
    routes[(domain, 'MX')] = dns_result(records=[{'preference': 10, 'exchange': 'mail.example.net'}], canonical_name=domain)
  routes[('mail.example.net', 'A')] = dns_result(records=['104.18.26.120'], canonical_name='mail.example.net')
  routes[('mail.example.net', 'AAAA')] = dns_result(status='nodata', canonical_name='mail.example.net')
  tool = email_tool(routes)
  seen = {}
  for index in range(200):
    domain = f'domain{index % 12}.example'
    tool.run_email_exists({'value': f'person{index}@{domain}', 'line_number': index + 1, 'raw_fields': {}}, seen)
  mx_queries = [call for call in tool.dns.network_calls if call[1] == 'MX']
  assert len(mx_queries) == 12
  assert len(seen) == 200

def test_tc25_status_classification():
  tool = email_tool({})
  temporary = tool.classify_status('4.2.2', '450', 'Mailbox full')
  permanent = tool.classify_status('5.2.2', '550', 'Mailbox full')
  ambiguous = tool.classify_status('5.1.1', '550', 'User unknown')
  unknown = tool.classify_status('5.9.99', '550', 'Vendor detail')
  missing = tool.classify_status('', '', 'No diagnostic')
  assert temporary['delivery_class'] == 'temporary'
  assert permanent['delivery_class'] == 'permanent'
  assert ambiguous['category'] == 'recipient_or_policy'
  assert unknown['category'] == 'unknown'
  assert missing['delivery_class'] == 'unknown'

def test_tc26_dsn_multiple_recipients(tmp_path):
  routes = {
    ('example.com', 'MX'): dns_result(status='nodata', canonical_name='example.com'),
    ('example.com', 'A'): dns_result(records=['93.184.216.34'], canonical_name='example.com'),
    ('example.com', 'AAAA'): dns_result(status='nodata', canonical_name='example.com'),
    ('example.org', 'MX'): dns_result(records=[{'preference': 10, 'exchange': 'mail.example.net'}], canonical_name='example.org'),
    ('example.org', 'A'): dns_result(status='nodata', canonical_name='example.org'),
    ('example.org', 'AAAA'): dns_result(status='nodata', canonical_name='example.org'),
    ('mail.example.net', 'A'): dns_result(records=['104.18.26.120'], canonical_name='mail.example.net'),
    ('mail.example.net', 'AAAA'): dns_result(status='nodata', canonical_name='mail.example.net'),
    ('example.org', 'TXT'): dns_result(records=['v=spf1 -all'], canonical_name='example.org'),
    ('_dmarc.example.org', 'TXT'): dns_result(records=['v=DMARC1; p=reject;'], canonical_name='_dmarc.example.org')
  }
  tool = email_tool(routes)
  eml = ('From: Sender <sender@example.org>\r\n'
         'Authentication-Results: mx.example; spf=pass; dkim=fail\r\n'
         'MIME-Version: 1.0\r\n'
         'Content-Type: multipart/report; report-type=delivery-status; boundary="XYZ"\r\n\r\n'
         '--XYZ\r\n'
         'Content-Type: message/delivery-status\r\n\r\n'
         'Reporting-MTA: dns; relay.example\r\n'
         'Remote-MTA: dns; destination.example\r\n'
         'Final-Recipient: rfc822; person@example.com\r\n'
         'Action: failed\r\n'
         'Status: 4.2.2\r\n'
         'Diagnostic-Code: smtp; 450 mailbox full\r\n\r\n'
         'Final-Recipient: rfc822; other@example.com\r\n'
         'Action: failed\r\n'
         'Status: 5.1.1\r\n'
         'Diagnostic-Code: smtp; 550 user unknown\r\n'
         '--XYZ--\r\n')
  (tmp_path / 'bounce.eml').write_bytes(eml.encode('utf-8'))
  results = tool.run_diagnose({'value': 'bounce.eml', 'line_number': 1, 'raw_fields': {'message_path': 'bounce.eml', 'sender_domain': 'example.org'}}, tmp_path)
  assert len(results) == 2
  assert results[0]['delivery_class'] == 'temporary'
  assert results[0]['recipient'] == 'person@example.com'
  assert results[1]['delivery_class'] == 'permanent', [(row['recipient'], row['enhanced_status'], row['delivery_class']) for row in results]
  assert results[1]['recipient'] == 'other@example.com'
  assert results[0]['status_registry_version'] == '2026-12-08'
  assert 'spf' in json.loads(results[0]['authentication_evidence_json'])

def test_tc27_mime_limits_and_paths(tmp_path):
  tool = email_tool({})
  nested = 'Content-Type: message/rfc822\r\n\r\n' * 11 + 'Content-Type: text/plain\r\n\r\nbody'
  (tmp_path / 'nested.eml').write_bytes(nested.encode('utf-8'))
  with pytest.raises(common.DiagnosticError, match='MIME nesting exceeds 10'):
    tool.parse_eml('nested.eml', tmp_path)
  with pytest.raises(common.DiagnosticError, match='outside the input directory'):
    tool.parse_eml('../outside.eml', tmp_path)
  (tmp_path / 'large.eml').write_bytes(b'x' * (2 * 1024 * 1024 + 1))
  with pytest.raises(common.DiagnosticError, match='exceeds 2 MiB'):
    tool.parse_eml('large.eml', tmp_path)

def test_tc28_no_diagnostic_is_unknown():
  tool = email_tool({})
  row = tool.run_diagnose({'value': '', 'line_number': 1, 'raw_fields': {'diagnostic': ''}}, pathlib.Path('.'))
  assert row['delivery_class'] == 'unknown'
  assert row['authenticity'] == 'not_verified'

def available_shells():
  retVal = []
  for name in ('pwsh', 'powershell'):
    path = shutil.which(name)
    if path: retVal.append(path)
  return retVal

def run_process(arguments, env=None, cwd=None):
  environment = dict(os.environ)
  environment['PYTHONUTF8'] = '1'
  environment['PYTHONIOENCODING'] = 'utf-8'
  if env: environment.update(env)
  return subprocess.run(arguments, capture_output=True, encoding='utf-8', env=environment, cwd=cwd, check=False)

def test_tc29_powershell_parser():
  shells = available_shells()
  assert shells, 'No PowerShell runtime found'
  for shell in shells:
    for script in ('domains/Invoke-DomainTools.ps1', 'email/Invoke-EmailTools.ps1'):
      path = str(pathlib.Path(__file__).resolve().parent.parent / script)
      result = run_process([shell, '-NoProfile', '-Command', f"[System.Management.Automation.PSParser]::Tokenize((Get-Content -LiteralPath '{path}' -Raw), [ref]$null) | Out-Null"])
      assert result.returncode == 0, f'{shell} parser failed for {script}: {result.stderr}'

def test_tc30_wrapper_offline_outputs(tmp_path):
  shells = available_shells()
  assert shells, 'No PowerShell runtime found'
  python = os.environ.get('HOSTING_PYTHON', sys.executable)
  domains_input = tmp_path / 'domains.txt'
  domains_input.write_text('bad_domain\n', encoding='utf-8')
  email_input = tmp_path / 'emails.txt'
  email_input.write_text('not-an-email\n', encoding='utf-8')
  for shell in shells:
    domain_output = tmp_path / f'domain-{pathlib.Path(shell).stem}.csv'
    email_output = tmp_path / f'email-{pathlib.Path(shell).stem}.csv'
    domain_script = str(pathlib.Path(__file__).resolve().parent.parent / 'domains/Invoke-DomainTools.ps1')
    email_script = str(pathlib.Path(__file__).resolve().parent.parent / 'email/Invoke-EmailTools.ps1')
    domain_result = run_process([shell, '-NoProfile', '-File', domain_script, '-Operation', 'exists', '-InputFile', str(domains_input), '-OutputFile', str(domain_output)], {'HOSTING_PYTHON': python})
    email_result = run_process([shell, '-NoProfile', '-File', email_script, '-Operation', 'exists', '-InputFile', str(email_input), '-OutputFile', str(email_output)], {'HOSTING_PYTHON': python})
    assert domain_result.returncode == 0, domain_result.stderr
    assert email_result.returncode == 0, email_result.stderr
    assert 'invalid_input' in domain_output.read_text(encoding='utf-8-sig')
    assert 'invalid_format' in email_output.read_text(encoding='utf-8-sig')

def test_tc31_dependency_error_is_actionable():
  result = run_process([os.environ.get('HOSTING_PYTHON', 'python'), '-c', 'import module_that_does_not_exist'])
  assert result.returncode != 0
  assert 'ModuleNotFoundError' in result.stderr

def test_tc32_console_has_no_sensitive_values(tmp_path, capsys):
  source = tmp_path / 'emails.txt'
  source.write_text('bad@\n', encoding='utf-8')
  output = tmp_path / 'output.csv'
  result = email_tools.main(['exists', '--input-file', str(source), '--output-file', str(output)])
  captured = capsys.readouterr()
  assert result == 0
  assert 'secret@example.com' not in captured.out + captured.err

def test_tc33_no_smtp_or_evasion_code():
  root = pathlib.Path(__file__).resolve().parent.parent
  text = '\n'.join(path.read_text(encoding='utf-8') for path in (root / 'diagnostic_common.py', root / 'domains/domain_tools.py', root / 'email/email_tools.py'))
  for forbidden in ('smtplib', 'ProxyHandler', 'getproxies', 'RCPT TO', 'VRFY', 'EXPN', 'random recipient'):
    assert forbidden not in text

def test_tc34_documentation_matches_cli():
  root = pathlib.Path(__file__).resolve().parent.parent
  domain_readme = (root / 'domains/README.md').read_text(encoding='utf-8')
  email_readme = (root / 'email/README.md').read_text(encoding='utf-8')
  for parameter in ('--input-file', '--output-file', '--input-encoding', '--force', '--excel', '--max-records', '--max-requests', '--timeout-seconds', '--delay-seconds', '--cache-dir'):
    assert parameter in domain_readme
  for parameter in ('--input-file', '--output-file', '--input-encoding', '--force', '--excel', '--max-records', '--max-requests', '--timeout-seconds', '--delay-seconds'):
    assert parameter in email_readme
  for field in ('mailbox_status=unknown', 'origin_status=unknown', 'dnssec_status=not_validated', 'authenticity=not_verified'):
    assert field in domain_readme or field in email_readme

def test_tc35_live_registration_contacts(tmp_path):
  if not os.environ.get('HOSTING_LIVE_TESTS'): pytest.skip('Live tests disabled')
  tool = domain_tools.DomainTools(os.environ.get('HOSTING_TEST_CACHE', str(tmp_path / 'cache')))
  registration = tool.registration('example.com')
  assert registration['status'] in ('registered', 'unknown', 'rate_limited')
  contacts = tool.contact_rows({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  assert contacts
  assert contacts[0]['status'] in ('public_contact', 'no_public_contact', 'registered', 'unknown', 'rate_limited')

def test_tc36_live_hosting_technology(tmp_path):
  if not os.environ.get('HOSTING_LIVE_TESTS'): pytest.skip('Live tests disabled')
  tool = domain_tools.DomainTools(os.environ.get('HOSTING_TEST_CACHE', str(tmp_path / 'cache')))
  hosting = tool.run_hosting({'value': 'example.com', 'line_number': 1, 'raw_fields': {}})
  assert hosting
  assert hosting[0]['origin_status'] == 'unknown'
  technology = tool.run_technology({'value': 'https://example.com/', 'line_number': 1, 'raw_fields': {}})
  assert technology['status'] in ('fetched', 'unknown', 'rate_limited', 'resource_limited')

def test_tc37_live_email_route():
  if not os.environ.get('HOSTING_LIVE_TESTS'): pytest.skip('Live tests disabled')
  tool = email_tools.EmailTools()
  result = tool.run_email_exists({'value': 'person@example.com', 'line_number': 1, 'raw_fields': {}}, {})
  assert result['mailbox_status'] == 'unknown'
  assert result['status'] in ('mail_route_found', 'implicit_mail_route', 'no_mail_route', 'domain_accepts_no_mail', 'review_dns', 'review_configuration')

def test_tc38_rate_limit_fixture(tmp_path):
  tool = domain_tool(tmp_path)
  result = tool.rdap.domain('rate.com')
  assert result['status'] == 'rate_limited'
  with pytest.raises(common.BudgetExceeded):
    tool.rdap.domain('rate.com')
