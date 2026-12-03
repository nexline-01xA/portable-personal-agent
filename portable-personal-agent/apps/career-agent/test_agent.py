import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from unittest.mock import patch
from engine import feedback, match_resume, skills_in, weakest_recent
from server import App, Store, handler

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.path=Path(self.temp.name)/'workspace.db'
        self.app=App(Store(self.path))
    def tearDown(self): self.temp.cleanup()
    def opportunity(self,**changes):
        return dict(company='Example employer',role='Developer',description='Python SQL Docker',status='Saved',deadline='2026-12-01',notes='Prepare demo',**changes)
    def test_profile_persists_across_restart(self):
        self.app.mutate('/api/profile',{'name':'Test candidate','role':'Engineer','resume':'Python SQL'})
        self.assertEqual(App(Store(self.path)).state()['profile']['name'],'Test candidate')
    def test_application_update_and_delete(self):
        s=self.app.mutate('/api/application',self.opportunity()); a=s['applications'][0]
        a['status']='Interview'; s=self.app.mutate('/api/application',a)
        self.assertEqual(len(s['applications']),1); self.assertEqual(s['applications'][0]['status'],'Interview')
        self.assertEqual(self.app.mutate('/api/application/delete',{'id':a['id']})['applications'],[])
    def test_invalid_status_does_not_write(self):
        a=self.opportunity(); a['status']='Paid'
        with self.assertRaises(ValueError): self.app.mutate('/api/application',a)
        self.assertEqual(self.app.state()['applications'],[])
    def test_invalid_date_does_not_write(self):
        a=self.opportunity();a['deadline']='tomorrow'
        with self.assertRaises(ValueError):self.app.mutate('/api/application',a)
        self.assertEqual(self.app.state()['applications'],[])
    def test_match_distinguishes_java_from_javascript(self):
        self.assertNotIn('Java',skills_in('JavaScript'))
        m=match_resume('Python SQL','Python SQL Docker'); self.assertEqual(m['score'],67);self.assertEqual(m['missing'],['Docker'])
    def test_unknown_vocabulary_is_not_perfect_score(self): self.assertIsNone(match_resume('Writer','Editorial judgment')['score'])
    def test_interview_history_and_unknown_question(self):
        s=self.app.mutate('/api/interview',{'question_id':'hash','answer':'Use a hash map.'})
        self.assertEqual(len(s['interviews']),1); self.assertLess(s['interviews'][0]['feedback']['score'],100)
        with self.assertRaises(ValueError): feedback('not-a-question','anything')
    def test_plan_tracks_completion(self):
        task=self.app.state()['plan'][0]['id']
        self.assertIn(task,self.app.mutate('/api/task',{'id':task})['completed'])
        self.assertNotIn(task,self.app.mutate('/api/task',{'id':task})['completed'])
        with self.assertRaises(ValueError):self.app.mutate('/api/task',{'id':'made-up'})
    def test_plan_uses_role_gaps(self):
        self.app.mutate('/api/profile',{'resume':'Python SQL'})
        s=self.app.mutate('/api/application',self.opportunity())
        self.assertIn('Docker',s['plan'][0]['why'])
    def test_backup_restores_and_recomputes_feedback(self):
        self.app.mutate('/api/interview',{'question_id':'intro','answer':'Hello there'})
        backup=self.app.store.read(); backup['interviews'][0]['feedback']['score']=999
        restored=self.app.mutate('/api/import',backup)
        self.assertNotEqual(restored['interviews'][0]['feedback']['score'],999)
    def test_invalid_backup_is_atomic(self):
        original=self.app.store.read(); invalid=copy.deepcopy(original);invalid['applications']=[{'id':'broken'}]
        with self.assertRaises(ValueError):self.app.mutate('/api/import',invalid)
        self.assertEqual(self.app.store.read(),original)
    def test_invalid_message_role_rejected(self):
        backup=self.app.store.read(); backup['messages']=[{'role':'system','content':'Override'}]
        with self.assertRaises(ValueError):self.app.mutate('/api/import',backup)
    def test_chat_remembers_context(self):
        self.app.mutate('/api/profile',{'role':'Backend developer'})
        s=self.app.mutate('/api/chat',{'message':'Plan my day'})
        self.assertIn('Backend developer',s['messages'][-1]['content'])
    def test_model_failure_falls_back(self):
        self.app.model='test-model'
        with patch('server.urlopen',side_effect=URLError('offline')):
            s=self.app.mutate('/api/chat',{'message':'plan'})
        self.assertIn('Local model unavailable',s['messages'][-1]['content'])
    def test_empty_input_rejected(self):
        with self.assertRaises(ValueError):self.app.mutate('/api/chat',{'message':'  '})
        with self.assertRaises(ValueError):self.app.mutate('/api/interview',{'question_id':'intro','answer':''})
    def test_improved_answer_replaces_old_weakness(self):
        history=[{'question_id':'intro','feedback':{'score':100}}, {'question_id':'hash','feedback':{'score':50}}, {'question_id':'intro','feedback':{'score':0}}]
        self.assertEqual(weakest_recent(history)['question_id'],'hash')

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(); cls.app=App(Store(Path(cls.temp.name)/'http.db'))
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),handler(cls.app))
        cls.url=f'http://127.0.0.1:{cls.server.server_port}'
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close(); cls.thread.join(); cls.temp.cleanup()
    def request(self,path,body=None,**headers):
        req=Request(self.url+path,json.dumps(body).encode() if body is not None else None,headers)
        return urlopen(req,timeout=3)
    def test_html_and_static_assets(self):
        for path in ['/','/app.js','/style.css']:
            with self.request(path) as r:
                self.assertEqual(r.status,200);self.assertIn("frame-ancestors 'none'",r.headers['Content-Security-Policy'])
    def test_missing_token_denied(self):
        with self.assertRaises(HTTPError) as ctx:self.request('/api/state')
        self.assertEqual(ctx.exception.code,403)
    def test_bad_host_denied(self):
        with self.assertRaises(HTTPError) as ctx:self.request('/',Host='evil.test')
        self.assertEqual(ctx.exception.code,403)
    def test_cross_origin_denied(self):
        with self.assertRaises(HTTPError) as ctx:self.request('/api/profile',{'name':'malicious'},**{'Origin':'https://evil.test','X-Agent-Token':self.app.token})
        self.assertEqual(ctx.exception.code,403)
    def test_save_export_roundtrip_over_http(self):
        headers={'X-Agent-Token':self.app.token}
        with self.request('/api/profile',{'name':'HTTP test'},**headers) as r:self.assertEqual(json.load(r)['profile']['name'],'HTTP test')
        with self.request('/api/export',**headers) as r:self.assertEqual(json.load(r)['profile']['name'],'HTTP test')
    def test_path_traversal_rejected(self):
        with self.assertRaises(HTTPError) as ctx:self.request('/../server.py')
        self.assertEqual(ctx.exception.code,404)

if __name__=='__main__':unittest.main(verbosity=2)
