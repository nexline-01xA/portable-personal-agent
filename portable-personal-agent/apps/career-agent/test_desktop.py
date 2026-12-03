import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch
from server import Store, App
from desktop import DesktopAgent
from phone import PhoneGateway, phone_handler

class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'allowed';self.root.mkdir()
        self.store=Store(Path(self.temp.name)/'state.db');self.agent=DesktopAgent(self.store.path,[self.root])
        (self.root/'resume.txt').write_text('Synthetic resume for automated test',encoding='utf-8')
    def tearDown(self):self.temp.cleanup()
    def test_search_and_preview_real_file(self):
        r=self.agent.command('find resume');self.assertEqual(r['result']['files'][0]['name'],'resume.txt')
        r=self.agent.request('read_file',{'path':str(self.root/'resume.txt')});self.assertIn('Synthetic resume',r['result']['text'])
    def test_traversal_denied(self):
        outside=Path(self.temp.name)/'private.txt';outside.write_text('private')
        with self.assertRaises(ValueError):self.agent.request('read_file',{'path':str(self.root/'../private.txt')})
    def test_symlink_escape_excluded_from_search(self):
        outside=Path(self.temp.name)/'outside.txt';outside.write_text('private')
        try:(self.root/'escape.txt').symlink_to(outside)
        except OSError:self.skipTest('Symlink creation unavailable')
        self.assertEqual(self.agent.command('find escape')['result']['files'],[])
        with self.assertRaises(ValueError):self.agent.request('read_file',{'path':str(self.root/'escape.txt')})
    def test_credentials_and_hidden_folders_denied(self):
        for name in ['.env','credentials.json','key.pem']:
            (self.root/name).write_text('private')
            with self.assertRaises(ValueError):self.agent.resolve(str(self.root/name))
        self.assertEqual(self.agent.command('find credentials')['result']['files'],[])
    def test_note_waits_for_approval_and_never_overwrites(self):
        r=self.agent.command('create note Demo: hello world');aid=r['action']['id']
        self.assertFalse(self.agent.notes.exists())
        r=self.agent.decide(aid,True);self.assertEqual(r['status'],'succeeded')
        self.assertEqual((self.agent.notes/'Demo.txt').read_text().strip(),'hello world')
        with self.assertRaises(ValueError):self.agent.decide(aid,True)
        repeat=self.agent.command('create note Demo: replace me')
        self.assertEqual(self.agent.decide(repeat['action']['id'],True)['status'],'failed')
        self.assertEqual((self.agent.notes/'Demo.txt').read_text().strip(),'hello world')
    def test_rejection_and_expiry_never_execute(self):
        r=self.agent.command('create note Rejected: never')
        self.agent.decide(r['action']['id'],False)
        r=self.agent.command('create note Expired: never');self.agent.pending[r['action']['id']]['expires']=0
        with self.assertRaises(ValueError):self.agent.decide(r['action']['id'],True)
        self.assertFalse(self.agent.notes.exists())
    def test_remote_preview_requires_desktop_approval(self):
        r=self.agent.request('read_file',{'path':str(self.root/'resume.txt')},remote=True)
        self.assertEqual(r['status'],'pending');self.assertNotIn('result',r)
        self.assertIn('Synthetic',self.agent.decide(r['action']['id'],True)['result']['text'])
    def test_no_arbitrary_shell_or_executable(self):
        for tool,params in [('shell',{'command':'whoami'}),('open_app',{'app':'powershell.exe'}),('open_url',{'url':'file:///C:/Windows/System32/cmd.exe'})]:
            with self.assertRaises(ValueError):self.agent.request(tool,params)
    def test_remote_browser_launch_only_after_approval(self):
        with patch('desktop.webbrowser.open',return_value=True) as opened:
            r=self.agent.command('open https://example.com',remote=True);opened.assert_not_called()
            self.agent.decide(r['action']['id'],True);opened.assert_called_once_with('https://example.com')
    def test_local_browser_launch_runs_immediately(self):
        with patch('desktop.webbrowser.open',return_value=True) as opened:
            result=self.agent.command('open https://example.com')
            self.assertEqual(result['status'],'succeeded')
            opened.assert_called_once_with('https://example.com')
    def test_speech_rejects_invalid_audio(self):
        for body in [{}, {'sample_rate':16000,'format':'pcm_s16le','audio':'invalid!'}]:
            with self.assertRaises(ValueError):self.agent.speech.transcribe(body)
    def test_audit_persists_without_note_content(self):
        r=self.agent.command('create note Private: content not in audit');self.agent.decide(r['action']['id'],True)
        audit=DesktopAgent(self.store.path,[self.root]).snapshot()['audit']
        self.assertEqual(audit[0]['status'],'succeeded');self.assertNotIn('content not in audit',json.dumps(audit))

class PhoneTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.app=App(Store(self.root/'state.db'),roots=[self.root]);self.gateway=self.app.phone
        self.server=ThreadingHTTPServer(('127.0.0.1',0),phone_handler(self.gateway));self.gateway.port=self.server.server_port
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.url=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def pair(self,name='Test phone'):
        return self.gateway.pair(self.gateway.pairing_code()['code'],name)
    def http(self,path,body=None,token='',**headers):
        headers.update({'Content-Type':'application/json','X-Device-Token':token})
        req=Request(self.url+path,json.dumps(body).encode() if body is not None else None,headers)
        return urlopen(req,timeout=5)
    def test_public_page_never_contains_desktop_token(self):
        with self.http('/') as r:self.assertNotIn(self.app.token,r.read().decode())
    def test_unauthenticated_command_denied(self):
        with self.assertRaises(HTTPError) as ctx:self.http('/command',{'command':'computer status'})
        self.assertEqual(ctx.exception.code,401)
    def test_desktop_token_does_not_authenticate_gateway(self):
        with self.assertRaises(HTTPError) as ctx:self.http('/command',{'command':'computer status'},self.app.token)
        self.assertEqual(ctx.exception.code,401)
    def test_pair_and_status_over_real_http(self):
        code=self.gateway.pairing_code()['code']
        with self.http('/pair',{'code':code,'name':'Browser test'}) as r:token=json.load(r)['token']
        with self.http('/command',{'command':'computer status'},token) as r:self.assertEqual(json.load(r)['status'],'succeeded')
        with self.assertRaises(ValueError):self.gateway.pair(code,'Replay')
    def test_expired_code_and_bruteforce_denied(self):
        code=self.gateway.pairing_code()['code'];self.gateway.code_expires=0
        with self.assertRaises(ValueError):self.gateway.pair(code,'Expired')
        code=self.gateway.pairing_code()['code']
        for _ in range(8):
            with self.assertRaises(ValueError):self.gateway.pair('WRONG','Bad')
        with self.assertRaises(ValueError):self.gateway.pair(code,'Locked')
    def test_remote_cannot_call_desktop_approval_or_export(self):
        token=self.pair()['token']
        for path in ['/api/assistant/decide','/api/export','/api/phone/pairing']:
            with self.assertRaises(HTTPError) as ctx:self.http(path,{'approve':True},token)
            self.assertEqual(ctx.exception.code,404)
    def test_device_isolation_and_result_delivery(self):
        first=self.gateway.authenticate(self.pair('First')['token']);second=self.gateway.authenticate(self.pair('Second')['token'])
        r=self.gateway.request(first,{'command':'create note Demo: device test'});aid=r['action']['id']
        with self.assertRaises(ValueError):self.gateway.result(second,aid)
        result=self.app.mutate('/api/assistant/decide',{'id':aid,'approve':True})
        self.assertEqual(result['status'],'succeeded');self.assertEqual(self.gateway.result(first,aid)['status'],'succeeded')
    def test_revocation_cancels_pending_actions(self):
        pair=self.pair();session=self.gateway.authenticate(pair['token'])
        r=self.gateway.request(session,{'command':'create note Revoked: never'})
        self.gateway.revoke(pair['device_id']);self.assertIsNone(self.gateway.authenticate(pair['token']))
        with self.assertRaises(ValueError):self.app.mutate('/api/assistant/decide',{'id':r['action']['id'],'approve':True})
        self.assertFalse(self.app.desktop.notes.exists())
    def test_cross_origin_pairing_is_denied(self):
        code=self.gateway.pairing_code()['code']
        with self.assertRaises(HTTPError) as ctx:self.http('/pair',{'code':code,'name':'Bad'},Origin='https://attacker.test')
        self.assertEqual(ctx.exception.code,403)
    def test_trusted_phone_can_approve_only_its_own_request(self):
        code=self.gateway.pairing_code(trusted=True)['code'];paired=self.gateway.pair(code,'Trusted')
        trusted=self.gateway.authenticate(paired['token'])
        untrusted=self.gateway.authenticate(self.pair('Untrusted')['token'])
        request=self.gateway.request(trusted,{'command':'create note Trusted: approved remotely'})
        aid=request['action']['id']
        with self.assertRaises(ValueError):self.gateway.approve(untrusted,aid,True)
        self.assertFalse(self.app.desktop.notes.exists())
        self.assertEqual(self.gateway.approve(trusted,aid,True)['status'],'succeeded')
        other=self.gateway.request(untrusted,{'command':'create note Other: not yours'})
        with self.assertRaises(ValueError):self.gateway.approve(trusted,other['action']['id'],True)

if __name__=='__main__':unittest.main(verbosity=2)
