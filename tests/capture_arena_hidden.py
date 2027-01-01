import ctypes as c,ctypes.wintypes as w
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
import tkinter as tk
from financeiro.ledger import Ledger
from financeiro.ui import App,seed_demo
u=c.windll.user32;g=c.windll.gdi32
u.GetDC.restype=w.HDC;u.GetDC.argtypes=[w.HWND]
u.GetParent.restype=w.HWND;u.GetParent.argtypes=[w.HWND]
u.PrintWindow.argtypes=[w.HWND,w.HDC,w.UINT]
u.ReleaseDC.argtypes=[w.HWND,w.HDC]
g.CreateCompatibleDC.restype=w.HDC;g.CreateCompatibleDC.argtypes=[w.HDC]
g.CreateCompatibleBitmap.restype=w.HBITMAP;g.CreateCompatibleBitmap.argtypes=[w.HDC,c.c_int,c.c_int]
g.SelectObject.restype=w.HANDLE;g.SelectObject.argtypes=[w.HDC,w.HANDLE]
g.DeleteObject.argtypes=[w.HANDLE];g.DeleteDC.argtypes=[w.HDC]
class Info(c.Structure):
    _fields_=[('size',w.DWORD),('width',w.LONG),('height',w.LONG),('planes',w.WORD),('bitcount',w.WORD),('compression',w.DWORD),('size_image',w.DWORD),('xppm',w.LONG),('yppm',w.LONG),('clrused',w.DWORD),('clrimportant',w.DWORD)]
g.GetDIBits.argtypes=[w.HDC,w.HBITMAP,w.UINT,w.UINT,c.c_void_p,c.POINTER(Info),w.UINT]
def capture(hwnd,p):
    rect=w.RECT()
    if not u.GetWindowRect(hwnd,c.byref(rect)):return False
    width=rect.right-rect.left;height=rect.bottom-rect.top
    if width<600 or height<400 or width>2000 or height>1600:return False
    dc=u.GetDC(hwnd);bufdc=g.CreateCompatibleDC(dc);bitmap=g.CreateCompatibleBitmap(dc,width,height);old=g.SelectObject(bufdc,bitmap)
    try:
        ok=u.PrintWindow(hwnd,bufdc,2)
        g.SelectObject(bufdc,old)
        data=c.create_string_buffer(width*height*4);info=Info(c.sizeof(Info),width,-height,1,32,0,0,0,0,0,0)
        if not ok or not g.GetDIBits(dc,bitmap,0,height,data,c.byref(info),0):return False
        im=Image.frombytes('RGB',(width,height),data.raw,'raw','BGRX')
        colors=im.getcolors(1000000)
        if not colors or len(colors)<40:return False
        im.save(p);return True
    finally:
        g.DeleteObject(bitmap);g.DeleteDC(bufdc);u.ReleaseDC(hwnd,dc)
# Separate Windows desktop: never switched to input desktop, never reads shared desktop.
u.CreateDesktopW.restype=w.HANDLE
u.CreateDesktopW.argtypes=[w.LPCWSTR,w.LPCWSTR,c.c_void_p,w.DWORD,w.DWORD,c.c_void_p]
u.GetThreadDesktop.restype=w.HANDLE
u.GetThreadDesktop.argtypes=[w.DWORD]
u.SetThreadDesktop.argtypes=[w.HANDLE]
u.CloseDesktop.argtypes=[w.HANDLE]
import uuid
thread=c.windll.kernel32.GetCurrentThreadId()
previous=u.GetThreadDesktop(thread)
private=u.CreateDesktopW('FINANCEIRO-QA-'+uuid.uuid4().hex,None,None,0,0x01ff,None)
if not private or private==previous or not u.SetThreadDesktop(private):
    if private:u.CloseDesktop(private)
    raise SystemExit('Desktop privado indisponível; captura abortada sem abrir janela')
assert u.GetThreadDesktop(thread)==private
root=tk.Tk();root.withdraw()
with TemporaryDirectory() as d:
    db=Ledger(Path(d)/'demo.db');seed_demo(db);app=App(root,db,True)
    root.deiconify();root.update()
    hwnd=u.GetParent(root.winfo_id()) or root.winfo_id()
    print('window state',root.state())
    out=Path('provas');out.mkdir(exist_ok=True)
    good=[]
    for i in (3,):
        app.show(i);root.update()
        assert u.GetThreadDesktop(thread)==private
        p=out/'P37-ARENA-SMOKE.png'
        if capture(hwnd,p):good.append(p.name)
    root.destroy()
    u.SetThreadDesktop(previous);u.CloseDesktop(private)
    print('window-only captures:',good)
    if good!=['P37-ARENA-SMOKE.png']:raise SystemExit('CAPTURE_FAIL')
