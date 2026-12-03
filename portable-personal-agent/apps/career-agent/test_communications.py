import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
from connections import Connections,protect,email_address
from interaction import Interaction,phone_number
from server import Store,App

class CommunicationsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.app=App(Store(self.root/'workspace.sqlite3'),roots=[self.root]);self.agent=self.app.desktop
    def tearDown(self):self.temp.cleanup()
    def test_dpapi_roundtrip_and_no_plaintext_secret(self):
        c=self.agent.connections;c.save('email',{'host':'smtp.example.com','address':'me@example.com','password':'synthetic-secret','port':465})
        self.assertEqual(c.read()['email']['password'],'synthetic-secret')
        self.assertNotIn(b'synthetic-secret',c.path.read_bytes())
        self.assertNotIn('synthetic-secret',json.dumps(self.app.state()))
        self.assertNotIn('synthetic-secret',json.dumps(self.app.store.read()))
    def test_addresses_and_header_injection_rejected(self):
        for address in ['a@example.com\r\nBcc:x@example.com','a@example.com,b@example.com','not an email']:
            with self.assertRaises(ValueError):email_address(address)
        with self.assertRaises(ValueError):self.agent.request('send_email',{'to':'a@example.com','subject':'Test\nInjected','body':'hello'})
    def test_email_waits_for_approval_and_is_consumed_once(self):
        self.agent.connections.save('email',{'host':'smtp.example.com','address':'me@example.com','password':'test','port':465})
        with patch.object(self.agent.connections,'email',return_value={'message':'accepted'}) as send:
            r=self.agent.command('email person@example.com subject: Interview body: Hello')
            self.assertEqual(r['status'],'pending');send.assert_not_called()
            self.assertEqual(self.agent.decide(r['action']['id'],True)['status'],'succeeded')
            send.assert_called_once_with('person@example.com','Interview','Hello')
            with self.assertRaises(ValueError):self.agent.decide(r['action']['id'],True)
    def test_email_actual_mime_and_tls_contract(self):
        c=self.agent.connections;c.save('email',{'host':'smtp.example.com','address':'me@example.com','password':'test','port':587})
        with patch('connections.smtplib.SMTP') as constructor:
            smtp=constructor.return_value.__enter__.return_value;smtp.send_message.return_value={}
            result=c.email('person@example.com','Subject','Body')
            smtp.starttls.assert_called_once();smtp.login.assert_called_once_with('me@example.com','test')
            message=smtp.send_message.call_args.args[0]
            self.assertEqual(message['To'],'person@example.com');self.assertEqual(message.get_content().strip(),'Body')
            self.assertEqual(result['submission'],'accepted')
    def test_whatsapp_no_send_until_approval(self):
        with patch.object(self.agent.interaction,'whatsapp_action',return_value={'message':'invoked'}) as send:
            result=self.agent.command('whatsapp +1 202 555 0123: Synthetic test')
            send.assert_not_called();self.agent.decide(result['action']['id'],False);send.assert_not_called()
    def test_call_number_is_exact_and_requires_review(self):
        result=self.agent.command('call +1 202 555 0123 on whatsapp')
        self.assertEqual(result['status'],'pending');self.assertEqual(result['action']['params']['number'],'12025550123')
        for value in ['Alice','javascript:evil','+123', '0012025550123']:
            with self.assertRaises(ValueError):phone_number(value)
    def test_stale_and_forged_control_rejected(self):
        with self.assertRaises(ValueError):self.agent.request('type_text',{'snapshot':'forged','control':'unknown','text':'hello'})
        ui=self.agent.interaction;ui.snapshots['old']={'expires':0}
        with self.assertRaises(ValueError):ui.validate({'snapshot':'old','control':'test'})
    def test_type_requires_empty_target_and_exact_fingerprint(self):
        ui=Interaction();w={'id':'1','pid':2,'title':'Test editor','process':'notepad.exe'};f={'runtime':[1,2],'name':'Editor','type':'Edit','automation_id':'a','process':2}
        ui.snapshots['s']={'window':w,'expires':10**12,'controls':{'c':f}}
        e=MagicMock();e.element_info.element.CurrentIsPassword=False;e.iface_value.CurrentIsReadOnly=False;e.iface_value.CurrentValue='existing text'
        with patch.object(ui,'desktop'),patch.object(ui,'target',return_value=w),patch.object(ui,'controls',return_value=[e]),patch.object(ui,'fingerprint',return_value=f):
            with self.assertRaises(ValueError):ui.execute({'snapshot':'s','control':'c','text':'replacement'},True)
            e.iface_value.SetValue.assert_not_called()
    def test_model_proposal_cannot_invent_a_control(self):
        self.agent.catalog.loaded=1
        with patch.object(self.agent.brain,'plan',return_value={'steps':[{'tool':'click_control','params':{'snapshot':'fake','control':'send'}}]}):
            self.assertEqual(self.agent.command('do something ambiguous')['status'],'failed')
    def test_secret_connection_routes_absent_from_phone(self):
        self.assertNotIn('connections',json.dumps(self.app.phone.snapshot()))
    def test_sensitive_message_not_in_audit(self):
        self.agent.command('whatsapp +12025550123: private test body')
        self.assertNotIn('private test body',json.dumps(self.agent.snapshot()['audit']))

if __name__=='__main__':unittest.main()
