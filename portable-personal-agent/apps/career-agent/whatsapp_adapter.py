"""WhatsApp contact selection and reviewed communication using accessible controls.

Recipient evidence must be in the chat header beside the call controls; sidebar text
or an old message mentioning the recipient is not evidence of the active chat.
"""
import re
import time
from collections import deque

def element_identity(element):
    try:
        runtime_id=tuple(element.element_info.runtime_id or [])
        if runtime_id:return runtime_id
        info=element.element_info;rect=element.rectangle();parent=element.parent()
        parent_info=parent.element_info if parent else None
        return ('no-runtime-id',info.process_id,info.control_type,info.automation_id,info.name,
                rect.left,rect.top,rect.right,rect.bottom,
                tuple(parent_info.runtime_id or []) if parent_info else (),
                parent_info.control_type if parent_info else '',parent_info.name if parent_info else '')
    except Exception:return ('wrapper',id(element))

def accessible_elements(root,limit=2000):
    """Traverse WebView containers even when only actionable leaves have IDs."""
    queue=deque(root.children());seen=set();result=[];visited=0
    while queue and visited<limit:
        element=queue.popleft()
        visited+=1
        identity=tuple(element.element_info.runtime_id or [])
        if not identity:
            # Microsoft Edge WebView containers can omit RuntimeId. Traverse
            # those containers to reach their children, but never return them
            # as action targets. A structural key prevents cycles.
            info=None
            try:
                info=element.element_info;rect=element.rectangle();parent=element.parent()
                parent_info=parent.element_info if parent else None
                identity=('container',info.process_id,info.control_type,info.automation_id,info.name,
                          rect.left,rect.top,rect.right,rect.bottom,
                          tuple(parent_info.runtime_id or []) if parent_info else (),
                          parent_info.control_type if parent_info else '',parent_info.name if parent_info else '')
            except Exception:
                identity=('container',id(element))
            if identity in seen:continue
            seen.add(identity)
            try:
                # Some WebView controls (notably Search/Edit and icon Buttons)
                # have no RuntimeId. Keep them as targets only when they are
                # visible actionable leaves; no-id layout containers are only
                # traversed.
                if info is not None and info.control_type in {'Edit','ComboBox','Button','TabItem','Text','ListItem','DataItem'} and element.is_visible():
                    result.append(element)
            except Exception:pass
            try:queue.extend(element.children())
            except Exception:pass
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

def search_fields(elements,bounds=None):
    fields=[e for e in elements if e.element_info.control_type in {'Edit','ComboBox'} and e.is_enabled() and
            (re.search(r'search.*(?:chat|name)|search or start',e.window_text(),re.I) or normalized(e.window_text()) in {'search','search chats','search people'})]
    if fields:return fields
    # A populated WebView search field has its current value as its name.
    # Bind it to the chat-list pane and above its grid, never the message editor.
    dividers=[e for e in elements if e.element_info.control_type=='Button' and normalized(e.window_text())=='resize the chat list panel']
    grids=[e for e in elements if e.element_info.control_type=='DataGrid']
    if len(dividers)==1 and grids:
        edge=dividers[0].rectangle().left;top=min(e.rectangle().top for e in grids)
        fields=[e for e in elements if e.element_info.control_type in {'Edit','ComboBox'} and e.is_enabled() and e.rectangle().right<=edge and e.rectangle().bottom<=top]
        if fields:return fields
    # Current WhatsApp builds can expose the search bar as an unnamed Edit
    # above the chat list, with no DataGrid/resize-divider automation names.
    # Bound the fallback to that left-pane header region and require uniqueness.
    if bounds is not None:
        left,top,width,height=bounds.left,bounds.top,(bounds.right-bounds.left),(bounds.bottom-bounds.top)
        candidates=[]
        for element in elements:
            if element.element_info.control_type not in {'Edit','ComboBox'} or not element.is_enabled():continue
            rect=element.rectangle()
            if (rect.left>=left+width*.04 and rect.right<=left+width*.48 and
                rect.top>=top+height*.07 and rect.top<=top+height*.36 and
                (rect.right-rect.left)>=width*.18 and (rect.bottom-rect.top)<=70):candidates.append(element)
        if len(candidates)==1:return candidates
    return []

def search_buttons(elements):
    names={'search','search chats','search in chats','search or start a new chat'}
    return [e for e in elements if e.element_info.control_type in {'Button','TabItem'} and e.is_visible() and e.is_enabled() and
            (normalized(e.window_text()) in names or re.fullmatch(r'search(?: chats)?(?: button)?',normalized(e.window_text())))]

def press_control(element):
    try:element.iface_invoke.Invoke()
    except Exception:element.click_input()

def current_value(element):
    try:
        value=element.iface_value.CurrentValue
        return value if isinstance(value,str) else None
    except Exception:
        try:
            value=element.window_text()
            return value if value and normalized(value) not in {'search','search chats','search people'} else None
        except Exception:return None
