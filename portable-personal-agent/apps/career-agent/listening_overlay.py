"""Non-activating, click-through Windows listening border; stdin carries state only."""
import ctypes,json,queue,sys,threading,tkinter as tk
from ctypes import wintypes
PALETTE={'success':('#20dfb2','Done'),'listening':('#20dfb2','Listening…'),'processing':('#74aaff','Working on your command…'),'review':('#ffc36b','Check Waypoint to review'),'unclear':('#ffc36b','Please repeat your command'),'error':('#ff8c8c','Voice needs attention')}
root=tk.Tk();root.withdraw();events=queue.Queue();windows=[];timer=None
u=ctypes.windll.user32
u.GetParent.argtypes=[wintypes.HWND];u.GetParent.restype=wintypes.HWND
u.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];u.GetWindowLongW.restype=ctypes.c_long
u.SetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int,ctypes.c_long]
u.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]

def dismiss():
    global windows,timer
    if timer:root.after_cancel(timer);timer=None
    for window in windows:window.destroy()
    windows=[]
def panel(x,y,w,h,color,label=None):
    window=tk.Toplevel(root);window.withdraw();window.overrideredirect(True)
    window.configure(bg=color);window.geometry(f'{w}x{h}+{x}+{y}');window.attributes('-topmost',True)
    if label:tk.Label(window,text='Waypoint  ·  '+label,bg=color,fg='#101d29',font=('Segoe UI',11,'bold'),padx=16,wraplength=550).pack(expand=True,fill='both')
    window.update_idletasks();hwnd=u.GetParent(window.winfo_id()) or window.winfo_id()
    # Transparent to input, absent from Alt-Tab, and never activate/focus.
    style=u.GetWindowLongW(hwnd,-20);u.SetWindowLongW(hwnd,-20,style|0x08000000|0x20|0x80|0x80000)
    window.attributes('-alpha',.93);window.deiconify()
    u.SetWindowPos(hwnd,-1,x,y,w,h,0x10|0x40)
    windows.append(window)
def show(event):
    state=event.get("state","idle")
    global timer
    dismiss()
    if state not in PALETTE:return
    color,label=PALETTE[state];label=event.get('message') or label;width=root.winfo_screenwidth();height=root.winfo_screenheight();edge=5
    panel(0,0,width,edge,color);panel(0,height-edge,width,edge,color)
    panel(0,edge,edge,height-2*edge,color);panel(width-edge,edge,edge,height-2*edge,color)
    panel(max(0,(width-600)//2),18,min(600,width),72,color,label[:240])
    if state in {'review','unclear','error','success'}:timer=root.after(5000,dismiss)
def read():
    for line in sys.stdin:
        try:events.put(json.loads(line))
        except (ValueError,KeyError):pass
    events.put('quit')
def poll():
    while not events.empty():
        state=events.get()
        if state=='quit':root.destroy();return
        show(state)
    root.after(60,poll)
threading.Thread(target=read,daemon=True).start();root.after(60,poll)
print('READY',flush=True)
root.mainloop()
