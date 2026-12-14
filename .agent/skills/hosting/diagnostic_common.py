import csv, datetime, dns.exception, dns.resolver, http.client, idna, io, ipaddress, json, os, pathlib, re, socket, ssl, tempfile, time, unicodedata, urllib.parse

DEFAULT_MAX_RECORDS = 1000
DEFAULT_MAX_REQUESTS = 2000
DEFAULT_TIMEOUT = 15
MAX_INPUT_BYTES = 20 * 1024 * 1024
DANGEROUS_PREFIXES = ('=', '+', '-', '@', '\t', '\r', '\n', '＝', '＋', '－', '＠')
EVIDENCE_FIELDS = ['status', 'reason', 'evidence_json', 'source_url', 'checked_at_utc', 'error_type']

class DiagnosticError(Exception):
  def __init__(self, status, reason):
    super().__init__(reason)
    self.status = status
    self.reason = reason

class BudgetExceeded(DiagnosticError):
  def __init__(self, reason='Request budget exceeded', scope='global', origin=''):
    super().__init__('budget_exceeded', reason)
    self.scope = scope
    self.origin = origin

def utc_now():
  return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')

def json_safe(value):
  if isinstance(value, bytes):
    return f'<{len(value)} bytes>'
  raise TypeError(f'Unsupported JSON value type: {type(value).__name__}')

def json_text(value):
  return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True, default=json_safe)

def normalize_text(value):
  return unicodedata.normalize('NFC', str(value or '').strip())

def normalize_domain(value):
  text = normalize_text(value)
  if '://' in text:
    text = urllib.parse.urlsplit(text).hostname or ''
  else:
    text = text.rsplit('@', 1)[-1]
  text = text.rstrip('.').lower()
  if not text or len(text) > 253 or any(ord(char) > 127 for char in text):
    try:
      text = idna.encode(text, uts46=True, std3_rules=True).decode('ascii').lower()
    except idna.IDNAError as error:
      raise DiagnosticError('invalid_input', f'Invalid internationalized domain: {error}')
  labels = text.split('.')
  for label in labels:
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label):
      raise DiagnosticError('invalid_input', 'Domain has an empty or malformed DNS label')
  return text

def is_public_ip(value):
  try:
    address = ipaddress.ip_address(value.split('%', 1)[0])
  except ValueError:
    return False
  if address.version == 6 and address.ipv4_mapped and not address.ipv4_mapped.is_global:
    return False
  if address.version == 6 and address.packed[:6] == bytes.fromhex('0064ff9b0000'):
    mapped = ipaddress.IPv4Address(address.packed[12:16])
    if not mapped.is_global:
      return False
  if address.version == 6 and address.packed[:6] == bytes.fromhex('0064ff9b0001'):
    mapped = ipaddress.IPv4Address(address.packed[12:16])
    if not mapped.is_global:
      return False
  return bool(address.is_global)

def excel_cell(value):
  text = '' if value is None else str(value)
  if text.startswith(DANGEROUS_PREFIXES):
    return "'" + text
  return text

def make_row(input_value='', line_number=0, status='unknown', reason='', evidence=None, source_url='', error_type=''):
  return {'line_number': line_number, 'input_value': input_value, 'status': status, 'reason': reason, 'evidence_json': json_text(evidence or {}), 'source_url': source_url, 'checked_at_utc': utc_now(), 'error_type': error_type}

def read_input_rows(input_path, input_encoding='utf-8-sig', value_preference=None):
  path = pathlib.Path(input_path)
  if not path.is_file() or path.is_symlink():
    raise DiagnosticError('input_error', f'Input is not a regular local file: {path}')
  if path.stat().st_size > MAX_INPUT_BYTES:
    raise DiagnosticError('input_error', f'Input exceeds {MAX_INPUT_BYTES} bytes: {path}')
  try:
    text = path.read_text(encoding=input_encoding)
  except UnicodeError as error:
    raise DiagnosticError('input_error', f'Cannot decode input with {input_encoding}; choose --input-encoding explicitly: {error}')
  if path.suffix.lower() != '.csv':
    retVal = []
    for line_number, line in enumerate(text.splitlines(), start=1):
      value = normalize_text(line)
      if value: retVal.append({'line_number': line_number, 'value': value, 'raw_fields': {}})
    return retVal
  sample = text[:65536]
  try:
    delimiter = csv.Sniffer().sniff(sample, delimiters=',;\t|').delimiter
  except csv.Error:
    delimiter = ','
  reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
  if not reader.fieldnames:
    raise DiagnosticError('input_error', 'CSV input has no header row')
  aliases = {'domain', 'url', 'email', 'diagnostic', 'message_path', 'sender_domain', 'recipient'}
  present = {name.lower() for name in reader.fieldnames if name}
  if not present.intersection(aliases):
    raise DiagnosticError('input_error', 'CSV must contain domain, url, email, diagnostic, message_path, sender_domain, or recipient column')
  retVal = []
  for line_number, row in enumerate(reader, start=2):
    raw_fields = {str(key).lower(): normalize_text(value) for key, value in row.items() if key is not None}
    value = ''
    for alias in value_preference or ('domain', 'url', 'email', 'recipient', 'diagnostic', 'message_path'):
      for key in raw_fields:
        if key.lower() == alias and raw_fields[key]:
          value = raw_fields[key]
          break
      if value: break
    if value: retVal.append({'line_number': line_number, 'value': value, 'raw_fields': raw_fields})
  return retVal

