"""Synthetic protocol scenarios; no third-party service or business tool calls."""
import asyncio
from contextlib import asynccontextmanager
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from acg.mcp_catalog.targets import eligibility,target
from acg.mcp_catalog.transport import RawResult,observe,classify


@asynccontextmanager
async def fake_transport(*args,**kwargs):
    yield (None,None,None)


class FakeSession:
    pages=[]
    advertised=True
    methods=[]
    def __init__(self,*args,**kwargs):pass
    async def __aenter__(self):return self
    async def __aexit__(self,*args):pass
    async def initialize(self):
        self.methods.append('initialize')
        return SimpleNamespace(capabilities=SimpleNamespace(tools={} if self.advertised else None),model_dump=lambda **kw:{'protocolVersion':'2025-11-25','capabilities':{'tools':{}} if self.advertised else {},'serverInfo':{'name':'synthetic','version':'1'}})
    async def send_request(self,request,result_type):
        self.methods.append(request.root.method)
        item=self.pages.pop(0)
        if isinstance(item,Exception):raise item
        return RawResult.model_validate(item)


class CatalogTest(unittest.IsolatedAsyncioTestCase):
    def test_public_remote(self):
        self.assertEqual(eligibility('remote',{'url':'https://example.com/mcp','type':'streamable-http'}),('not_attempted','ready_public_remote'))
    def test_template_and_local(self):
        for url in ['https://{tenant}.example.com/mcp','http://127.0.0.1/mcp','http://localhost/mcp','http://[::1]/mcp']:
            self.assertEqual(eligibility('remote',{'url':url,'type':'sse'})[0],'needs_configuration')
    def test_headers_are_not_credentials(self):
        row={'url':'https://example.com/mcp','type':'streamable-http','headers':[{'name':'Authorization','value':'not-used','isRequired':True}]}
        self.assertEqual(eligibility('remote',row)[0],'needs_authentication')
    def test_no_package_execution(self):
        self.assertEqual(eligibility('package',{})[1],'package_execution_not_authorized')
    def test_query_secrets_not_used(self):
        self.assertEqual(eligibility('remote',{'url':'https://example.com/mcp?api_key=synthetic','type':'sse'})[0],'needs_authentication')
    def test_identity_separates_servers(self):
        declaration={'url':'https://example.com/mcp','type':'sse'}
        a=target('a','server-a','1','remote',0,declaration);b=target('b','server-b','1','remote',0,declaration)
        self.assertNotEqual(a['target_id'],b['target_id']);self.assertEqual(a['connection_id'],b['connection_id'])
    async def simulate(self,pages,advertised=True,max_pages=100):
        FakeSession.pages=list(pages);FakeSession.advertised=advertised;FakeSession.methods=[]
        with patch('acg.mcp_catalog.transport.ClientSession',FakeSession),patch('acg.mcp_catalog.transport.streamable_http_client',fake_transport):
            value=await observe('https://example.com/mcp','streamable-http',max_pages=max_pages)
        self.assertNotIn('tools/call',FakeSession.methods)
        return value
    async def test_pagination_raw_fields(self):
        tool={'name':'test','description':'synthetic','inputSchema':{'type':'object'},'outputSchema':{'type':'string'},'annotations':{'readOnlyHint':True},'custom':None}
        result=await self.simulate([{'tools':[tool],'nextCursor':'next'},{'tools':[]}])
        self.assertEqual(result['status'],'success');self.assertTrue(result['pagination_complete'])
        self.assertEqual(result['pages'][0]['raw_result']['tools'][0],tool)
        self.assertEqual(result['pages'][1]['requested_cursor'],'next')
    async def test_empty_is_not_failure(self):
        result=await self.simulate([{'tools':[]}]);self.assertEqual(result['status'],'empty_list')
    async def test_unsupported_is_distinct(self):
        result=await self.simulate([],advertised=False);self.assertEqual(result['status'],'unsupported_tools');self.assertEqual(FakeSession.methods,['initialize'])
    async def test_repeated_cursor_partial(self):
        result=await self.simulate([{'tools':[],'nextCursor':'x'},{'tools':[],'nextCursor':'x'}]);self.assertEqual(result['reason'],'invalid_or_repeated_cursor');self.assertFalse(result['pagination_complete'])
    async def test_later_failure_preserves_page(self):
        result=await self.simulate([{'tools':[],'nextCursor':'x'},TimeoutError()]);self.assertEqual(result['status'],'partial');self.assertEqual(len(result['pages']),1)
    async def test_duplicate_names_flagged(self):
        t={'name':'duplicate','inputSchema':{}}
        result=await self.simulate([{'tools':[t,t]}]);self.assertEqual(result['status'],'partial')
    async def test_invalid_tool_is_preserved(self):
        result=await self.simulate([{'tools':[42]}]);self.assertEqual(result['status'],'partial');self.assertEqual(result['pages'][0]['raw_result']['tools'],[42])
    async def test_page_limit(self):
        result=await self.simulate([{'tools':[],'nextCursor':'x'}],max_pages=1);self.assertEqual(result['reason'],'page_limit')
    def test_auth_rate_and_denial_distinct(self):
        for code,status,reason in [(401,'needs_authentication','http_401'),(403,'failed','access_denied_403'),(429,'failed','rate_limited')]:
            record={'http_statuses':[code],'pages':[]};self.assertEqual(classify(ValueError(),record),(status,reason))



