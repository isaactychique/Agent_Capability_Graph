"""Conservative public-connection eligibility; never supply implicit credentials."""
import ipaddress
import re
from urllib.parse import urlsplit, parse_qsl
from .common import identity

SECRET_NAME = re.compile(r'authorization|api[-_]?key|token|password|secret|credential|cookie', re.I)
TEMPLATE = re.compile(r'[{}<>]|\$\(|\$\{|\[YOUR|YOUR[_-]', re.I)


def eligibility(kind, declaration):
    if kind == 'none':
        return 'needs_configuration', 'no_declared_connection'
    if kind == 'package':
        return 'not_attempted', 'package_execution_not_authorized'
    url = declaration.get('url')
    if not isinstance(url, str) or not url:
        return 'needs_configuration', 'missing_url'
    if TEMPLATE.search(url):
        return 'needs_configuration', 'url_template'
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        return 'needs_configuration', 'invalid_url'
    if parsed.scheme not in ('http','https') or not parsed.hostname:
        return 'needs_configuration', 'unsupported_url'
    if parsed.username or parsed.password or any(SECRET_NAME.search(k) for k,v in parse_qsl(parsed.query)):
        return 'needs_authentication', 'credentials_in_url_not_used'
    if parsed.hostname.lower() in ('localhost','localhost.localdomain') or parsed.hostname.endswith(('.local','.internal','.localhost')):
        return 'needs_configuration', 'local_endpoint'
    try:
        if not ipaddress.ip_address(parsed.hostname).is_global:
            return 'needs_configuration', 'non_public_address'
    except ValueError:
        pass
    if declaration.get('type') not in ('streamable-http','sse'):
        return 'not_attempted', 'unsupported_transport'
    # Header declarations describe configuration requirements, not credentials
    # available to this collector. Do not fetch secrets from the environment.
    headers = declaration.get('headers') or []
    required = [h for h in headers if isinstance(h,dict) and h.get('isRequired') is True]
    if required:
        auth = any(h.get('isSecret') or SECRET_NAME.search(str(h.get('name',''))) for h in required)
        return ('needs_authentication' if auth else 'needs_configuration'), 'required_headers_not_configured'
    # Optional or unspecified-required headers are not evidence of an auth
    # requirement. Probe anonymously; never send declared defaults or secrets.
    return 'not_attempted', 'ready_public_remote'


def target(server_id, name, version, kind, index, declaration):
    status, reason = eligibility(kind, declaration)
    tid = identity(server_id, kind, index)
    connection_id = identity(declaration.get('type'), declaration.get('url')) if kind == 'remote' and reason == 'ready_public_remote' else None
    return dict(target_id=tid, server_id=server_id, name=name, registry_version=version,
                source_kind=kind, source_index=index, transport=declaration.get('type') if kind=='remote' else (declaration.get('transport') or {}).get('type'),
                url=declaration.get('url') if kind=='remote' else None,
                connection_id=connection_id, initial_status=status, initial_reason=reason)