def validate_output_path(output_path, input_path=None, force=False):
  destination = pathlib.Path(output_path)
  if input_path is not None and destination.absolute() == pathlib.Path(input_path).absolute():
    raise DiagnosticError('output_error', 'Input and output paths must differ')
  if destination.is_symlink() or not destination.parent.is_dir():
    raise DiagnosticError('output_error', 'Output must not be a symlink and its parent directory must exist')
  if destination.exists() and not force:
    raise DiagnosticError('output_error', 'Output exists; choose another path or use --force')
  return destination

def write_csv_rows(output_path, rows, input_path=None, force=False, excel=False):
  destination = validate_output_path(output_path, input_path, force)
  fieldnames = ['line_number', 'input_value']
  for row in rows:
    for key in row:
      if key not in fieldnames and key not in EVIDENCE_FIELDS: fieldnames.append(key)
  fieldnames.extend(EVIDENCE_FIELDS)
  temp_name = None
  try:
    with tempfile.NamedTemporaryFile('w', encoding='utf-8-sig' if excel else 'utf-8', newline='', dir=destination.parent, prefix=destination.name + '.', delete=False) as stream:
      temp_name = stream.name
      writer = csv.DictWriter(stream, fieldnames=fieldnames, quoting=csv.QUOTE_ALL, extrasaction='ignore')
      writer.writeheader()
      for row in rows:
        output_row = {}
        for key in fieldnames:
          value = row.get(key, '')
          output_row[key] = excel_cell(value) if excel else ('' if value is None else str(value))
        writer.writerow(output_row)
    if destination.exists() and not force:
      raise DiagnosticError('output_error', 'Output appeared during processing; choose another path or use --force')
    os.replace(temp_name, destination)
  except Exception:
    if temp_name and os.path.exists(temp_name): os.unlink(temp_name)
    raise
  return destination

class RequestBudget:
  def __init__(self, max_requests=DEFAULT_MAX_REQUESTS, delay_seconds=1.0, clock=time.monotonic, sleeper=time.sleep):
    self.max_requests = max_requests
    self.delay_seconds = delay_seconds
    self.clock = clock
    self.sleeper = sleeper
    self.operations = 0
    self.last_request_by_origin = {}
    self.blocked_origins = set()
    self.retry_after_by_origin = {}

  def allow(self, origin):
    if origin in self.blocked_origins:
      raise BudgetExceeded(f'Origin is blocked for this run: {origin}', scope='origin', origin=origin)
    if self.operations >= self.max_requests:
      raise BudgetExceeded(f'Request budget exceeded: {self.max_requests}', scope='global', origin=origin)
    now = self.clock()
    previous = self.last_request_by_origin.get(origin)
    if previous is not None:
      remaining = self.delay_seconds - (now - previous)
      if remaining > 0: self.sleeper(remaining)
    self.last_request_by_origin[origin] = self.clock()
    self.operations += 1

  def rate_limit(self, origin, retry_after=''):
    self.blocked_origins.add(origin)
    self.retry_after_by_origin[origin] = retry_after

