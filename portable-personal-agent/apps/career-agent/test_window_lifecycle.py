import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from windows_apps import AppCatalog,app_windows,resolve_window,whatsapp_windows
from desktop import DesktopAgent
from server import Store

class WindowLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.chrome={'id':'100','pid':10,'title':'WhatsApp - Google Chrome','process':'chrome.exe'}
        self.wa={'id':'200','pid':20,'title':'WhatsApp','process':'WhatsApp.Root.exe'}
        self.child={'id':'300','pid':30,'title':'WhatsApp','process':'msedgewebview2.exe'}
    def test_whatsapp_selects_real_app_not_browser_or_webview(self):
        app={'name':'WhatsApp','path':None}
        with patch('windows_apps.process_parents',return_value={}):
            self.assertEqual(app_windows(app,[self.chrome,self.wa,self.child]),[self.wa])
    def test_whatsapp_uses_its_owned_webview(self):
        self.assertEqual(whatsapp_windows([self.chrome,self.wa,self.child],{30:20}),[self.child])
    def test_whatsapp_rejects_unrelated_webview(self):
        self.assertEqual(whatsapp_windows([self.wa,self.child],{30:999}),[self.wa])
    def test_whatsapp_handles_nested_processes_and_cycles(self):
        self.assertEqual(whatsapp_windows([self.wa,self.child],{30:40,40:20}),[self.child])
        self.assertEqual(whatsapp_windows([self.wa,self.child],{30:40,40:30}),[self.wa])
    def test_stale_handle_never_matches_numeric_window_title(self):
        with patch('windows_apps.windows',return_value=[{**self.chrome,'title':'Document 66574'}]):
            with self.assertRaisesRegex(ValueError,'closed or changed'):resolve_window('66574')
    def test_existing_app_is_focused_without_duplicate_launch(self):
        app={'name':'Google Chrome','path':'C:/chrome.exe','aliases':[]}
        with patch.object(AppCatalog,'resolve',return_value=app),patch('windows_apps.windows',return_value=[self.chrome]),patch('windows_apps.focus_window',return_value=True) as focus,patch('windows_apps.subprocess.Popen') as spawn:
            result=AppCatalog().launch('Chrome')
            spawn.assert_not_called();focus.assert_called_once_with('100')
            self.assertTrue(result['focused']);self.assertIn('in front',result['message'])
    def test_focus_failure_does_not_claim_foreground_success(self):
        with patch.object(AppCatalog,'resolve',return_value={'name':'WhatsApp','path':None}),patch('windows_apps.windows',return_value=[self.wa]),patch('windows_apps.focus_window',return_value=False):
            result=AppCatalog().launch('WhatsApp')
            self.assertFalse(result['focused']);self.assertIn('did not let',result['message'])
    def test_recycled_handle_cannot_close_different_process(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'state.db';Store(path);agent=DesktopAgent(path,[folder])
            with patch('desktop.resolve_window',return_value=self.chrome):
                action=agent.request('window_control',{'window':'100','operation':'close'})
            with patch('desktop.resolve_window',return_value={**self.chrome,'pid':99}),patch('desktop.control_window') as control:
                result=agent.decide(action['action']['id'],True)
                self.assertEqual(result['status'],'failed');control.assert_not_called()

if __name__=='__main__':unittest.main()