class PrivacyTest(unittest.TestCase):
    def test_literal_credentials_redacted_schema_preserved(self):
        from acg.mcp_catalog.privacy import scrub
        original={'headers':[{'name':'Authorization','value':'Bearer synthetic'}],'url':'https://example.com/mcp?api_key=synthetic','inputSchema':{'type':'object','properties':{'token':{'type':'string','description':'User supplies a token'}}}}
        cleaned,journal=scrub(original)
        self.assertEqual(cleaned['headers'][0]['value'],'[REDACTED]')
        self.assertNotIn('synthetic',cleaned['url'])
        self.assertEqual(cleaned['inputSchema'],original['inputSchema'])
        self.assertEqual(len(journal),2)


class ExportTest(unittest.TestCase):
    def test_complete_denominator_without_live_observations(self):
        import tempfile,json
        from pathlib import Path
        from acg.mcp_catalog.registry import normalize
        from acg.mcp_catalog.publish import export
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'snapshot';source.mkdir()
            response={'server':{'name':'synthetic/server','version':'1','description':'Synthetic test only','packages':[{'registryType':'npm','identifier':'synthetic-test','version':'1','transport':{'type':'stdio'}}],'remotes':[{'type':'streamable-http','url':'https://example.com/mcp'}]},'_meta':{'io.modelcontextprotocol.registry/official':{'status':'active','isLatest':True}}}
            (source/'page-0000.json').write_text(json.dumps({'url':'https://registry.modelcontextprotocol.io/v0.1/servers?version=latest&limit=100','data':{'servers':[response],'metadata':{'count':1}}}))
            (source/'summary.json').write_text(json.dumps({'pages':1,'rows':1,'distinct_names':1}))
            (source/'openapi.json').write_text('{}')
            normalize(source,base/'run');export(base/'run',base/'export')
            report=json.loads((base/'export/summary.json').read_text())
            self.assertEqual(report['rows']['servers'],1)
            self.assertEqual(report['rows']['collection_results'],2)
            self.assertEqual(report['rows']['tools'],0)
            self.assertEqual(report['target_statuses'],{'not_attempted':2})