class DnsClient:
  def __init__(self, resolver=None, lifetime=5, budget=None):
    self.resolver = resolver or dns.resolver.Resolver(configure=True)
    self.resolver.lifetime = lifetime
    self.resolver.timeout = min(2, lifetime)
    self.resolver.cache = dns.resolver.LRUCache(max_size=1000)
    self.budget = budget

  def query(self, name, rdtype):
    if self.budget: self.budget.allow(f'dns:{self.resolver.nameservers[0]}')
    retVal = {'status': 'success', 'records': [], 'canonical_name': name, 'error_type': ''}
    try:
      answer = self.resolver.resolve(name, rdtype, raise_on_no_answer=False, search=False)
      if answer.canonical_name: retVal['canonical_name'] = str(answer.canonical_name).rstrip('.')
      if answer.rrset is None:
        retVal['status'] = 'nodata'
        return retVal
      for record in answer:
        if rdtype == 'MX': retVal['records'].append({'preference': record.preference, 'exchange': str(record.exchange).rstrip('.')})
        elif rdtype in ('A', 'AAAA'): retVal['records'].append(record.address)
        elif rdtype in ('CNAME', 'NS'): retVal['records'].append(str(record.target).rstrip('.'))
        elif rdtype == 'TXT': retVal['records'].append(''.join(part.decode('utf-8') for part in record.strings))
        else: retVal['records'].append(str(record))
    except dns.resolver.NXDOMAIN:
      retVal['status'] = 'nxdomain'
    except dns.resolver.NoAnswer:
      retVal['status'] = 'nodata'
    except (dns.exception.Timeout, dns.resolver.NoNameservers) as error:
      retVal.update(status='review_dns', error_type=type(error).__name__)
    except dns.exception.DNSException as error:
      retVal.update(status='review_dns', error_type=type(error).__name__)
    return retVal

  def addresses(self, name):
    retVal = {'addresses': [], 'statuses': {}, 'canonical_names': []}
    for rdtype in ('A', 'AAAA'):
      result = self.query(name, rdtype)
      retVal['statuses'][rdtype] = result
      if result['status'] == 'success': retVal['addresses'].extend(result['records'])
      if result['canonical_name'] != name: retVal['canonical_names'].append(result['canonical_name'])
    return retVal

def read_json_file(path):
  with open(path, 'r', encoding='utf-8-sig') as stream:
    return json.load(stream)

