"""
KeyType
Run: python app_gui.py
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

from auto_type import (
    is_escape_pressed,
    normalize_text,
    release_modifiers,
    reset_escape_state,
    type_char_sendinput,
)

THEMES = {
    "light": {
        "bg": "#f8f9fa",
        "surface": "#ffffff",
        "border": "#dadce0",
        "text": "#202124",
        "muted": "#5f6368",
        "accent": "#1a73e8",
        "accent_hover": "#1765cc",
        "accent_soft": "#e8f0fe",
        "danger": "#d93025",
        "danger_soft": "#fce8e6",
        "track": "#e8eaed",
        "disabled_bg": "#f1f3f4",
        "disabled_fg": "#80868b",
        "on_accent": "#ffffff",
    },
    "dark": {
        "bg": "#1e1e1e",
        "surface": "#252526",
        "border": "#3c3c3c",
        "text": "#cccccc",
        "muted": "#9d9d9d",
        "accent": "#3794ff",
        "accent_hover": "#2b7fd9",
        "accent_soft": "#2a3340",
        "danger": "#f14c4c",
        "danger_soft": "#3a2222",
        "track": "#3c3c3c",
        "disabled_bg": "#2d2d2d",
        "disabled_fg": "#6e6e6e",
        "on_accent": "#ffffff",
    },
}


def _settings_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "KeyType")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "settings.json")


def _load_theme() -> str:
    try:
        with open(_settings_path(), encoding="utf-8") as f:
            theme = json.load(f).get("theme", "light")
            return theme if theme in THEMES else "light"
    except (OSError, json.JSONDecodeError, TypeError):
        return "light"


def _save_theme(theme: str) -> None:
    path = _settings_path()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, json.JSONDecodeError, TypeError):
        data = {}
    data["theme"] = theme
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


class AutoTypeApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("KeyType")
        self.geometry("640x560")
        self.minsize(560, 520)

        self.theme_name = _load_theme()
        self.C = THEMES[self.theme_name]
        self.configure(bg=self.C["bg"])

        self._stop_event = threading.Event()
        self._closed = False
        self._worker: threading.Thread | None = None
        self._btn_styles: dict[tk.Label, dict] = {}
        self._theme_widgets: list[tuple[tk.Misc, str]] = []

        self._build_ui()
        self._apply_icon()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.update_idletasks()
        self.after(50, self._sync_titlebar)

    def _apply_icon(self) -> None:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        ico = os.path.join(base, "keytype.ico")
        if os.path.exists(ico):
            try:
                self.iconbitmap(ico)
            except tk.TclError:
                pass

    def _track(self, widget: tk.Misc, role: str) -> tk.Misc:
        self._theme_widgets.append((widget, role))
        return widget

    def _button(self, parent, text, command, *, kind: str = "text") -> tk.Label:
        c = self.C
        if kind == "primary":
            bg, fg, hover = c["accent"], c["on_accent"], c["accent_hover"]
        elif kind == "danger":
            bg, fg, hover = c["bg"], c["danger"], c["danger_soft"]
        else:
            bg, fg, hover = c["bg"], c["accent"], c["accent_soft"]

        btn = tk.Label(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=("Segoe UI", 10),
            padx=14,
            pady=7,
            cursor="hand2",
        )
        self._btn_styles[btn] = {
            "kind": kind,
            "command": command,
            "enabled": True,
        }
        self._track(btn, f"btn:{kind}")

        def on_enter(_e, b=btn):
            style = self._btn_styles[b]
            if not style["enabled"]:
                return
            colors = self._btn_colors(style["kind"])
            b.configure(bg=colors["hover"])

        def on_leave(_e, b=btn):
            style = self._btn_styles[b]
            colors = self._btn_colors(style["kind"])
            if style["enabled"]:
                b.configure(bg=colors["bg"], fg=colors["fg"])
            else:
                b.configure(bg=self.C["disabled_bg"], fg=self.C["disabled_fg"])

        def on_click(_e, b=btn):
            style = self._btn_styles[b]
            if style["enabled"]:
                style["command"]()

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        btn.bind("<Button-1>", on_click)
        return btn

    def _btn_colors(self, kind: str) -> dict[str, str]:
        c = self.C
        if kind == "primary":
            return {"bg": c["accent"], "fg": c["on_accent"], "hover": c["accent_hover"]}
        if kind == "danger":
            return {"bg": c["bg"], "fg": c["danger"], "hover": c["danger_soft"]}
        return {"bg": c["bg"], "fg": c["accent"], "hover": c["accent_soft"]}

    def _set_btn_enabled(self, btn: tk.Label, enabled: bool) -> None:
        style = self._btn_styles[btn]
        style["enabled"] = enabled
        colors = self._btn_colors(style["kind"])
        if enabled:
            btn.configure(bg=colors["bg"], fg=colors["fg"], cursor="hand2")
        else:
            btn.configure(bg=self.C["disabled_bg"], fg=self.C["disabled_fg"], cursor="arrow")

    def _entry(self, parent, variable, width: int) -> tk.Entry:
        entry = tk.Entry(
            parent,
            textvariable=variable,
            width=width,
            bg=self.C["surface"],
            fg=self.C["text"],
            insertbackground=self.C["text"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=self.C["border"],
            highlightcolor=self.C["accent"],
            font=("Segoe UI", 10),
            justify=tk.CENTER,
        )
        self._track(entry, "entry")
        return entry

    def _build_ui(self) -> None:
        c = self.C
        root = tk.Frame(self, bg=c["bg"], padx=20, pady=16)
        root.pack(fill=tk.BOTH, expand=True)
        self._track(root, "bg")
        self.root = root

        header = tk.Frame(root, bg=c["bg"])
        header.pack(fill=tk.X, pady=(0, 8))
        self._track(header, "bg")
        title = tk.Label(
            header, text="KeyType", bg=c["bg"], fg=c["text"], font=("Segoe UI", 14), anchor=tk.W
        )
        title.pack(side=tk.LEFT)
        self._track(title, "text")

        self.theme_btn = self._button(header, self._theme_label(), self._toggle_theme)
        self.theme_btn.pack(side=tk.RIGHT)

        footer = tk.Frame(root, bg=c["bg"])
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        self._track(footer, "bg")

        self.progress = tk.Canvas(footer, height=3, bg=c["track"], highlightthickness=0)
        self.progress.pack(fill=tk.X, pady=(12, 0))
        self._track(self.progress, "track")
        self._progress_max = 1
        self._progress_val = 0
        self.progress.bind("<Configure>", lambda _e: self._draw_progress())

        self.status_var = tk.StringVar(value="Ready")
        status = tk.Label(
            footer,
            textvariable=self.status_var,
            bg=c["bg"],
            fg=c["muted"],
            font=("Segoe UI", 9),
            anchor=tk.W,
        )
        status.pack(fill=tk.X, pady=(8, 0))
        self._track(status, "muted_bg")

        actions = tk.Frame(footer, bg=c["bg"])
        actions.pack(fill=tk.X, pady=(10, 0))
        self._track(actions, "bg")
        self.start_btn = self._button(actions, "Start", self._start, kind="primary")
        self.start_btn.pack(side=tk.LEFT)
        self.stop_btn = self._button(actions, "Stop", self._stop, kind="danger")
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))
        self._set_btn_enabled(self.stop_btn, False)

        self.minimize_var = tk.BooleanVar(value=False)
        self.min_check = tk.Checkbutton(
            actions,
            text="Minimize on start",
            variable=self.minimize_var,
            bg=c["bg"],
            fg=c["muted"],
            activebackground=c["bg"],
            activeforeground=c["text"],
            selectcolor=c["surface"],
            font=("Segoe UI", 9),
            highlightthickness=0,
            bd=0,
        )
        self.min_check.pack(side=tk.LEFT, padx=(16, 0))
        self._track(self.min_check, "check")

        tip = tk.Label(
            footer,
            text="After Start, click target field during countdown (EN input). Press Esc anytime to stop.",
            bg=c["bg"],
            fg=c["muted"],
            font=("Segoe UI", 9),
            anchor=tk.W,
        )
        tip.pack(fill=tk.X, pady=(10, 0))
        self._track(tip, "muted_bg")

        timing = tk.Frame(
            footer, bg=c["surface"], highlightbackground=c["border"], highlightthickness=1
        )
        timing.pack(fill=tk.X, pady=(12, 0))
        self._track(timing, "card")
        inner = tk.Frame(timing, bg=c["surface"], padx=12, pady=10)
        inner.pack(fill=tk.X)
        self._track(inner, "surface")

        left = tk.Frame(inner, bg=c["surface"])
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._track(left, "surface")
        lbl1 = tk.Label(left, text="Countdown", bg=c["surface"], fg=c["text"], font=("Segoe UI", 10))
        lbl1.pack(side=tk.LEFT)
        self._track(lbl1, "surface_text")
        self.wait_var = tk.DoubleVar(value=3.0)
        self._entry(left, self.wait_var, 6).pack(side=tk.LEFT, padx=(8, 4))
        u1 = tk.Label(left, text="sec", bg=c["surface"], fg=c["muted"], font=("Segoe UI", 9))
        u1.pack(side=tk.LEFT)
        self._track(u1, "surface_muted")

        right = tk.Frame(inner, bg=c["surface"])
        right.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._track(right, "surface")
        lbl2 = tk.Label(right, text="Delay", bg=c["surface"], fg=c["text"], font=("Segoe UI", 10))
        lbl2.pack(side=tk.LEFT)
        self._track(lbl2, "surface_text")
        self.delay_ms_var = tk.IntVar(value=40)
        self._entry(right, self.delay_ms_var, 6).pack(side=tk.LEFT, padx=(8, 4))
        u2 = tk.Label(right, text="ms", bg=c["surface"], fg=c["muted"], font=("Segoe UI", 9))
        u2.pack(side=tk.LEFT)
        self._track(u2, "surface_muted")

        top = tk.Frame(root, bg=c["bg"])
        top.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self._track(top, "bg")

        tools = tk.Frame(top, bg=c["bg"])
        tools.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))
        self._track(tools, "bg")
        self._button(tools, "Paste", self._paste_clipboard).pack(side=tk.LEFT)
        self._button(tools, "Clear", lambda: self.text.delete("1.0", tk.END)).pack(
            side=tk.LEFT, padx=(4, 0)
        )

        text_lbl = tk.Label(
            top, text="Text", bg=c["bg"], fg=c["text"], font=("Segoe UI", 10), anchor=tk.W
        )
        text_lbl.pack(fill=tk.X)
        self._track(text_lbl, "text")

        box = tk.Frame(
            top, bg=c["surface"], highlightbackground=c["border"], highlightthickness=1
        )
        box.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self._track(box, "card")
        self.text = tk.Text(
            box,
            wrap=tk.WORD,
            font=("Segoe UI", 11),
            bg=c["surface"],
            fg=c["text"],
            insertbackground=c["text"],
            relief=tk.FLAT,
            padx=10,
            pady=8,
            highlightthickness=0,
            bd=0,
            selectbackground=c["accent_soft"],
            selectforeground=c["text"],
        )
        self.text.pack(fill=tk.BOTH, expand=True)
        self._track(self.text, "text_area")

    def _theme_label(self) -> str:
        return "Dark" if self.theme_name == "light" else "Light"

    def _toggle_theme(self) -> None:
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.C = THEMES[self.theme_name]
        _save_theme(self.theme_name)
        self._apply_theme()

    def _apply_theme(self) -> None:
        c = self.C
        self.configure(bg=c["bg"])
        for widget, role in self._theme_widgets:
            try:
                if role == "bg":
                    widget.configure(bg=c["bg"])
                elif role == "text":
                    widget.configure(bg=c["bg"], fg=c["text"])
                elif role == "muted_bg":
                    widget.configure(bg=c["bg"], fg=c["muted"])
                elif role == "surface":
                    widget.configure(bg=c["surface"])
                elif role == "surface_text":
                    widget.configure(bg=c["surface"], fg=c["text"])
                elif role == "surface_muted":
                    widget.configure(bg=c["surface"], fg=c["muted"])
                elif role == "card":
                    widget.configure(bg=c["surface"], highlightbackground=c["border"])
                elif role == "entry":
                    widget.configure(
                        bg=c["surface"],
                        fg=c["text"],
                        insertbackground=c["text"],
                        highlightbackground=c["border"],
                        highlightcolor=c["accent"],
                    )
                elif role == "text_area":
                    widget.configure(
                        bg=c["surface"],
                        fg=c["text"],
                        insertbackground=c["text"],
                        selectbackground=c["accent_soft"],
                        selectforeground=c["text"],
                    )
                elif role == "track":
                    widget.configure(bg=c["track"])
                elif role == "check":
                    widget.configure(
                        bg=c["bg"],
                        fg=c["muted"],
                        activebackground=c["bg"],
                        activeforeground=c["text"],
                        selectcolor=c["surface"],
                    )
                elif role.startswith("btn:"):
                    kind = role.split(":", 1)[1]
                    style = self._btn_styles.get(widget)
                    if not style:
                        continue
                    colors = self._btn_colors(kind)
                    if style["enabled"]:
                        widget.configure(bg=colors["bg"], fg=colors["fg"])
                    else:
                        widget.configure(bg=c["disabled_bg"], fg=c["disabled_fg"])
            except tk.TclError:
                continue

        if hasattr(self, "theme_btn"):
            self.theme_btn.configure(text=self._theme_label())
        self._draw_progress()
        self._sync_titlebar()

    def _sync_titlebar(self) -> None:
        """Match the Windows caption bar to the theme, the way Cursor does."""
        if sys.platform != "win32":
            return
        try:
            user32 = ctypes.windll.user32
            dwm = ctypes.windll.dwmapi
            child = self.winfo_id()
            hwnds = [user32.GetParent(child), child]
            dark = ctypes.c_int(1 if self.theme_name == "dark" else 0)

            def cref(hex_color: str) -> int:
                h = hex_color.lstrip("#")
                r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
                return r | (g << 8) | (b << 16)

            caption = ctypes.c_int(cref(self.C["bg"]))
            text = ctypes.c_int(cref(self.C["text"]))
            border = ctypes.c_int(cref(self.C["border"]))
            for hwnd in hwnds:
                if not hwnd:
                    continue
                for attr in (20, 19):  # immersive dark mode
                    dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark))
                dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
                dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text), ctypes.sizeof(text))
                dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))
                user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0020)
        except (OSError, tk.TclError, ValueError):
            return

    def _draw_progress(self) -> None:
        self.progress.delete("all")
        width = self.progress.winfo_width()
        height = self.progress.winfo_height()
        if width <= 1:
            return
        ratio = 0.0 if self._progress_max <= 0 else self._progress_val / self._progress_max
        fill = max(0, int(width * min(ratio, 1.0)))
        self.progress.create_rectangle(0, 0, width, height, fill=self.C["track"], outline="")
        if fill:
            self.progress.create_rectangle(0, 0, fill, height, fill=self.C["accent"], outline="")

    def _paste_clipboard(self) -> None:
        try:
            content = self.clipboard_get()
        except tk.TclError:
            messagebox.showinfo("KeyType", "Clipboard is empty or unreadable.")
            return
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", content)

    def _set_running(self, running: bool) -> None:
        self._set_btn_enabled(self.start_btn, not running)
        self._set_btn_enabled(self.stop_btn, running)

    def _start(self) -> None:
        content = self.text.get("1.0", tk.END)
        if content.endswith("\n"):
            content = content[:-1]
        content = normalize_text(content)
        if not content.strip():
            messagebox.showwarning("KeyType", "Please enter or paste some text first.")
            return

        try:
            wait_s = float(self.wait_var.get())
            delay_ms = int(self.delay_ms_var.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("KeyType", "Invalid delay values.")
            return

        if wait_s < 0 or delay_ms < 0:
            messagebox.showerror("KeyType", "Delays cannot be negative.")
            return

        if self._worker and self._worker.is_alive():
            messagebox.showinfo("KeyType", "Already typing. Stop first.")
            return

        self._stop_event.clear()
        self._set_running(True)
        self._progress_max = max(len(content), 1)
        self._progress_val = 0
        self._draw_progress()

        if self.minimize_var.get():
            self.iconify()

        self._worker = threading.Thread(
            target=self._run_typing,
            args=(content, wait_s, delay_ms / 1000.0),
            daemon=True,
        )
        self._worker.start()

    def _stop(self) -> None:
        self._stop_event.set()
        self.status_var.set("Stopping…")

    def _safe_after(self, func, *args) -> None:
        if self._closed:
            return
        try:
            self.after(0, func, *args)
        except (tk.TclError, RuntimeError):
            pass

    def _wait_interruptible(self, seconds: float) -> str | None:
        remaining = seconds
        while remaining > 0:
            step = min(remaining, 0.05)
            if self._stop_event.wait(step):
                return "stop"
            if is_escape_pressed():
                return "esc"
            remaining -= step
        return None

    def _run_typing(self, text: str, wait_s: float, delay_s: float) -> None:
        total = len(text)
        reset_escape_state()
        whole = max(int(wait_s), 0)
        frac = max(0.0, wait_s - whole)
        for sec in range(whole, 0, -1):
            if self._stop_event.is_set():
                self._safe_after(self._finish, "Cancelled")
                return
            if is_escape_pressed():
                self._safe_after(self._finish, "Cancelled (Esc)")
                return
            self._safe_after(self.status_var.set, f"Countdown {sec}s — click target field (Esc to stop)")
            reason = self._wait_interruptible(1.0)
            if reason:
                self._safe_after(self._finish, "Cancelled (Esc)" if reason == "esc" else "Cancelled")
                return
        if frac > 0:
            reason = self._wait_interruptible(frac)
            if reason:
                self._safe_after(self._finish, "Cancelled (Esc)" if reason == "esc" else "Cancelled")
                return

        if self._stop_event.is_set():
            self._safe_after(self._finish, "Cancelled")
            return
        if is_escape_pressed():
            self._safe_after(self._finish, "Cancelled (Esc)")
            return

        self._safe_after(self.status_var.set, "Typing…")
        typed = 0
        try:
            for i, ch in enumerate(text, 1):
                if self._stop_event.is_set():
                    self._safe_after(self._finish, f"Stopped ({typed}/{total})")
                    return
                if is_escape_pressed():
                    self._safe_after(self._finish, f"Stopped by Esc ({typed}/{total})")
                    return
                type_char_sendinput(ch)
                typed = i
                if i == total or i % 8 == 0:
                    self._safe_after(self._update_progress, i, total)
                if delay_s > 0 and i < total:
                    reason = self._wait_interruptible(delay_s)
                    if reason:
                        label = "Stopped by Esc" if reason == "esc" else "Stopped"
                        self._safe_after(self._finish, f"{label} ({typed}/{total})")
                        return
        except Exception as exc:  # noqa: BLE001
            self._safe_after(self._finish, f"Error: {exc}")
            return
        finally:
            release_modifiers()

        self._safe_after(self._finish, f"Done ({typed}/{total})")

    def _update_progress(self, current: int, total: int) -> None:
        self._progress_val = current
        self._progress_max = max(total, 1)
        self._draw_progress()
        self.status_var.set(f"Typing… {current}/{total}")

    def _finish(self, message: str) -> None:
        self.status_var.set(message)
        self._set_running(False)
        if message.startswith("Done"):
            self._progress_val = self._progress_max
            self._draw_progress()

    def _on_close(self) -> None:
        self._closed = True
        self._stop_event.set()
        self.destroy()


def main() -> None:
    _enable_dpi_awareness()
    app = AutoTypeApp()
    app.mainloop()


if __name__ == "__main__":
    main()