class RecoveryTest(unittest.IsolatedAsyncioTestCase):
    async def test_resume_and_selective_retry(self):
        import tempfile,json
        from pathlib import Path
        import duckdb
        from acg.mcp_catalog.collect import collect
        from acg.mcp_catalog.common import now
        calls=[]
        async def fake_observe(url,transport,timeout):
            calls.append(url)
            return dict(started_at=now(),finished_at=now(),method=transport,status='needs_authentication',reason='http_401',pages=[],pagination_complete=False,http_statuses=[401],error_types=[],handshake=None,registry_software_version_verified=False)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);db=duckdb.connect(str(folder/'catalog.duckdb'))
            db.execute('CREATE TABLE targets(connection_id VARCHAR,url VARCHAR,transport VARCHAR,initial_reason VARCHAR)')
            db.executemany('INSERT INTO targets VALUES (?,?,?,?)',[('shared','https://example.com/mcp','streamable-http','ready_public_remote')]*2);db.close()
            with patch('acg.mcp_catalog.collect.observe',fake_observe):
                await collect(folder,concurrency=2,max_attempts=1)
                await collect(folder,concurrency=2,max_attempts=1)
                self.assertEqual(len(calls),1)
                await collect(folder,concurrency=2,retry_statuses=['needs_authentication'],max_attempts=1)
                self.assertEqual(len(calls),2)
            self.assertEqual(len(list((folder/'attempts').glob('*.json'))),2)
            self.assertEqual(len(list((folder/'observations').glob('*.json'))),1)
            self.assertEqual(json.loads((folder/'observations/shared.json').read_text())['associated_targets'],2)
    def test_collection_lock(self):
        import tempfile
        from acg.mcp_catalog.common import run_lock
        with tempfile.TemporaryDirectory() as tmp:
            with run_lock(tmp):
                with self.assertRaises(RuntimeError):
                    with run_lock(tmp,shared=True):pass

class EmptyDeclarationTest(unittest.TestCase):
    def test_registration_without_any_connection_is_retained(self):
        import tempfile,json
        from pathlib import Path
        from acg.mcp_catalog.registry import normalize
        from acg.mcp_catalog.publish import export
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'snapshot';source.mkdir()
            response={'server':{'name':'synthetic/no-connection','version':'1','description':'Synthetic test only'},'_meta':{'io.modelcontextprotocol.registry/official':{'status':'active','isLatest':True}}}
            (source/'page-0000.json').write_text(json.dumps({'url':'https://registry.modelcontextprotocol.io/v0.1/servers?version=latest','data':{'servers':[response],'metadata':{'count':1}}}))
            (source/'summary.json').write_text(json.dumps({'pages':1,'rows':1,'distinct_names':1}))
            (source/'openapi.json').write_text('{}')
            normalize(source,base/'run');export(base/'run',base/'export')
            report=json.loads((base/'export/summary.json').read_text())
            self.assertEqual(report['rows']['servers'],1)
            self.assertEqual(report['rows']['targets'],1)
            self.assertEqual(report['rows']['package_readiness'],0)
            self.assertEqual(report['target_reasons'],{'no_declared_connection':1})


class NetworkBoundaryTest(unittest.IsolatedAsyncioTestCase):
    async def test_checked_address_is_actual_connection_target(self):
        from unittest.mock import AsyncMock
        from acg.mcp_catalog.transport import PublicBackend
        from httpcore._backends.anyio import AnyIOBackend
        answer=[(2,1,6,'',('8.8.8.8',443))]
        with patch.object(asyncio.get_running_loop(),'getaddrinfo',new=AsyncMock(return_value=answer)),patch.object(AnyIOBackend,'connect_tcp',new=AsyncMock(return_value='synthetic-stream')) as connect:
            value=await PublicBackend().connect_tcp('example.com',443)
            self.assertEqual(value,'synthetic-stream');self.assertEqual(connect.call_args.args[0],'8.8.8.8')
    async def test_private_dns_answer_is_rejected(self):
        from unittest.mock import AsyncMock
        from acg.mcp_catalog.transport import PublicBackend,BoundaryError
        answer=[(2,1,6,'',('127.0.0.1',443))]
        with patch.object(asyncio.get_running_loop(),'getaddrinfo',new=AsyncMock(return_value=answer)):
            with self.assertRaises(BoundaryError):await PublicBackend().connect_tcp('example.com',443)

if __name__=='__main__':unittest.main()
