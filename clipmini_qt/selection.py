"""Read one explicit foreground selection using Windows UI Automation."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import os


def foreground():
    user=ctypes.windll.user32
    user.GetForegroundWindow.restype=wintypes.HWND
    hwnd=user.GetForegroundWindow()
    pid=wintypes.DWORD()
    if hwnd:user.GetWindowThreadProcessId(wintypes.HWND(hwnd),ctypes.byref(pid))
    return hwnd,pid.value


def automation():
    import comtypes.client as client
    api=client.GetModule(str(Path(os.environ["SystemRoot"])/"System32"/"UIAutomationCore.dll"))
    return client.CreateObject(api.CUIAutomation,interface=api.IUIAutomation),api


def selected_text(element,api,pid):
    if not element or element.CurrentProcessId!=pid or element.CurrentIsPassword:return ""
    pattern=element.GetCurrentPattern(10014)
    if not pattern:return ""
    ranges=pattern.QueryInterface(api.IUIAutomationTextPattern).GetSelection()
    if not ranges or ranges.Length!=1:return ""
    text=ranges.GetElement(0).GetText(12001)
    return text.strip() if text and len(text)<=12000 else ""


def read_selection(target):
    import comtypes
    comtypes.CoInitialize()
    try:
        client,api=automation()
        if foreground()!=target:return ""
        value=selected_text(client.GetFocusedElement(),api,target[1])
        return value if foreground()==target else ""
    finally:
        comtypes.CoUninitialize()
