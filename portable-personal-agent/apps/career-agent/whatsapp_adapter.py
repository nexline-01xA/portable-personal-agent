"""WhatsApp contact selection and reviewed communication using accessible controls.

Recipient evidence must be in the chat header beside the call controls; sidebar text
or an old message mentioning the recipient is not evidence of the active chat.
"""
import re
import time
from collections import deque

def accessible_elements(root,limit=2000):
    """Walk once per runtime identity; WebView wrapper trees may contain cycles."""
    queue=deque(root.children());seen=set();result=[]
    while queue and len(seen)<limit:
        element=queue.popleft()
        identity=tuple(element.element_info.runtime_id or [])
        if not identity:
            # A stale provider node can disappear during activation. Never use
            # it as an action target, but keep inspecting its live siblings.
            continue
        if identity in seen:continue
        seen.add(identity)
        if element.is_visible():result.append(element)
        queue.extend(element.children())
    return result

def normalized(value):return ' '.join(value.casefold().split())
def same_recipient(value,recipient):
    if re.fullmatch(r'[+\d ()-]+',recipient):return re.sub(r'\D','',value)==re.sub(r'\D','',recipient) and not re.search('[a-zA-Z]',value)
    return normalized(value)==normalized(recipient)
def call_label(value):
    value=normalized(value)
    return bool(re.fullmatch(r'(?:start )?(?:voice|audio) call(?:\s*\([^)]*\))?',value))

def contact_row_label(value,recipient):
    # WebView grid cells append the last-message date and preview to the name.
    # Only accept a complete name followed by a recognizable date boundary.
    name=normalized(recipient);label=normalized(value)
    if label==name:return True
    if not label.startswith(name+' '):return False
    return bool(re.match(r'^(?:\d{1,2}/\d{1,2}/\d{2,4}|\d{1,2}:\d{2}(?:\s*[ap]m)?|today|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?:\s|$)',label[len(name)+1:]))

def search_fields(elements):
    fields=[e for e in elements if e.element_info.control_type=='Edit' and re.search(r'search.*(?:chat|name)|search or start',e.window_text(),re.I)]
    if fields:return fields
    # A populated WebView search field has its current value as its name.
    # Bind it to the chat-list pane and above its grid, never the message editor.
    dividers=[e for e in elements if e.element_info.control_type=='Button' and normalized(e.window_text())=='resize the chat list panel']
    grids=[e for e in elements if e.element_info.control_type=='DataGrid']
    if len(dividers)!=1 or not grids:return []
    edge=dividers[0].rectangle().left;top=min(e.rectangle().top for e in grids)
    return [e for e in elements if e.element_info.control_type=='Edit' and e.rectangle().right<=edge and e.rectangle().bottom<=top]
def header_matches(elements,button,recipient):
    rect=button.rectangle();found=[]
    for element in elements:
        if not element.is_visible() or element.element_info.control_type not in {'Text','Button'}:continue
        if not same_recipient(element.window_text(),recipient):continue
        r=element.rectangle()
        if r.right<=rect.left and abs((r.top+r.bottom)-(rect.top+rect.bottom))<=100 and r.width()>0:found.append(element)
    return found

