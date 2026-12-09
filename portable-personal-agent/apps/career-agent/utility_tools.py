"""Small deterministic tools that never need an LLM or shell command."""
import ast
import ctypes
import operator
import time
from ctypes import wintypes

def calculate(expression):
    if not isinstance(expression,str) or len(expression)>200:raise ValueError('Use an arithmetic expression up to 200 characters')
    operations={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.Pow:operator.pow}
    def visit(n,depth=0):
        if depth>15:raise ValueError('Expression is too complex')
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):result=n.value
        elif isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):result=(-1 if isinstance(n.op,ast.USub) else 1)*visit(n.operand,depth+1)
        elif isinstance(n,ast.BinOp) and type(n.op) in operations:
            left,right=visit(n.left,depth+1),visit(n.right,depth+1)
            if isinstance(n.op,ast.Pow) and abs(right)>8:raise ValueError('Exponent limit is 8')
            result=operations[type(n.op)](left,right)
        else:raise ValueError('Only numbers and arithmetic operators are supported')
        if type(result) not in (int,float) or abs(result)>1e15:raise ValueError('Result is outside the calculator range')
        return result
    try:value=visit(ast.parse(expression,mode='eval').body)
    except (SyntaxError,ZeroDivisionError,OverflowError) as exc:raise ValueError('Invalid arithmetic expression') from exc
    return {'message':expression+' = '+str(value),'value':value}

def media_control(action):
    keys={'volume_up':0xAF,'volume_down':0xAE,'mute':0xAD,'play_pause':0xB3,'next_track':0xB0,'previous_track':0xB1}
    if action not in keys:raise ValueError('Unsupported media control')
    # A fixed multimedia key; never user-provided keystroke syntax.
    user32=ctypes.windll.user32
    user32.keybd_event.argtypes=[wintypes.BYTE,wintypes.BYTE,wintypes.DWORD,ctypes.c_size_t]
    user32.keybd_event(keys[action],0,0,0);user32.keybd_event(keys[action],0,2,0)
    return {'message':{'play_pause':'Toggled the active Windows media session. Check the player to confirm playback.','next_track':'Skipped to the next track in the active Windows media session.','previous_track':'Returned to the previous track in the active Windows media session.','mute':'Toggled Windows mute.','volume_up':'Raised Windows volume.','volume_down':'Lowered Windows volume.'}[action],'accepted':True,'verified':False}
