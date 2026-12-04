"""Bounded MCP declaration reads over public HTTP/SSE; no business calls."""
import asyncio
import datetime
import ipaddress
import json
import logging
import socket
import ssl
import certifi
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
import httpx
from httpcore._backends.anyio import AnyIOBackend
from pydantic import BaseModel, ConfigDict
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.client.sse import sse_client
from .common import now

# SDK errors can include URLs or session data. Persist only classified errors.
for name in ('mcp','httpx','httpcore'):
    logging.getLogger(name).setLevel(logging.CRITICAL)


TLS_CONTEXT = ssl.create_default_context(cafile=certifi.where())


class RawResult(BaseModel):
    model_config = ConfigDict(extra='allow')


class BoundaryError(Exception):
    pass


class ResponseLimit(Exception):
    pass


class BoundedStream(httpx.AsyncByteStream):
    def __init__(self, stream, limit):
        self.stream, self.limit = stream, limit

    async def __aiter__(self):
        size = 0
        async for part in self.stream:
            size += len(part)
            if size > self.limit:
                raise ResponseLimit('response_size_limit')
            yield part

    async def aclose(self):
        await self.stream.aclose()


class PublicBackend(AnyIOBackend):
    async def connect_tcp(self,host,port,timeout=None,local_address=None,socket_options=None):
        answers=await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(host,port,type=socket.SOCK_STREAM),timeout=min(timeout or 5,5))
        addresses=list(dict.fromkeys(a[4][0] for a in answers))
        if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
            raise BoundaryError('non_public_dns_address')
        last=None
        for address in addresses:
            try:
                # Connect to the checked numeric address; HTTP Host and TLS SNI
                # remain the original hostname in httpcore, avoiding DNS rebinding.
                return await super().connect_tcp(address,port,timeout,local_address,socket_options)
            except Exception as exc:
                last=exc
        raise last


class PublicTransport(httpx.AsyncBaseTransport):
    def __init__(self, timeout, record, max_bytes=8*1024*1024):
        self.inner = httpx.AsyncHTTPTransport(retries=0,verify=TLS_CONTEXT)
        # httpx/httpcore versions are pinned; this transport backend is tested.
        self.inner._pool._network_backend = PublicBackend()
        self.record = record
        self.max_bytes = max_bytes
        self.hosts = set()

    async def handle_async_request(self, request):
        if request.method=='POST':
            body=json.loads(request.content)
            if body.get('method') not in (None,'initialize','notifications/initialized','tools/list','ping'):
                raise BoundaryError('disallowed_rpc_method')
        response=await self.inner.handle_async_request(request)
        self.record['http_statuses'].append(response.status_code)
        if response.status_code==429:
            try:self.record['retry_after_seconds']=max(0,int(response.headers.get('retry-after','0')))
            except ValueError:self.record['retry_after_seconds']=None
        response.stream=BoundedStream(response.stream,self.max_bytes)
        return response

    async def aclose(self):
        await self.inner.aclose()


def leaves(exc):
    if isinstance(exc,BaseExceptionGroup):
        return [v for e in exc.exceptions for v in leaves(e)]
    return [exc]


def classify(exc, record):
    errors=leaves(exc)
    record['error_types']=sorted({type(e).__name__ for e in errors})
    codes=record['http_statuses']
    if 401 in codes:return 'needs_authentication','http_401'
    if 429 in codes:return 'failed','rate_limited'
    if 403 in codes:return 'failed','access_denied_403'
    if any(isinstance(e,BoundaryError) for e in errors):return 'needs_configuration','network_boundary'
    if any(isinstance(e,ResponseLimit) for e in errors):return 'partial' if record['pages'] else 'failed','response_size_limit'
    if any(isinstance(e,(TimeoutError,httpx.TimeoutException)) for e in errors):return 'partial' if record['pages'] else 'failed','timeout'
    if any(isinstance(e,socket.gaierror) for e in errors):return 'failed','dns_resolution'
    for e in errors:
        code=getattr(getattr(e,'error',None),'code',None)
        if code==-32601 and record.get('handshake'):return 'unsupported_tools','method_not_found'
    if any(c>=500 for c in codes):return 'failed','server_http_error'
    if any(300<=c<400 for c in codes):return 'failed','redirect_not_followed'
    if any(c>=400 for c in codes):return 'failed','http_error'
    return ('partial' if record['pages'] else 'failed'),'protocol_or_connection_error'


async def observe(url, transport, timeout=30, max_pages=100):
    record=dict(started_at=now(),finished_at=None,method=transport,status='failed',reason='not_completed',
                handshake=None,pages=[],pagination_complete=False,http_statuses=[],error_types=[],
                registry_software_version_verified=False)
    def factory(**kwargs):
        return httpx.AsyncClient(transport=PublicTransport(timeout,record),timeout=httpx.Timeout(10,connect=5),trust_env=False,follow_redirects=False,headers={'User-Agent':'AgentCapabilityGraph-ToolInventory/1.0'})
    try:
        async with asyncio.timeout(timeout):
            async with factory() as client:
                context=streamable_http_client(url,http_client=client) if transport=='streamable-http' else sse_client(url,httpx_client_factory=factory,timeout=10,sse_read_timeout=timeout)
                async with context as streams:
                    async with ClientSession(streams[0],streams[1],read_timeout_seconds=datetime.timedelta(seconds=15),client_info=types.Implementation(name='acg-tool-inventory',version='1.0.0')) as session:
                        handshake=await session.initialize()
                        record['handshake']=handshake.model_dump(mode='json',by_alias=True,exclude_unset=True)
                        if handshake.capabilities.tools is None:
                            record.update(status='unsupported_tools',reason='tools_capability_not_advertised')
                        else:
                            cursor=None;seen=set();names=set();invalid=False;total_bytes=0
                            for index in range(max_pages):
                                params=types.PaginatedRequestParams(cursor=cursor) if cursor is not None else None
                                result=await session.send_request(types.ClientRequest(types.ListToolsRequest(params=params)),RawResult)
                                raw=result.model_dump(mode='json',by_alias=True,exclude_unset=True)
                                record['pages'].append(dict(page_index=index,requested_cursor=cursor,received_at=now(),raw_result=raw))
                                total_bytes += len(json.dumps(raw,ensure_ascii=False).encode())
                                if total_bytes > 16*1024*1024:
                                    record.update(status='partial',reason='total_response_size_limit');break
                                tools=raw.get('tools')
                                if not isinstance(tools,list):
                                    record.update(status='partial',reason='invalid_tools_list');break
                                for tool in tools:
                                    if not isinstance(tool,dict) or not isinstance(tool.get('name'),str) or not isinstance(tool.get('inputSchema'),dict):
                                        invalid=True;continue
                                    if tool['name'] in names:invalid=True
                                    names.add(tool['name'])
                                cursor=raw.get('nextCursor')
                                if cursor is None:
                                    record.update(pagination_complete=True,status='partial' if invalid else 'success' if names else 'empty_list',reason='invalid_or_duplicate_tool_declarations' if invalid else 'complete')
                                    break
                                if not isinstance(cursor,str) or not cursor or cursor in seen:
                                    record.update(status='partial',reason='invalid_or_repeated_cursor');break
                                seen.add(cursor)
                            else:record.update(status='partial',reason='page_limit')
    except Exception as exc:
        status,reason=classify(exc,record)
        # Session teardown failure must not discard a completely received list.
        if record['pagination_complete']:
            record['cleanup_error']=reason
        else:record.update(status='partial' if record['pages'] else status,reason=reason)
    record['finished_at']=now()
    return record