class WhatsAppAdapter:
    def __init__(self,interaction,catalog):self.ui=interaction;self.catalog=catalog
    def root(self,d):
        window=self.ui.target('WhatsApp');return d.window(handle=int(window['id'])).wrapper_object()
    def elements(self,root):return accessible_elements(root)
    def open_contact(self,recipient):
        self.catalog.launch('WhatsApp')
        if re.fullmatch(r'[+\d ()-]+',recipient):self.ui.whatsapp(re.sub(r'\D','',recipient));return
        with self.ui.desktop() as d:
            # Activation can return the Store wrapper before its content window
            # is restored. Re-resolve the window until usable controls arrive.
            deadline=time.monotonic()+10
            while True:
                root=self.root(d);elements=self.elements(root)
                bounds=root.rectangle()
                if bounds.left>-30000 and bounds.top>-30000 and elements:break
                if time.monotonic()>=deadline:
                    raise ValueError('WhatsApp did not finish restoring its window. No call was made.')
                time.sleep(.3)
            existing=[e for e in elements if e.element_info.control_type=='Button' and e.is_enabled() and (call_label(e.window_text()) or normalized(e.window_text()) in {'video call','call','start call'})]
            if any(header_matches(elements,b,recipient) for b in existing):return
            fields=search_fields(elements)
            if len(fields)!=1:raise ValueError('WhatsApp chat search is unavailable. Open the Chats tab and retry.')
            search=fields[0]
            try:search.iface_value.SetValue(recipient)
            except Exception:raise ValueError('WhatsApp search does not support accessible text entry in this version.') from None
            deadline=time.monotonic()+8;unique={}
            while time.monotonic()<deadline:
                time.sleep(.4)
                if search.iface_value.CurrentValue!=recipient:raise ValueError('WhatsApp search changed while selecting the contact. No call was made.')
                matches=[]
                for element in self.elements(root):
                    if element.element_info.control_type=='DataItem' and bool(element.element_info.element.CurrentIsKeyboardFocusable) and contact_row_label(element.window_text(),recipient):
                        ancestor=element
                        for _ in range(6):
                            ancestor=ancestor.parent()
                            if ancestor.element_info.control_type=='DataGrid':
                                matches.append(element);break
                        continue
                    if not same_recipient(element.window_text(),recipient):continue
                    if element.element_info.control_type not in {'Text','Button','ListItem'}:continue
                    candidate=element
                    for _ in range(4):
                        if candidate.element_info.control_type in {'ListItem','Button'}:break
                        candidate=candidate.parent()
                    if candidate.element_info.control_type in {'ListItem','Button'}:matches.append(candidate)
                unique={tuple(e.element_info.runtime_id):e for e in matches}
                if unique:break
            if len(unique)!=1:raise ValueError('WhatsApp did not return one exact contact named '+recipient+'. Use the full unique name or international number.')
            selected=next(iter(unique.values()))
            if selected.element_info.control_type=='DataItem':
                from windows_apps import focus_window
                try:
                    window=self.ui.target('WhatsApp')
                    if not focus_window(window['id']):raise ValueError('WhatsApp could not come to the front')
                    bounds=root.rectangle();rect=selected.rectangle()
                    if not (selected.is_visible() and selected.is_enabled() and contact_row_label(selected.window_text(),recipient) and bounds.left<=rect.left<rect.right<=bounds.right and bounds.top<=rect.top<rect.bottom<=bounds.bottom):raise ValueError('Contact row changed before opening')
                    rows=[e for e in self.elements(root) if e.element_info.control_type=='DataItem' and bool(e.element_info.element.CurrentIsKeyboardFocusable) and e.rectangle().left==rect.left and e.rectangle().right==rect.right]
                    first=min(rows,key=lambda e:e.rectangle().top) if rows else None
                    if first is None or tuple(first.element_info.runtime_id)!=tuple(selected.element_info.runtime_id):raise ValueError('Exact contact is not the first search result')
                    # Activate the verified first search result via WhatsApp's
                    # search keyboard navigation, rather than a screen coordinate.
                    search.set_focus()
                    for _ in range(10):
                        if search.has_keyboard_focus():break
                        time.sleep(.1)
                    if not search.has_keyboard_focus():
                        if search.iface_value.CurrentValue!=recipient:raise ValueError('Search changed before activation')
                        search.click_input()
                        for _ in range(10):
                            if search.has_keyboard_focus():break
                            time.sleep(.1)
                    if not search.has_keyboard_focus():raise ValueError('Search did not receive focus')
                    from pywinauto.keyboard import send_keys
                    send_keys('{DOWN}{ENTER}')
                except ValueError:raise
                except Exception as exc:raise ValueError('WhatsApp could not open the selected contact ('+type(exc).__name__+'). No call was made.') from None
            else:
                try:selected.iface_invoke.Invoke()
                except Exception:
                    try:selected.iface_selection_item.Select()
                    except Exception:raise ValueError('Could not select the exact WhatsApp contact') from None
            for _ in range(12):
                time.sleep(.3);current=self.elements(root)
                buttons=[e for e in current if e.element_info.control_type=='Button' and (call_label(e.window_text()) or normalized(e.window_text()) in {'video call','call','start call'})]
                if any(header_matches(current,b,recipient) for b in buttons):return
            raise ValueError('The contact was found, but WhatsApp did not open its verified chat. No call was made.')
    def action(self,recipient,text=None,video=False):
        self.open_contact(recipient)
        for _ in range(16):
            time.sleep(.4)
            with self.ui.desktop() as d:
                root=self.root(d);elements=self.elements(root)
                calls=[e for e in elements if e.element_info.control_type=='Button' and e.is_enabled() and (call_label(e.window_text()) or normalized(e.window_text()) in {'call','start call','video call','start video call'})]
                evidence=[(b,header_matches(elements,b,recipient)) for b in calls]
                evidence=[(b,h) for b,h in evidence if h]
                if not evidence:continue
                header=evidence[0][1][0]
                if text is not None:
                    editors=[e for e in elements if e.element_info.control_type=='Edit' and re.search(r'type (?:a )?message|message to',e.window_text(),re.I)]
                    if len(editors)!=1:raise ValueError('Could not identify one message editor in the verified WhatsApp chat')
                    editor=editors[0]
                    try:
                        value=editor.iface_value
                        if value.CurrentValue and value.CurrentValue!=text:raise ValueError('WhatsApp already has a different draft. Clear or send it first.')
                        value.SetValue(text)
                        if value.CurrentValue!=text:raise ValueError('WhatsApp draft text did not match the reviewed message')
                    except ValueError:raise
                    except Exception:raise ValueError('This WhatsApp editor does not support verified text entry') from None
                    elements=self.elements(root)
                    buttons=[e for e in elements if e.element_info.control_type=='Button' and e.is_enabled() and normalized(e.window_text()) in {'send','send message'}]
                else:
                    buttons=[b for b,h in evidence if ('video' in normalized(b.window_text()))==video]
                    if not video:buttons=[b for b in buttons if call_label(b.window_text())] or [b for b in buttons if normalized(b.window_text()) in {'call','start call'}]
                if len(buttons)!=1:raise ValueError('Could not identify one '+('Send' if text is not None else 'call')+' control for the verified recipient')
                if not header.is_visible() or not same_recipient(header.window_text(),recipient):raise ValueError('Recipient changed before the action; stopped')
                if text is not None and editor.iface_value.CurrentValue!=text:raise ValueError('Message changed before sending; stopped')
                button=buttons[0];label=normalized(button.window_text())
                try:button.iface_invoke.Invoke()
                except Exception:raise ValueError('Action outcome unknown. Check WhatsApp before retrying; nothing will be retried automatically.') from None
                if text is None and label in {'call','start call'}:
                    time.sleep(.3)
                    options=[e for e in self.elements(root) if e.element_info.control_type in {'MenuItem','Button'} and e.is_enabled() and call_label(e.window_text())]
                    if len(options)==1 and header.is_visible() and same_recipient(header.window_text(),recipient):
                        try:options[0].iface_invoke.Invoke()
                        except Exception:raise ValueError('Call menu action outcome unknown. Check WhatsApp before retrying.') from None
                    else:raise ValueError('WhatsApp opened its call menu, but no unique voice-call option was verified. A call is not confirmed; check WhatsApp before retrying.')
                return {'message':('Send requested' if text is not None else ('Video' if video else 'Voice')+' call requested')+' for '+recipient+'. '+('Delivery is not confirmed.' if text is not None else 'Check WhatsApp for ringing or connection status.'),'recipient':recipient,'invoked':True,'delivery_confirmed':False}
        raise ValueError('WhatsApp did not expose the requested recipient in its chat header beside the call controls. No call or message was sent. Use the exact saved contact name, or select the chat in WhatsApp and retry.')

    def send_file(self,recipient,path):
        """Attach and send one reviewed file only in an exactly verified chat."""
        from pathlib import Path
        self.open_contact(recipient)
        with self.ui.desktop() as d:
            root=self.root(d);elements=self.elements(root)
            attach=[e for e in elements if e.element_info.control_type=='Button' and normalized(e.window_text()) in {'attach','attach file'} and e.is_enabled()]
            if len(attach)!=1 or not any(header_matches(elements,b,recipient) for b in elements if e_call_button(b)):
                raise ValueError('WhatsApp recipient is not verified; no file was shared')
            attach[0].iface_invoke.Invoke()
            time.sleep(.3);elements=self.elements(root)
            docs=[e for e in elements if e.element_info.control_type in {'Button','MenuItem'} and normalized(e.window_text()) in {'document','document...','file'} and e.is_enabled()]
            if len(docs)!=1:raise ValueError('WhatsApp did not show one Document option; no file was shared')
            docs[0].iface_invoke.Invoke()
            deadline=time.monotonic()+10;dialog=None
            while time.monotonic()<deadline:
                candidates=[w for w in d.windows() if w.element_info.control_type=='Window' and normalized(w.window_text()) in {'open','open file'}]
                if len(candidates)==1:dialog=candidates[0];break
                time.sleep(.2)
            if dialog is None:raise ValueError('Windows file picker did not open; no file was shared')
            edits=[e for e in dialog.descendants() if e.element_info.control_type=='Edit' and e.is_visible()]
            if not edits:raise ValueError('File picker has no filename field; no file was shared')
            filename=Path(path).name
            edits[-1].set_edit_text(str(path))
            buttons=[e for e in dialog.descendants() if e.element_info.control_type=='Button' and normalized(e.window_text()) in {'open','select'} and e.is_enabled()]
            if len(buttons)!=1:raise ValueError('File picker has no unique Open button; no file was shared')
            buttons[0].iface_invoke.Invoke()
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            with self.ui.desktop() as d:
                root=self.root(d);elements=self.elements(root)
                if not any(header_matches(elements,b,recipient) for b in elements if e_call_button(b)):
                    time.sleep(.2);continue
                names=[normalized(e.window_text()) for e in elements if e.element_info.control_type=='Text']
                if not any(filename.casefold()==name for name in names):time.sleep(.2);continue
                sends=[e for e in elements if e.element_info.control_type=='Button' and e.is_enabled() and normalized(e.window_text()) in {'send','send document'}]
                if len(sends)!=1:raise ValueError('WhatsApp did not show one Send control for the selected file')
                try:sends[0].iface_invoke.Invoke()
                except Exception:raise ValueError('File send outcome is unknown. Check the verified WhatsApp chat before retrying; Waypoint will not retry automatically.') from None
                return {'message':'WhatsApp accepted the file send for '+recipient+': '+filename+'. Delivery is not confirmed.','recipient':recipient,'file':filename,'invoked':True,'delivery_confirmed':False}
        raise ValueError('WhatsApp did not show the selected file in the verified chat. No file was sent.')

def e_call_button(element):
    return element.element_info.control_type=='Button' and (call_label(element.window_text()) or normalized(element.window_text()) in {'call','start call','video call','start video call'})
