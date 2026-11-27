"""Windows 端的窗口操作：找 Patran 窗口、点击、粘贴、回车、截图（只用 ctypes + Pillow）。"""

import ctypes
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# ---- DPI：必须最先调用，否则高分屏上坐标和截图尺寸会错 ----

def set_dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


# ---- 找窗口 ----

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _class(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def window_rect(hwnd):
    """窗口可见边框（不含 Win10/11 的透明阴影）。"""
    r = wintypes.RECT()
    try:
        ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))
        if r.right > r.left:
            return r.left, r.top, r.right, r.bottom
    except Exception:
        pass
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def find_patran_window(keyword="Patran"):
    """返回标题含 'Patran' 的最大可见顶层窗口（排除命令行窗口和本脚本）。"""
    found = []

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        t = _title(hwnd)
        if keyword in t and _class(hwnd) not in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS") \
                and ".py" not in t and "python" not in t.lower() and "PowerShell" not in t:
            l, tp, r, b = window_rect(hwnd)
            found.append(((r - l) * (b - tp), hwnd, t))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    if not found:
        return None, None
    found.sort(reverse=True)
    return found[0][1], found[0][2]


def maximize(hwnd):
    user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
    time.sleep(0.3)


def is_foreground(hwnd):
    return user32.GetForegroundWindow() == hwnd


def bring_to_front(hwnd):
    """把 Patran 切到前台，返回是否成功。
    只按 Alt + SetForegroundWindow 有时会被 Windows 拦下（2026-11-27 实测：Claude 窗口在前时失败），
    所以依次再试 AttachThreadInput、最小化再最大化。"""
    # 1) 按一下 Alt 绕过 Windows 的“禁止抢焦点”限制
    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, 2, 0)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    if is_foreground(hwnd):
        return True
    # 2) 挂到当前前台窗口的输入线程上再切
    fg = user32.GetForegroundWindow()
    a = user32.GetWindowThreadProcessId(fg, None)
    b = kernel32.GetCurrentThreadId()
    if a and a != b:
        user32.AttachThreadInput(b, a, True)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(b, a, False)
        time.sleep(0.3)
    if is_foreground(hwnd):
        return True
    # 3) 最小化再最大化
    user32.ShowWindow(hwnd, 6)
    time.sleep(0.3)
    user32.ShowWindow(hwnd, 3)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.5)
    return is_foreground(hwnd)


def root_at(x, y):
    """屏幕坐标 (x, y) 处是哪个顶层窗口。"""
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetAncestor.restype = wintypes.HWND
    h = user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
    return user32.GetAncestor(h, 2) if h else None  # GA_ROOT


# ---- 鼠标键盘 ----

def cursor_pos():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def move(x, y):
    user32.SetCursorPos(int(x), int(y))


def click(x, y):
    move(x, y)
    time.sleep(0.05)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.05)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.15)


def _key(vk, up=False):
    user32.keybd_event(vk, 0, 2 if up else 0, 0)


def hotkey(*vks):
    for vk in vks:
        _key(vk)
        time.sleep(0.03)
    for vk in reversed(vks):
        _key(vk, up=True)
        time.sleep(0.03)


VK_CONTROL, VK_RETURN, VK_A, VK_V = 0x11, 0x0D, 0x41, 0x56


def set_clipboard(text):
    """写剪贴板（用粘贴而不是逐字敲键盘，避免中文输入法把字母吃掉）。"""
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    user32.SetClipboardData.restype = ctypes.c_void_p

    data = text.encode("utf-16-le") + b"\x00\x00"
    h = kernel32.GlobalAlloc(0x0002, len(data))
    p = kernel32.GlobalLock(h)
    ctypes.memmove(p, data, len(data))
    kernel32.GlobalUnlock(h)
    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        raise RuntimeError("打不开剪贴板")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(13, h):  # CF_UNICODETEXT
            raise RuntimeError("写剪贴板失败")
    finally:
        user32.CloseClipboard()


def type_command(entry_xy, text, hwnd=None):
    """点命令输入框 -> 全选 -> 粘贴 -> 回车。
    给了 hwnd 时，先确认 Patran 在前台、且输入框位置上确实是 Patran，否则不粘贴，直接报错，
    免得把命令粘进别的程序（实测出过：粘进了 Claude 的输入框并被发送）。"""
    if hwnd is not None:
        if not is_foreground(hwnd) and not bring_to_front(hwnd):
            raise RuntimeError("Patran 没能切到最前面，为安全起见没有粘贴命令。请手动点一下 Patran 窗口后重试。")
        if root_at(*entry_xy) != hwnd:
            raise RuntimeError("命令输入框的位置上不是 Patran（被别的窗口挡住了？），为安全起见没有粘贴命令。")
    click(*entry_xy)
    hotkey(VK_CONTROL, VK_A)
    set_clipboard(text)
    hotkey(VK_CONTROL, VK_V)
    time.sleep(0.1)
    hotkey(VK_RETURN)


# ---- 截图 ----

def minimize_topmost_over(hwnd):
    """把压在 Patran 上面的"总在最前"窗口（如 Claude 桌面端的悬浮窗）最小化。
    截图是按屏幕区域抓的，这类窗口会被一起截进去（2026-11-27 实测）。返回被最小化的窗口标题。"""
    l, t, r, b = window_rect(hwnd)
    hit = []

    def cb(h, _):
        if h == hwnd or not user32.IsWindowVisible(h) or user32.IsIconic(h):
            return True
        if not user32.GetWindowLongW(h, -20) & 0x8:  # WS_EX_TOPMOST
            return True
        if user32.GetWindowLongW(h, -20) & 0x80:  # WS_EX_TOOLWINDOW（任务栏缩略图之类）跳过
            return True
        if user32.GetWindowLongW(h, -16) & 0x40000000:  # WS_CHILD
            return True
        wl, wt, wr, wb = window_rect(h)
        ow, oh = min(r, wr) - max(l, wl), min(b, wb) - max(t, wt)
        # 只管有标题、实际挡住了一大块的窗口；全屏透明覆盖层（与屏幕同大）不动
        if ow > 200 and oh > 200 and _title(h) and (wr - wl) < (r - l) + 1 and (wb - wt) < (b - t):
            hit.append(h)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    for h in hit:
        user32.ShowWindow(h, 6)  # SW_MINIMIZE
    if hit:
        time.sleep(0.5)
    return [_title(h) for h in hit]


def capture(hwnd, path):
    from PIL import ImageGrab
    l, t, r, b = window_rect(hwnd)
    # 最大化时边框会略超出屏幕，裁到虚拟屏幕范围内
    vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    vw, vh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    l, t = max(l, vx), max(t, vy)
    r, b = min(r, vx + vw), min(b, vy + vh)
    img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
    img.save(path)
    return img.size
