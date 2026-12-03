import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
from desktop import DesktopAgent
from server import Store
from utility_tools import calculate
from whatsapp_adapter import WhatsAppAdapter,header_matches,call_label,same_recipient,contact_row_label,search_fields,accessible_elements

class Rect:
    def __init__(self,left,top,right,bottom):self.left=left;self.top=top;self.right=right;self.bottom=bottom
    def width(self):return self.right-self.left
def element(name,kind,x=350,y=70):
    e=MagicMock();e.window_text.return_value=name;e.element_info.control_type=kind;e.is_visible.return_value=True;e.is_enabled.return_value=True;e.rectangle.return_value=Rect(x,y,x+90,y+24);return e

class AdvancedTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.store=Store(self.root/'workspace.db');self.agent=DesktopAgent(self.store.path,[self.root]);self.agent.catalog.loaded=1
    def tearDown(self):self.temp.cleanup()
    def test_name_call_routes_without_model(self):
        with patch.object(self.agent.brain,'plan') as plan:
            r=self.agent.command('call Test Mentor on WhatsApp')
            self.assertEqual(r['status'],'pending');self.assertEqual(r['action']['params']['number'],'Test Mentor');plan.assert_not_called()
    def test_call_in_whatsapp_strips_service_name(self):
        result=self.agent.command('call Test Mentor in whatsapp')
        self.assertEqual(result['action']['params']['number'],'Test Mentor')
    def test_video_call_routes(self):
        r=self.agent.command('video call Test Mentor');self.assertTrue(r['action']['params']['video'])
    def test_contact_alias_resolves_before_review(self):
        self.agent.personal.save('contact','Mentor',{'whatsapp_name':'Test Mentor','phone':'12025550123'})
        r=self.agent.command('call Mentor');self.assertEqual(r['action']['params']['number'],'Test Mentor')
    def test_call_phrase_in_recipient_field(self):
        r=self.agent.request('whatsapp_call',{'number':'call 2025550123','country_code':'91','text':''})
        self.assertEqual(r['status'],'pending')
        self.assertEqual(r['action']['params']['number'],'912025550123')
    def test_explicit_international_number_keeps_country(self):
        r=self.agent.request('whatsapp_call',{'number':'call +1 202-555-0123','country_code':'91'})
        self.assertEqual(r['action']['params']['number'],'12025550123')
    def test_open_chat_does_not_require_message(self):
        r=self.agent.request('whatsapp_draft',{'number':'Test Mentor','text':''})
        self.assertEqual(r['status'],'pending')
    def test_empty_send_explains_call_option(self):
        with self.assertRaisesRegex(ValueError,'Review voice call'):
            self.agent.request('whatsapp_send',{'number':'Test Mentor','text':''})
    def test_approved_recipient_is_not_resolved_again(self):
        r=self.agent.request('whatsapp_call',{'number':'Test Mentor'})
        self.agent.personal.save('contact','Test Mentor',{'whatsapp_name':'Someone Else'})
        with patch.object(self.agent.whatsapp,'action',return_value={'invoked':True}) as action:
            self.agent.decide(r['action']['id'],True)
            self.assertEqual(action.call_args.args[0],'Test Mentor')
    def test_duplicate_contact_rejected(self):
        self.agent.personal.save('contact','Mentor',{})
        with self.assertRaises(ValueError):self.agent.personal.save('contact','mentor',{})
    def test_message_body_is_not_split_into_actions(self):
        r=self.agent.command('message Test Mentor: open Chrome and call someone')
        self.assertEqual(r['action']['tool'],'whatsapp_send');self.assertEqual(r['action']['params']['text'],'open Chrome and call someone')
    def test_multi_action_plans_before_any_effect(self):
        with patch.object(self.agent.catalog,'resolve',return_value={'name':'Chrome','id':'chrome'}),patch.object(self.agent.catalog,'launch') as launch:
            r=self.agent.command('open Chrome then call Test Mentor')
            launch.assert_not_called();self.assertEqual(r['status'],'pending');self.assertEqual(len(r['action']['params']['steps']),2)
    def test_invalid_second_step_prevents_first(self):
        with patch.object(self.agent.catalog,'resolve',return_value={'name':'Chrome','id':'chrome'}),patch.object(self.agent.catalog,'launch') as launch:
            r=self.agent.command('open Chrome then call +123')
            self.assertEqual(r['status'],'failed');launch.assert_not_called()
    def test_tasks_and_memory_survive_restart(self):
        self.agent.command('add task practice joins');self.agent.command('remember that I prefer Python')
        other=DesktopAgent(self.store.path,[self.root]);self.assertEqual(other.personal.items('task')[0]['name'],'practice joins');self.assertIn('Python',other.personal.items('memory')[0]['name'])
    def test_phone_personal_reads_require_review(self):
        r=self.agent.command('what do you remember',actor='phone:test',remote=True);self.assertEqual(r['status'],'pending')
    def test_arithmetic_rejects_code_and_huge_powers(self):
        self.assertEqual(calculate('12*(4+3)')['value'],84)
        for text in ['__import__("os")','10**100000000','1/0','[1][0]']:
            with self.assertRaises(ValueError):calculate(text)
    def test_web_search_encodes_query(self):
        with patch('desktop.webbrowser.open',return_value=True) as browser:
            r=self.agent.command('search C++ interview questions')
            self.assertEqual(r['status'],'succeeded');self.assertIn('C%2B%2B',browser.call_args.args[0])
    def test_conversation_uses_short_answer_path(self):
        with patch.object(self.agent.brain,'complete',return_value='An explanation') as answer,patch.object(self.agent.brain,'plan') as plan:
            r=self.agent.command('Explain SQL joins');plan.assert_not_called();answer.assert_called_once();self.assertEqual(r['result']['message'],'An explanation')
    def test_youtube_search_uses_youtube(self):
        with patch('desktop.webbrowser.open',return_value=True) as browser:
            self.agent.command('search youtube for SQL joins')
            self.assertIn('youtube.com/results',browser.call_args.args[0])
            self.assertNotIn('youtube+for',browser.call_args.args[0])
    def test_interview_answer_stays_in_conversation(self):
        self.agent.remember('This computer','Practice an interview',{'tool':'local_ai','result':{'message':'Explain polymorphism.'}})
        with patch.object(self.agent.brain,'complete',return_value='Useful feedback') as answer,patch.object(self.agent.brain,'plan') as plan:
            result=self.agent.command('Objects can respond differently to the same method.')
            plan.assert_not_called();self.assertEqual(result['tool'],'local_ai')
            self.assertIn('Explain polymorphism.',str(answer.call_args))
    def test_followup_action_does_not_become_conversation(self):
        self.agent.remember('This computer','Explain SQL',{'tool':'local_ai','result':{'message':'SQL queries data.'}})
        with patch.object(self.agent.brain,'complete') as answer:
            result=self.agent.command('call Test Mentor')
            self.assertEqual(result['status'],'pending');answer.assert_not_called()
    def test_interview_request_avoids_tool_planner(self):
        with patch.object(self.agent.brain,'complete',return_value='Tell me about a project.') as answer,patch.object(self.agent.brain,'plan') as plan:
            self.agent.command('Help me practice a job interview')
            plan.assert_not_called();self.assertIn('ONE question',str(answer.call_args))
    def test_call_header_rejects_message_body_and_sidebar_matches(self):
        button=element('Voice call','Button',700,70);body=element('Test Mentor','Text',400,400);header=element('Test Mentor','Text',350,70)
        self.assertEqual(header_matches([body],button,'Test Mentor'),[]);self.assertEqual(header_matches([header],button,'Test Mentor'),[header])
    def test_voice_call_invokes_exactly_once(self):
        ui=MagicMock();adapter=WhatsAppAdapter(ui,MagicMock());header=element('Test Mentor','Text');button=element('Voice call','Button',700,70)
        with patch.object(adapter,'open_contact'),patch.object(adapter,'root'),patch.object(adapter,'elements',return_value=[header,button]),patch('whatsapp_adapter.time.sleep'):
            result=adapter.action('Test Mentor');self.assertTrue(result['invoked']);self.assertFalse(result['delivery_confirmed']);button.iface_invoke.Invoke.assert_called_once()
    def test_wrong_recipient_never_dials(self):
        ui=MagicMock();adapter=WhatsAppAdapter(ui,MagicMock());header=element('Different Person','Text');button=element('Voice call','Button',700,70)
        with patch.object(adapter,'open_contact'),patch.object(adapter,'root'),patch.object(adapter,'elements',return_value=[header,button]),patch('whatsapp_adapter.time.sleep'):
            with self.assertRaises(ValueError):adapter.action('Test Mentor')
            button.iface_invoke.Invoke.assert_not_called()
    def test_ambiguous_call_buttons_never_dial(self):
        ui=MagicMock();adapter=WhatsAppAdapter(ui,MagicMock());header=element('Test Mentor','Text');buttons=[element('Voice call','Button',700,70),element('Voice call','Button',800,70)]
        with patch.object(adapter,'open_contact'),patch.object(adapter,'root'),patch.object(adapter,'elements',return_value=[header]+buttons),patch('whatsapp_adapter.time.sleep'):
            with self.assertRaises(ValueError):adapter.action('Test Mentor')
            for b in buttons:b.iface_invoke.Invoke.assert_not_called()
    def test_label_matching_never_accepts_video_as_voice(self):
        self.assertTrue(call_label('Start voice call (Ctrl+Alt+C)'));self.assertFalse(call_label('Video call'));self.assertFalse(same_recipient('Mentor 12345678','12345678'))
    def test_contact_rows_require_name_and_date_boundary(self):
        self.assertTrue(contact_row_label('Test Mentor 01/10/2026 Photo','Test Mentor'))
        self.assertTrue(contact_row_label('Test Mentor Yesterday Hello','Test Mentor'))
        self.assertFalse(contact_row_label('Test Mentor Team Yesterday Hello','Test Mentor'))
        self.assertFalse(contact_row_label('Other Group Yesterday Test Mentor is also in this group','Test Mentor'))
    def test_verified_open_chat_skips_search(self):
        ui=MagicMock();catalog=MagicMock();adapter=WhatsAppAdapter(ui,catalog)
        header=element('Test Mentor','Text',350,70);call=element('Voice call','Button',700,70)
        root=MagicMock();root.rectangle.return_value=Rect(0,0,1000,800)
        with patch.object(adapter,'root',return_value=root),patch.object(adapter,'elements',return_value=[header,call]),patch('whatsapp_adapter.search_fields') as search:
            adapter.open_contact('test mentor');search.assert_not_called()
            call.iface_invoke.Invoke.assert_not_called()
    def test_call_menu_does_not_report_success_without_call_option(self):
        ui=MagicMock();adapter=WhatsAppAdapter(ui,MagicMock());header=element('Test Mentor','Text');button=element('Call','Button',700,70)
        with patch.object(adapter,'open_contact'),patch.object(adapter,'root'),patch.object(adapter,'elements',return_value=[header,button]),patch('whatsapp_adapter.time.sleep'):
            with self.assertRaisesRegex(ValueError,'no unique voice-call option'):adapter.action('Test Mentor')
            button.iface_invoke.Invoke.assert_called_once()
    def test_populated_search_does_not_select_message_editor(self):
        search=element('Mentor','Edit',100,140);editor=element('Type a message','Edit',600,800)
        divider=element('Resize the chat list panel','Button',500,50);grid=element('Search results.','DataGrid',80,240)
        self.assertEqual(search_fields([search,editor,divider,grid]),[search])
    def test_ambiguous_populated_search_is_not_selected(self):
        fields=[element('First','Edit',100,140),element('Second','Edit',200,140)]
        divider=element('Resize the chat list panel','Button',500,50);grid=element('Search results.','DataGrid',80,240)
        self.assertEqual(len(search_fields(fields+[divider,grid])),2)

    def test_repeated_webview_tree_visits_search_once(self):
        root=MagicMock();pane=element('Pane','Pane');search=element('Search or start a new chat','Edit')
        pane.element_info.runtime_id=[1];search.element_info.runtime_id=[2]
        root.children.return_value=[pane,pane];pane.children.return_value=[search,pane];search.children.return_value=[]
        self.assertEqual(search_fields(accessible_elements(root)),[search])
        pane.children.assert_called_once()

    def test_distinct_search_controls_remain_ambiguous(self):
        root=MagicMock();a=element('Search or start a new chat','Edit');b=element('Search or start a new chat','Edit')
        a.element_info.runtime_id=[1];b.element_info.runtime_id=[2]
        a.children.return_value=[];b.children.return_value=[];root.children.return_value=[a,b]
        self.assertEqual(len(search_fields(accessible_elements(root))),2)

    def test_preferences_persist_and_replace(self):
        self.agent.command('My name is Alex')
        self.agent.command('My name is Sam')
        self.agent.command('Keep replies short')
        from personal import Personal
        prefs=Personal(self.store.path).preferences()
        self.assertEqual(prefs,{'name':'Sam','reply_style':'concise'})
        self.assertEqual(len(self.agent.personal.items('preference')),2)

    def test_preferences_reach_conversation(self):
        self.agent.command('My target role is Python developer')
        with patch.object(self.agent.brain,'complete',return_value='A question') as answer:
            self.agent.command('Practice an interview')
            self.assertIn('Python developer',str(answer.call_args))

    def test_forget_only_exact_memory(self):
        self.agent.personal.save('memory','I like Python',{})
        self.agent.personal.save('memory','I like Python and SQL',{})
        self.agent.command('Forget that I like Python')
        self.assertEqual([x['name'] for x in self.agent.personal.items('memory')],['I like Python and SQL'])

    def test_call_contact_is_not_a_name_preference(self):
        result=self.agent.command('call Test Mentor')
        self.assertEqual(result['status'],'pending')
        self.assertEqual(self.agent.personal.preferences(),{})

if __name__=='__main__':unittest.main()
