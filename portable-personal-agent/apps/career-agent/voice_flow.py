"""Pure voice normalization and outcome presentation; never invent completion."""
import re
def clean_command(text):
    value=text.strip()
    value=re.sub(r'^(?:hey[ ,.!]*)?(?:waypoint|way point|wait point|computer)[ ,.!:]*','',value,flags=re.I)
    return value.strip().rstrip('.!?')
def outcome(response):
    status=response.get('status')
    if status=='pending':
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
