"""
自动打字试验脚本
用法：
  1. conda activate keyboard
  2. 先打开记事本，点进编辑区
  3. python auto_type.py -w 5
  4. 倒计时期间务必用鼠标点回记事本
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
from ctypes import wintypes

try:
    import pyperclip
except ImportError:
    pyperclip = None

try:
    from pynput.keyboard import Controller as PynputController
    from pynput.keyboard import Key
except ImportError:
    PynputController = None
    Key = None


# ---- Windows SendInput（修正 64 位结构体对齐）----

ULONG_PTR = ctypes.c_size_t

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004


class MOUSEINPUT(ctypes.Structure):
    _fields_ = (
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    )


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    )


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = (
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    )


class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = (
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        )

    _anonymous_ = ("_input",)
    _fields_ = (
        ("type", wintypes.DWORD),
        ("_input", _INPUT),
    )


if sys.platform == "win32":
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT
    user32.VkKeyScanW.argtypes = (wintypes.WCHAR,)
    user32.VkKeyScanW.restype = ctypes.c_short
    user32.GetKeyState.argtypes = (ctypes.c_int,)
    user32.GetKeyState.restype = wintypes.SHORT
    user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
    user32.GetAsyncKeyState.restype = wintypes.SHORT
else:
    user32 = None

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_CAPITAL = 0x14
VK_ESCAPE = 0x1B


def normalize_text(text: str) -> str:
    """将 Windows CRLF / CR 统一为 LF，避免逐字输入时打出双回车。"""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def reset_escape_state() -> None:
    """清空 GetAsyncKeyState(Esc) 的历史按下锁存位。"""
    if user32 is not None:
        user32.GetAsyncKeyState(VK_ESCAPE)


def is_escape_pressed() -> bool:
    """检测当前或自上次轮询以来是否按下了 Esc。"""
    if user32 is None:
        return False
    return bool(user32.GetAsyncKeyState(VK_ESCAPE) & 0x8001)


def _send(inputs: list[INPUT]) -> int:
    if user32 is None:
        raise OSError("当前脚本仅支持 Windows。")
    n = len(inputs)
    arr = (INPUT * n)(*inputs)
    sent = user32.SendInput(n, arr, ctypes.sizeof(INPUT))
    if sent != n:
        err = ctypes.get_last_error()
        if err in (0, 5):
            raise OSError(
                f"SendInput 被系统拦截（目标窗口可能是管理员权限，请以管理员身份运行 KeyType）：期望 {n}，实际 {sent}，错误码 {err}"
            )
        raise OSError(f"SendInput 失败：期望 {n}，实际 {sent}，错误码 {err}")
    return sent


def _unicode_event(code: int, key_up: bool = False) -> INPUT:
    flags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if key_up else 0)
    return INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(0, code, flags, 0, 0))


def _vk_event(vk: int, key_up: bool = False) -> INPUT:
    flags = KEYEVENTF_KEYUP if key_up else 0
    return INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(vk, 0, flags, 0, 0))


def _tap_vk(
    vk: int,
    *,
    shift: bool = False,
    ctrl: bool = False,
    alt: bool = False,
) -> None:
    events: list[INPUT] = []
    if shift:
        events.append(_vk_event(VK_SHIFT, False))
    if ctrl:
        events.append(_vk_event(VK_CONTROL, False))
    if alt:
        events.append(_vk_event(VK_MENU, False))
    events.append(_vk_event(vk, False))
    events.append(_vk_event(vk, True))
    if alt:
        events.append(_vk_event(VK_MENU, True))
    if ctrl:
        events.append(_vk_event(VK_CONTROL, True))
    if shift:
        events.append(_vk_event(VK_SHIFT, True))
    _send(events)


def release_modifiers() -> None:
    """松开 Shift/Ctrl/Alt，避免打字结束后目标窗口像“假死”一样收不到键盘。"""
    if user32 is None:
        return
    try:
        _send(
            [
                _vk_event(VK_SHIFT, True),
                _vk_event(VK_CONTROL, True),
                _vk_event(VK_MENU, True),
            ]
        )
    except OSError:
        pass

def type_char_sendinput(ch: str) -> None:
    """逐字输入。ASCII 走虚拟键（避免终端里 - 重复/吞字）；中文走 Unicode。"""
    if ch in ("\n", "\r"):
        _tap_vk(0x0D)
        return
    if ch == "\t":
        _tap_vk(0x09)
        return

    # 可打印 ASCII（含 - _ . / 等）：用 VkKeyScan，不要用 Unicode 注入
    # 否则在 SSH/终端里常出现：- 变成 ---，或吃掉后面第一个字母
    if len(ch) == 1 and 0x20 <= ord(ch) <= 0x7E:
        if user32 is None:
            raise OSError("当前脚本仅支持 Windows。")
        packed = user32.VkKeyScanW(ch)
        if packed != -1 and (packed & 0xFF) != 0xFF:
            vk = packed & 0xFF
            mods = (packed >> 8) & 0xFF
            shift = bool(mods & 0x1)
            if ch.isalpha() and bool(user32.GetKeyState(VK_CAPITAL) & 0x0001):
                shift = not shift
            _tap_vk(
                vk,
                shift=shift,
                ctrl=bool(mods & 0x2),
                alt=bool(mods & 0x4),
            )
            return

    # 非 ASCII（中文等）：Unicode；只发 KEYDOWN，避免部分环境 KEYUP 再入一次字
    raw = ch.encode("utf-16-le")
    codes = [int.from_bytes(raw[i : i + 2], "little") for i in range(0, len(raw), 2)]
    _send([_unicode_event(code, key_up=False) for code in codes])


def type_char_pynput(kb: "PynputController", ch: str) -> None:
    if ch in ("\n", "\r"):
        kb.press(Key.enter)
        kb.release(Key.enter)
        return
    if ch == "\t":
        kb.press(Key.tab)
        kb.release(Key.tab)
        return
    kb.type(ch)


def type_text(text: str, delay: float, method: str) -> None:
    text = normalize_text(text)
    kb = PynputController() if method == "pynput" else None
    reset_escape_state()
    ok = 0
    try:
        for i, ch in enumerate(text, 1):
            if is_escape_pressed():
                print("\n检测到 Esc，已停止。")
                break
            try:
                if method == "pynput":
                    type_char_pynput(kb, ch)
                else:
                    type_char_sendinput(ch)
                ok += 1
            except Exception as exc:  # noqa: BLE001
                print(f"\n第 {i} 个字符失败 [{ch!r}]: {exc}")
                break
            print(f"\r已发送 {i}/{len(text)}", end="", flush=True)
            if delay > 0 and i < len(text):
                time.sleep(delay)
    finally:
        release_modifiers()
    print()
    print(f"成功发送 {ok}/{len(text)} 个字符（若记事本仍为空，多半是焦点不在记事本）。")


def countdown(seconds: float) -> None:
    remaining = max(1, int(seconds))
    while remaining > 0:
        print(f"\r>>> 请在 {remaining} 秒内用鼠标点进记事本白色编辑区...", end="", flush=True)
        time.sleep(1)
        remaining -= 1
    print("\r开始打字！                                              ")


def self_check() -> None:
    size = ctypes.sizeof(INPUT)
    print(f"结构体检查：sizeof(INPUT) = {size}（64位系统通常为 40）")
    # 不真正打到前台：只验证 API 调用本身是否报错
    try:
        _send([_unicode_event(ord("A"), False), _unicode_event(ord("A"), True)])
        print("SendInput API 调用成功（会往【当前焦点窗口】打出一个 A，属正常）。")
    except OSError as exc:
        print(f"SendInput API 调用失败: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="自动打字试验脚本")
    parser.add_argument("-t", "--text", default="", help="要输入的文字")
    parser.add_argument(
        "-d",
        "--delay",
        type=float,
        default=0.08,
        help="每个字符间隔秒数，默认 0.08",
    )
    parser.add_argument(
        "-w",
        "--wait",
        type=float,
        default=5.0,
        help="开始前倒计时秒数，默认 5",
    )
    parser.add_argument("--clipboard", action="store_true", help="强制从剪贴板读取")
    parser.add_argument(
        "-m",
        "--method",
        choices=("sendinput", "pynput"),
        default="sendinput",
        help="输入方式：sendinput（默认）或 pynput",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="只做 API 自检（会向当前焦点打一个 A）",
    )
    args = parser.parse_args()

    if args.check:
        self_check()
        return 0

    if args.method == "pynput" and PynputController is None:
        print("未安装 pynput，请先: pip install pynput")
        return 1

    text = args.text
    if args.clipboard or not text.strip():
        if pyperclip is not None:
            clip = pyperclip.paste() or ""
            if clip.strip():
                text = clip
                print("已从剪贴板读取内容。")
        if not text.strip():
            text = "Hello 你好"
            print("使用默认短测试句：Hello 你好")

    print(f"方式={args.method}，共 {len(text)} 字，延迟 {args.delay}s，倒计时 {args.wait}s")
    print(f"sizeof(INPUT)={ctypes.sizeof(INPUT)}")
    print("重要：倒计时结束前，必须用鼠标点进记事本，否则字会打到别处（甚至 Cursor 终端）。")
    print("-" * 50)

    countdown(args.wait)
    type_text(text, args.delay, args.method)
    print("完成。若没看到字：再跑一次，并确认倒计时结束时记事本标题栏是高亮的。")
    return 0


if __name__ == "__main__":
    if sys.platform != "win32":
        print("当前脚本仅支持 Windows。")
        sys.exit(1)
    raise SystemExit(main())
