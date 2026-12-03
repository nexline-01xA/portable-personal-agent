import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
from server import Store
from desktop import DesktopAgent
from voice_flow import clean_command,outcome
class VoiceFlowTests(unittest.TestCase):
    def test_wake_and_command_in_one_utterance(self):
        self.assertEqual(clean_command('Hey, computer. Open file explorer.'),'Open file explorer')
        self.assertEqual(clean_command('Hey Waypoint, open Chrome.'),'open Chrome')
    def test_only_wake_is_not_a_command(self):
        self.assertEqual(clean_command('Hey, computer.'),'')
    def test_failure_is_never_presented_as_success(self):
        self.assertEqual(outcome({'status':'failed','message':'App not found'}),('error','App not found'))
    def test_pending_call_remains_review(self):
        state,text=outcome({'status':'pending','action':{'tool':'whatsapp_call','params':{'number':'Test Mentor'}}})
        self.assertEqual(state,'review');self.assertIn('Test Mentor',text)
    def test_partial_workflow_failure_remains_visible(self):
        state,text=outcome({'status':'succeeded','result':{'steps':[{'status':'succeeded','result':{'message':'Opened'}},{'status':'failed','message':'Not found'}]}})
        self.assertEqual(state,'error');self.assertIn('Not found',text)
class ExplorerRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name);self.store=Store(root/'workspace.db');self.agent=DesktopAgent(self.store.path,[root]);self.agent.catalog.loaded=1
    def tearDown(self):self.temp.cleanup()
    def test_explorer_is_an_application_not_a_file(self):
        with patch.object(self.agent.catalog,'resolve',return_value={'id':'explorer','name':'File Explorer'}),patch.object(self.agent.catalog,'launch',return_value={'message':'Explorer open'}) as launch,patch.object(self.agent,'resolve') as file:
            result=self.agent.command('Open file explorer')
            self.assertEqual(result['tool'],'open_app');launch.assert_called_once_with('File Explorer');file.assert_not_called()