def header_matches(elements,button,recipient):
    rect=button.rectangle();found=[]
    for element in elements:
        if not element.is_visible() or element.element_info.control_type not in {'Text','Button'}:continue
        if not same_recipient(element.window_text(),recipient):continue
        r=element.rectangle()
        if r.right<=rect.left and abs((r.top+r.bottom)-(rect.top+rect.bottom))<=100 and r.width()>0:found.append(element)
    return found

def chat_rows(elements,recipient,bounds):
    """Find exact chat names inside the chat list, excluding message previews."""
    dividers=[e for e in elements if e.element_info.control_type=='Button' and normalized(e.window_text())=='resize the chat list panel']
    if len(dividers)>1:return []
    edge=dividers[0].rectangle().left if dividers else bounds.left+int((bounds.right-bounds.left)*.48)
    rows=[]
    for e in elements:
        if e.element_info.control_type not in {'DataItem','ListItem'} or not e.is_enabled():continue
        r=e.rectangle()
        if not (bounds.left<=r.left<r.right<=edge and bounds.top<=r.top<r.bottom<=bounds.bottom):continue
        if contact_row_label(e.window_text(),recipient):rows.append(e);continue
        # Some builds expose the name as a child of the row.
        try:
            names=[c for c in e.descendants()[:80] if c.element_info.control_type=='Text' and same_recipient(c.window_text(),recipient)]
            if len(names)==1:rows.append(e)
        except Exception:continue
    rows=list({element_identity(e):e for e in rows}.values())
    # WebView can expose a row and a nested cell for the same chat.
    # Keep the outer row when one completely contains the other.
    def contains(outer,inner):
        a,b=outer.rectangle(),inner.rectangle()
        return (a.left<=b.left and a.top<=b.top and a.right>=b.right and a.bottom>=b.bottom
                and (a.left,a.top,a.right,a.bottom)!=(b.left,b.top,b.right,b.bottom))
    return [row for row in rows if not any(contains(other,row) for other in rows if other is not row)]

def window_foreground(window):
    import ctypes
    from ctypes import wintypes
    user=ctypes.windll.user32
    user.GetForegroundWindow.restype=wintypes.HWND
    user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];user.GetAncestor.restype=wintypes.HWND
    hwnd=user.GetForegroundWindow();target=int(window['id'])
    return bool(hwnd) and int(user.GetAncestor(hwnd,3) or hwnd)==int(user.GetAncestor(target,3) or target)