def write_json_file(path, value):
  path = pathlib.Path(path)
  path.parent.mkdir(parents=True, exist_ok=True)
  with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, prefix=path.name + '.', delete=False) as stream:
    temp_name = stream.name
    json.dump(value, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
  os.replace(temp_name, path)

def cached_document(path, url, http_client, max_age=86400):
  path = pathlib.Path(path)
  cached = None
  if path.is_file():
    cached = read_json_file(path)
    age = time.time() - cached['fetched_at_epoch']
    if age <= max_age:
      return {'text': cached['text'], 'stale': False, 'source_url': url, 'error_type': ''}
  try:
    response = http_client.get(url)
    if response['status'] != 200:
      raise DiagnosticError('unknown', f'Cache download failed with HTTP {response.get("status")}: {url}')
    text = response['body'].decode(response.get('charset') or 'utf-8')
    write_json_file(path, {'fetched_at_epoch': int(time.time()), 'text': text})
    return {'text': text, 'stale': False, 'source_url': url, 'error_type': ''}
  except Exception as error:
    if cached is not None:
      return {'text': cached['text'], 'stale': True, 'source_url': url, 'error_type': f'stale_cache:{type(error).__name__}'}
    raise DiagnosticError('unknown', f'No usable cached document for {url}: {error}')

def parse_psl(text):
  rules = {'exact': set(), 'wildcard': set(), 'exception': set()}
  for line in text.splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith('//'): continue
    rule = stripped.split(' ', 1)[0].rstrip('.').lower()
    if rule.startswith('!'):
      rules['exception'].add(rule[1:])
    elif rule.startswith('*.'):
      rules['wildcard'].add(rule[2:])
    else:
      rules['exact'].add(rule)
  return rules

def registrable_domain(host, psl_rules):
  labels = host.split('.')
  best_match = None
  for index in range(len(labels)):
    suffix = '.'.join(labels[index:])
    if suffix in psl_rules['exception']:
      registrable = '.'.join(labels[max(index - 1, 0):])
      public_suffix = '.'.join(registrable.split('.')[1:])
      if not public_suffix:
        raise DiagnosticError('invalid_input', 'Bare public suffix is not a registrable domain')
      return registrable, public_suffix
    match_type = 'exact' if suffix in psl_rules['exact'] else 'wildcard' if suffix in psl_rules['wildcard'] and index > 0 else None
    if match_type and (best_match is None or len(suffix.split('.')) > len(best_match[0].split('.'))):
      best_match = (suffix, index)
  if best_match:
    suffix, index = best_match
    if index == 0:
      raise DiagnosticError('invalid_input', 'Bare public suffix is not a registrable domain')
    return '.'.join(labels[index - 1:]), suffix
  if len(labels) < 2:
    raise DiagnosticError('invalid_input', 'Single-label domain cannot be evaluated as a public registration')
  return '.'.join(labels[-2:]), labels[-1]

class PinnedHttpClient:
  def __init__(self, timeout=DEFAULT_TIMEOUT, max_body=64 * 1024, max_redirects=3, budget=None, ssl_context=None, allow_private=False):
    self.timeout = timeout
    self.max_body = max_body
    self.max_redirects = max_redirects
    self.budget = budget
    self.ssl_context = ssl_context or ssl.create_default_context()
    self.allow_private = allow_private

  def resolve_public_addresses(self, host, port):
    try:
      info = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    except socket.gaierror as error:
      raise DiagnosticError('unknown', f'DNS resolution failed for {host}: {error}')
    addresses = []
    for item in info:
      address = item[4][0]
      is_loopback = ipaddress.ip_address(address).is_loopback
      if is_public_ip(address) or (self.allow_private and is_loopback):
        if address not in addresses: addresses.append(address)
    if not addresses:
      raise DiagnosticError('blocked_url', f'No allowed public address for {host}')
    return addresses

  def open_connection(self, scheme, host, port, pinned_ip):
    connection_class = http.client.HTTPSConnection if scheme == 'https' else http.client.HTTPConnection
    connection = connection_class(host, port=port, timeout=self.timeout, context=self.ssl_context) if scheme == 'https' else connection_class(host, port=port, timeout=self.timeout)
    def connect_pinned():
      if scheme == 'https':
        raw_socket = socket.create_connection((pinned_ip, port), timeout=self.timeout)
        connection.sock = self.ssl_context.wrap_socket(raw_socket, server_hostname=host)
      else:
        connection.sock = socket.create_connection((pinned_ip, port), timeout=self.timeout)
    connection.connect = connect_pinned
    return connection

  def get(self, url):
    current_url = url
    for redirect_number in range(self.max_redirects + 1):
      parts = urllib.parse.urlsplit(current_url)
      if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
        raise DiagnosticError('blocked_url', 'Only public HTTP/HTTPS URLs without userinfo are allowed')
      port = parts.port or (443 if parts.scheme == 'https' else 80)
      if port not in (80, 443) and not self.allow_private:
        raise DiagnosticError('blocked_url', 'Only ports 80 and 443 are allowed')
      if self.budget: self.budget.allow(f'{parts.scheme}://{parts.hostname}')
      addresses = self.resolve_public_addresses(parts.hostname, port)
      path = urllib.parse.urlunsplit(('', '', parts.path or '/', parts.query, ''))
      connection = None
      try:
        connection = self.open_connection(parts.scheme, parts.hostname, port, addresses[0])
        connection.request('GET', path, headers={'Host': parts.netloc, 'User-Agent': 'IPPS-Hosting-Diagnostics/1.0', 'Accept': '*/*', 'Accept-Encoding': 'identity', 'Connection': 'close'})
        response = connection.getresponse()
        body = response.read(self.max_body + 1)
        headers = {}
        for key, value in response.getheaders(): headers.setdefault(key.lower(), []).append(value)
        if response.status in (301, 302, 303, 307, 308):
          location = response.getheader('Location')
          if not location:
            return {'status': 'unknown', 'reason': 'Redirect missing Location', 'headers': headers, 'body': b'', 'url': current_url, 'charset': response.headers.get_content_charset(), 'error_type': 'redirect_error'}
          current_url = urllib.parse.urljoin(current_url, location)
          continue
        if len(body) > self.max_body:
          return {'status': 'resource_limited', 'reason': f'Response exceeds {self.max_body} bytes', 'headers': headers, 'body': body[:self.max_body], 'url': current_url, 'charset': response.headers.get_content_charset(), 'error_type': 'body_limit'}
        if response.status == 429 and self.budget:
          self.budget.rate_limit(f'{parts.scheme}://{parts.hostname}', response.getheader('Retry-After') or '')
        return {'status': response.status, 'reason': response.reason, 'headers': headers, 'body': body, 'url': current_url, 'charset': response.headers.get_content_charset(), 'error_type': ''}
      except (OSError, http.client.HTTPException, ssl.SSLError) as error:
        return {'status': 'unknown', 'reason': str(error), 'headers': {}, 'body': b'', 'url': current_url, 'charset': 'utf-8', 'error_type': type(error).__name__}
      finally:
        if connection: connection.close()
    return {'status': 'redirect_limited', 'reason': f'More than {self.max_redirects} redirects', 'headers': {}, 'body': b'', 'url': current_url, 'charset': 'utf-8', 'error_type': 'redirect_limit'}

  def get_json(self, url):
    response = self.get(url)
    if response['status'] != 200:
      return response
    content_type = ''
    for value in response['headers'].get('content-type', []): content_type += value
    if 'json' not in content_type.lower():
      response.update(status='unknown', reason=f'Expected JSON, got {content_type or "missing Content-Type"}', error_type='media_type')
      return response
    try:
      response['json'] = json.loads(response['body'].decode(response.get('charset') or 'utf-8'))
      response['status'] = 200
    except (UnicodeError, json.JSONDecodeError) as error:
      response.update(status='unknown', reason=f'Invalid JSON: {error}', error_type=type(error).__name__)
    return response

class RdapClient:
  def __init__(self, http_client, cache_dir, psl_rules=None):
    self.http_client = http_client
    self.cache_dir = pathlib.Path(cache_dir)
    self.psl_rules = psl_rules

  def bootstrap(self, kind):
    file_name = {'domain': 'dns.json', 'ipv4': 'ipv4.json', 'ipv6': 'ipv6.json'}[kind]
    document = cached_document(self.cache_dir / file_name, f'https://data.iana.org/rdap/{file_name}', self.http_client)
    try:
      data = json.loads(document['text'])
    except json.JSONDecodeError as error:
      raise DiagnosticError('unknown', f'Invalid IANA bootstrap JSON: {error}')
    return data, document

  def domain(self, name):
    bootstrap, document = self.bootstrap('domain')
    best = None
    for entries, urls in bootstrap.get('services', []):
      for entry in entries:
        normalized_entry = entry.rstrip('.').lower()
        if name == normalized_entry or name.endswith('.' + normalized_entry) or normalized_entry == '':
          if best is None or len(normalized_entry.split('.')) > len(best[0].split('.')):
            best = (normalized_entry, urls)
    if best is None:
      return {'status': 'unknown', 'reason': 'No RDAP service in IANA bootstrap', 'json': None, 'source_url': document['source_url'], 'error_type': 'rdap_unsupported'}
    urls = sorted(best[1], key=lambda value: 0 if value.startswith('https://') else 1)
    if not urls or not urls[0].startswith('https://'):
      return {'status': 'unknown', 'reason': 'Bootstrap entry has no HTTPS RDAP URL', 'json': None, 'source_url': document['source_url'], 'error_type': 'rdap_insecure'}
    response = self.http_client.get_json(f'{urls[0]}domain/{name}')
    response['source_url'] = f'{urls[0]}domain/{name}'
    if response['status'] == 404:
      response.update(status='not_found', reason='Authoritative RDAP registry has no such domain')
    elif response['status'] == 429:
      response.update(status='rate_limited', reason='RDAP registry rate limit')
    elif response['status'] != 200:
      response.update(status='unknown', reason=response.get('reason') or 'RDAP lookup failed')
    else:
      response.update(status='registered', reason='Authoritative RDAP domain object returned')
    response['bootstrap_stale'] = document['stale']
    return response

  def ip(self, address):
    kind = 'ipv4' if ipaddress.ip_address(address).version == 4 else 'ipv6'
    bootstrap, document = self.bootstrap(kind)
    best = None
    parsed_address = ipaddress.ip_address(address)
    for entries, urls in bootstrap.get('services', []):
      for entry in entries:
        try:
          network = ipaddress.ip_network(entry, strict=False)
        except ValueError:
          continue
        if parsed_address in network and (best is None or network.prefixlen > best[0].prefixlen):
          best = (network, urls)
    if best is None:
      return {'status': 'unknown', 'reason': 'No IP RDAP service in IANA bootstrap', 'json': None, 'source_url': document['source_url'], 'error_type': 'rdap_unsupported'}
    urls = sorted(best[1], key=lambda value: 0 if value.startswith('https://') else 1)
    if not urls or not urls[0].startswith('https://'):
      return {'status': 'unknown', 'reason': 'IP bootstrap entry has no HTTPS RDAP URL', 'json': None, 'source_url': document['source_url'], 'error_type': 'rdap_insecure'}
    response = self.http_client.get_json(f'{urls[0]}ip/{address}')
    response['source_url'] = f'{urls[0]}ip/{address}'
    if response['status'] == 404:
      response.update(status='unknown', reason='IP RDAP network not found')
    elif response['status'] == 429:
      response.update(status='rate_limited', reason='IP RDAP registry rate limit')
    elif response['status'] != 200:
      response.update(status='unknown', reason=response.get('reason') or 'IP RDAP lookup failed')
    else:
      response.update(status='attributed', reason='Most-specific IP RDAP network returned')
    response['bootstrap_stale'] = document['stale']
    return response

  def psl(self):
    document = cached_document(self.cache_dir / 'public_suffix_list.json', 'https://publicsuffix.org/list/public_suffix_list.dat', self.http_client)
    return parse_psl(document['text']), document

# NEXT_SECTION
