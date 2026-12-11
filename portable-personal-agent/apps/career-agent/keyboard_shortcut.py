"""Windows-only global keyboard sequence to bring Waypoint to the foreground."""
from __future__ import annotations

import ctypes
import os
import threading
import time
import webbrowser
from pathlib import Path


class KeyboardShortcut:
    """Watch only for a fast 999 sequence; never suppress or record keystrokes."""

    def __init__(self, url: str, disabled_flag: Path, on_nine=None):
        self.url = url
        self.disabled_flag = Path(disabled_flag)
        self.on_nine = on_nine
        self.enabled = not self.disabled_flag.exists()
        self.active = False
        self.error = ''
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._lock = threading.RLock()

    def snapshot(self):
        with self._lock:
            supported = os.name == 'nt'
            active = bool(self.enabled and supported and self.active)
            return {
                'enabled': bool(self.enabled and supported),
                'active': active,
                'supported': supported,
                'sequence': '999',
                'message': self.error or ('Press 9 once to hide the listening banner; type 999 quickly to open Waypoint' if active else 'Press 9 to hide the listening banner; the 999 shortcut is off' if supported and not self.enabled else 'Starting the Windows keyboard shortcut' if self.enabled and supported else 'Keyboard shortcut is off'),
            }

    def start(self):
        with self._lock:
            if (not self.enabled and not self.on_nine) or os.name != 'nt':
                return self.snapshot()
            if self._thread and self._thread.is_alive():
                return self.snapshot()
            self.error = ''
            self.active = False
            self._thread = threading.Thread(target=self._listen, name='Waypoint-999-shortcut', daemon=True)
            self._thread.start()
        return self.snapshot()

    def set_enabled(self, enabled: bool):
        if not isinstance(enabled, bool):
            raise ValueError('enabled must be true or false')
        with self._lock:
            self.enabled = enabled
            if enabled:
                self.disabled_flag.unlink(missing_ok=True)
            else:
                self.disabled_flag.parent.mkdir(parents=True, exist_ok=True)
                self.disabled_flag.write_text('disabled', encoding='utf-8')
                self.active = False
                if self._thread_id and not self.on_nine:
                    ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)
                if not self.on_nine:
                    self._thread = None
                    self._thread_id = 0
        if enabled:
            return self.start()
        return self.snapshot()

    def stop(self):
        with self._lock:
            self.enabled = False
            self.active = False
            if self._thread_id and os.name == 'nt':
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)
            self._thread = None
            self._thread_id = 0

    def _listen(self):
        if os.name != 'nt':
            return

        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        HC_ACTION = 0
        WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101
        WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0104, 0x0105
        WH_KEYBOARD_LL = 13
        VK_NINE = {0x39, 0x69}  # top-row 9 and numpad 9
        MODIFIERS = {0x10, 0x11, 0x12, 0x5B, 0x5C}  # Shift, Ctrl, Alt, Windows keys

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [
                ('vkCode', wintypes.DWORD),
                ('scanCode', wintypes.DWORD),
                ('flags', wintypes.DWORD),
                ('time', wintypes.DWORD),
                ('dwExtraInfo', ctypes.c_size_t),
            ]

        LRESULT = ctypes.c_ssize_t
        WPARAM = ctypes.c_size_t
        LPARAM = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, WPARAM, LPARAM)
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, WPARAM, LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        user32.GetMessageW.restype = ctypes.c_int
        user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = ctypes.c_void_p
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        last_digit_at = 0.0
        count = 0
        last_trigger_at = 0.0
        held: set[int] = set()

        def bring_forward():
            try:
                webbrowser.open(self.url, new=0, autoraise=True)
            except Exception as exc:
                with self._lock:
                    self.error = f'Could not open Waypoint: {exc}'

        def callback(code, message, data):
            nonlocal last_digit_at, count, last_trigger_at
            if code == HC_ACTION:
                key = ctypes.cast(data, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents.vkCode
                if message in (WM_KEYUP, WM_SYSKEYUP):
                    held.discard(key)
                elif message in (WM_KEYDOWN, WM_SYSKEYDOWN) and key not in held:
                    held.add(key)
                    if key not in VK_NINE or any(user32.GetAsyncKeyState(mod) & 0x8000 for mod in MODIFIERS):
                        count = 0
                    else:
                        now = time.monotonic()
                        if self.on_nine:
                            threading.Thread(target=self.on_nine, name='Waypoint-hide-listening-banner', daemon=True).start()
                        if now - last_digit_at > 1.5:
                            count = 0
                        count += 1
                        last_digit_at = now
                        if count >= 3:
                            count = 0
                            if now - last_trigger_at > 2.0 and self.enabled:
                                last_trigger_at = now
                                threading.Thread(target=bring_forward, name='Waypoint-999-open', daemon=True).start()
            return user32.CallNextHookEx(None, code, message, data)

        proc = HOOKPROC(callback)
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # create this thread's message queue before publishing its ID
        thread_id = kernel32.GetCurrentThreadId()
        with self._lock:
            self._thread_id = thread_id
            if not self.enabled:
                self._thread_id = 0
                return
        hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, proc, kernel32.GetModuleHandleW(None), 0)
        if not hook:
            with self._lock:
                self.error = f'Windows keyboard hook failed ({ctypes.get_last_error()})'
                self.enabled = False
                self.active = False
                self._thread_id = 0
            return
        with self._lock:
            self.active = True
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            user32.UnhookWindowsHookEx(hook)
            with self._lock:
                self.active = False
                self._thread_id = 0