def click_in_whatsapp(element,window):
    from windows_apps import focus_window
    if not focus_window(window['id']) or not window_foreground(window):
        raise ValueError('WhatsApp could not come to the front')
    # Check the actual window under the control before using a mouse event.
    import ctypes
    from ctypes import wintypes
    user=ctypes.windll.user32
    user.WindowFromPoint.argtypes=[wintypes.POINT];user.WindowFromPoint.restype=wintypes.HWND
    user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];user.GetAncestor.restype=wintypes.HWND
    rect=element.rectangle()
    if not element.is_visible() or (rect.right-rect.left)<=0 or (rect.bottom-rect.top)<=0:raise ValueError('WhatsApp control is unavailable')
    point=wintypes.POINT((rect.left+rect.right)//2,(rect.top+rect.bottom)//2)
    hit=user.WindowFromPoint(point);target=int(window['id'])
    if not hit or int(user.GetAncestor(hit,3) or hit)!=int(user.GetAncestor(target,3) or target):
        raise ValueError('WhatsApp control is covered or unavailable')
    element.click_input()

def enter_chat_search(search,recipient,window):
    """Generate real input events so WebView runs its search handler."""
    from interaction import unicode_input
    from pywinauto.keyboard import send_keys
    # Setting the UIA value alone can leave WebView's search handler idle.
    # Click the verified search field and generate keyboard input instead.
    def foreground():return window_foreground(window)
    click_in_whatsapp(search,window)
    time.sleep(.15)
    if not foreground():raise ValueError('WhatsApp search could not receive focus')
    send_keys('^a')
    unicode_input(recipient,foreground)
    time.sleep(.3)
    if current_value(search) not in (None,recipient):raise ValueError('WhatsApp search text could not be verified')

def refresh_chat_search(search,recipient,window):
    """Refresh the search handler without repeating a message or call."""
    from pywinauto.keyboard import send_keys
    from interaction import unicode_input
    click_in_whatsapp(search,window)
    if not window_foreground(window):raise ValueError('WhatsApp lost focus')
    send_keys('^a')
    unicode_input(recipient,lambda:window_foreground(window))
    # A real key event makes WebView dispatch its input event even when the
    # accessibility value already contained the search text.
    if window_foreground(window):send_keys('{SPACE}{BACKSPACE}')

class WhatsAppAdapter:
    def __init__(self,interaction,catalog):self.ui=interaction;self.catalog=catalog
    def root(self,d):
        window=self.ui.target('WhatsApp');return d.window(handle=int(window['id'])).wrapper_object()
    def elements(self,root):return accessible_elements(root)
    def select_chat_row(self,root,recipient,window):
        rows=chat_rows(self.elements(root),recipient,root.rectangle())
        if len(rows)!=1:return False
        try:rows[0].iface_invoke.Invoke()
        except Exception:
            try:rows[0].iface_selection_item.Select()
            except Exception:click_in_whatsapp(rows[0],window)
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            time.sleep(.3)
            with self.ui.desktop() as d:
                root=self.root(d);elements=self.elements(root)
                if any(header_matches(elements,b,recipient) for b in elements if e_call_button(b)):return True
        raise ValueError('WhatsApp did not open the verified chat. No message or call was made.')
    def open_contact(self,recipient):
        self.catalog.launch('WhatsApp')
        if re.fullmatch(r'[+\d ()-]+',recipient):self.ui.whatsapp(re.sub(r'\D','',recipient));return
        with self.ui.desktop() as d:
            # Activation can return the Store wrapper before its content window
            # is restored. Re-resolve the window until usable controls arrive.
            deadline=time.monotonic()+10
            while True:
                try:
                    root=self.root(d);elements=self.elements(root)
                    bounds=root.rectangle()
                    if bounds.left>-30000 and bounds.top>-30000 and elements:break
                except Exception:pass
                if time.monotonic()>=deadline:
                    raise ValueError('WhatsApp did not finish restoring its window. No call was made.')
                time.sleep(.3)
            existing=[e for e in elements if e.element_info.control_type=='Button' and e.is_enabled() and (call_label(e.window_text()) or normalized(e.window_text()) in {'video call','call','start call'})]
            if any(header_matches(elements,b,recipient) for b in existing):return
            # A visible exact chat can be opened directly. Search is only
            # needed when the requested chat is outside the current list.
            if self.select_chat_row(root,recipient,self.ui.target('WhatsApp')):return
            fields=search_fields(elements,bounds)
            if len(fields)!=1:
                # New WhatsApp builds can hide chat search behind the Chats
                # tab or a search icon. Open only a unique, named control.
                chats=[e for e in elements if e.element_info.control_type in {'Button','TabItem'} and e.is_visible() and e.is_enabled() and normalized(e.window_text())=='chats']
                if len(chats)==1:
                    try:press_control(chats[0])
                    except Exception:pass
                    deadline=time.monotonic()+2
                    while time.monotonic()<deadline:
                        time.sleep(.2);elements=self.elements(root);bounds=root.rectangle();fields=search_fields(elements,bounds)
                        if len(fields)==1:break
                if len(fields)!=1:
                    buttons=search_buttons(elements)
                    if len(buttons)==1:
                        try:press_control(buttons[0])
                        except Exception:pass
                        deadline=time.monotonic()+2
                        while time.monotonic()<deadline:
                            time.sleep(.2);elements=self.elements(root);bounds=root.rectangle();fields=search_fields(elements,bounds)
                            if len(fields)==1:break
            if len(fields)!=1:raise ValueError('WhatsApp did not expose a unique chat search field. No message or call was made.')
            search=fields[0]
            try:enter_chat_search(search,recipient,self.ui.target('WhatsApp'))
            except Exception as exc:
                raise ValueError('WhatsApp could not enter the chat search. No message or call was made. '+str(exc)) from None
            deadline=time.monotonic()+12;unique={};refreshed=False;window=self.ui.target('WhatsApp')
            while time.monotonic()<deadline:
                time.sleep(.4)
                root=self.root(d)
                elements=self.elements(root)
                fresh_fields=search_fields(elements,root.rectangle())
                if len(fresh_fields)==1:
                    search=fresh_fields[0];value=current_value(search)
                    if value and value!=recipient:raise ValueError('WhatsApp search changed while selecting the contact. No call was made.')
                matches=chat_rows(elements,recipient,root.rectangle())
                unique={element_identity(e):e for e in matches}
                if unique:break
                if not refreshed and time.monotonic()>deadline-8 and len(fresh_fields)==1:
                    refreshed=True
                    refresh_chat_search(search,recipient,window)
            if len(unique)!=1:raise ValueError('WhatsApp did not return one exact contact named '+recipient+'. Use the full unique name or international number.')
            selected=next(iter(unique.values()))
            if selected.element_info.control_type in {'DataItem','ListItem'}:
                from windows_apps import focus_window
                try:
                    window=self.ui.target('WhatsApp')
                    if not focus_window(window['id']):raise ValueError('WhatsApp could not come to the front')
                    bounds=root.rectangle();rect=selected.rectangle()
                    if not (selected.is_visible() and selected.is_enabled() and bounds.left<=rect.left<rect.right<=bounds.right and bounds.top<=rect.top<rect.bottom<=bounds.bottom):raise ValueError('Contact row changed before opening')
                    fresh=chat_rows(self.elements(root),recipient,bounds)
                    if len(fresh)!=1 or element_identity(fresh[0])!=element_identity(selected):raise ValueError('Contact row changed before opening')
                    # This WebView exposes rows without Invoke or SelectionItem.
                    # Click the exact verified row and verify the chat header below.
                    click_in_whatsapp(fresh[0],window)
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
