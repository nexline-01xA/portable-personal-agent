"""Pure voice normalization and outcome presentation; never invent completion."""
import re
def clean_command(text):
    value=text.strip()
    value=re.sub(r'^(?:hey[ ,.!]*)?(?:waypoint|way\s*point|wait\s*point|computer|point)[ ,.!:]*','',value,flags=re.I)
    value=re.sub(r'^((?:video\s+call|whatsapp(?:\s+video)?\s+call|call|phone))\s*[,;:]\s*',r'\1 ',value,flags=re.I)
    return value.strip().rstrip('.!?')
def outcome(response):
    status=response.get('status')
    if status=='pending':
        if response.get('voice_review'):return 'review',response['voice_review']
        action=response.get('action',{});p=action.get('params',{})
        return 'review','Review '+action.get('tool','action').replace('_',' ')+(' for '+str(p.get('number') or p.get('to')) if p.get('number') or p.get('to') else '')+' in Waypoint.'
    result=response.get('result',{})
    if status=='failed':return 'error',response.get('message') or result.get('message') or 'The command failed. Check Waypoint.'
    steps=result.get('steps')
    if steps:
        messages=[outcome(x) for x in steps]
        state=next((x for x in ('error','review') if any(m[0]==x for m in messages)),'success')
        return state,' '.join(m[1] for m in messages)
    return 'success',result.get('message') or result.get('text') or response.get('message') or 'Result ready in Waypoint.'

# Only reversible exact app-launch phrases bypass a low ASR score.
DIRECT_APPS=re.compile(r'^(?:open|launch|start) (?:file explorer|windows explorer|explorer|files|whatsapp|chrome|google chrome|notepad|calculator|microsoft edge)$',re.I)
REVIEW_COMMUNICATION=re.compile(r'^(?:(?:call|video call|whatsapp (?:video )?call|phone|message)\s+.+|(?:make|start)\s+(?:a\s+)?(?:(?:video|voice|audio)\s+)?(?:whatsapp\s+)?(?:(?:video|voice|audio)\s+)?call(?:\s+(?:to|with))?\s+.+|(?:send|share)\s+.+\s+(?:to|with)\s+.+)$',re.I)
class VoiceSession:
    def __init__(self,desktop):self.desktop=desktop;self.pending=None
    def dispatch(self,result):
        text=clean_command(result.get('text',''))
        if not text:return {'status':'failed','message':'Say the wake phrase followed by your command.'}
        if text.casefold() in {'cancel','cancel action'} and self.pending:
            aid=self.pending['id'];self.pending=None
            return self.desktop.decide(aid,False)
        if text.casefold().startswith('confirm'):
            if not self.pending:return {'status':'failed','message':'No voice action is waiting for confirmation.'}
            if result.get('needs_review'):return {'status':'failed','message':'Confirmation was unclear. Please repeat the full confirmation phrase.'}
            if text.casefold()!=self.pending['phrase'].casefold():return {'status':'failed','message':'Say exactly: '+self.pending['phrase']}
            aid=self.pending['id'];self.pending=None
            return self.desktop.decide(aid,True)
        # Do not mistake guessed open-ended text for a request. Communications
        # only prepare the existing immutable reviewed action here.
        if result.get('needs_review') and not DIRECT_APPS.fullmatch(text) and not REVIEW_COMMUNICATION.fullmatch(text):
            return {'status':'failed','message':'Please repeat or type this uncertain transcript: '+text}
        response=self.desktop.command(text)
        if response.get('status')=='pending':
            action=response['action'];p=action['params'];tool=action['tool'];recipient=p.get('number','')
            if tool in {'whatsapp_call','whatsapp_send','whatsapp_file'} and len(str(p.get('text','')))<=160:
                phrase=('confirm call to ' if tool=='whatsapp_call' else 'confirm message to ')+recipient
                if tool=='whatsapp_file':phrase='confirm share '+p.get('filename','the file')+' with '+recipient
                self.pending={'id':action['id'],'phrase':phrase}
                details=('Video call' if p.get('video') else 'Voice call')+' to '+recipient if tool=='whatsapp_call' else ('File '+p.get('filename','')+' to '+recipient if tool=='whatsapp_file' else 'Message to '+recipient+': '+p['text'])
                response=dict(response,voice_review=details+'. Say Hey Computer, '+phrase+'. Or say Hey Computer, cancel action.')
        return response
