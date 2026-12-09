import ctypes
import ctypes.wintypes as wintypes
import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
import pystray
import winreg
import webbrowser
from PIL import Image, ImageDraw

# --- DEFAULT SETTINGS ---
DEFAULT_CONFIG = {
    "idle_seconds": 3.0,
    "dim_opacity": 0.75,   # 75% darkness
    "fade_step": 0.04,     # Default fade speed per 25ms tick
    "enabled_monitors": [] # Auto-selects non-primary monitors on first run
}
TICK_MS = 25
# ------------------------

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()

user32 = ctypes.windll.user32


def get_app_dir():
    """Returns the folder of the .exe (when frozen) or .py script."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def resource_path(filename):
    """Returns path to bundled resources inside the .exe or local folder."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, filename)


STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "MyMoon"


def get_startup_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    return f'"{sys.executable}" "{os.path.abspath(__file__)}" --minimized'


def is_in_startup():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except Exception:
        return False


def set_startup(enabled):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, get_startup_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


CONFIG_PATH = os.path.join(get_app_dir(), "dimmer_config.json")


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", ctypes.c_ulong),
    ]


def get_all_monitors():
    """Returns a list of dicts for all connected monitors."""
    monitors = []

    def callback(hMonitor, hdcMonitor, lprcMonitor, dwData):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hMonitor, ctypes.byref(info))
        r = info.rcMonitor
        monitors.append({
            "rect": (r.left, r.top, r.right, r.bottom),
            "width": r.right - r.left,
            "height": r.bottom - r.top,
            "is_primary": bool(info.dwFlags & 1),
        })
        return True

    MONITORENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.c_int,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(RECT),
        wintypes.LPARAM,
    )
    user32.EnumDisplayMonitors(0, 0, MONITORENUMPROC(callback), 0)

    # Sort so Primary is Monitor 1, followed by others left-to-right
    monitors.sort(key=lambda m: (not m["is_primary"], m["rect"][0], m["rect"][1]))
    for idx, m in enumerate(monitors, start=1):
        m["id"] = idx
    return monitors


def get_active_monitor_rects():
    """Returns the set of monitor rects currently holding the cursor or active window."""
    active = set()

    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    active.add(("cursor", pt.x, pt.y))

    hwnd = user32.GetForegroundWindow()
    fg_rect = None
    if hwnd:
        hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcMonitor
            fg_rect = (r.left, r.top, r.right, r.bottom)

    return (pt.x, pt.y), fg_rect


def create_tray_icon_image():
    return Image.open(resource_path("moon.ico"))


def load_config(monitors):
    cfg = DEFAULT_CONFIG.copy()
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
                cfg.update(saved)
        except Exception:
            pass
    else:
        # First run: enable all non-primary monitors by default
        cfg["enabled_monitors"] = [m["id"] for m in monitors if not m["is_primary"]]
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


class MonitorDimmerApp:
    def __init__(self):
        self.monitors = get_all_monitors()
        self.config = load_config(self.monitors)
        self.paused = False

        # Main Settings Window
        self.root = tk.Tk()
        self.root.title("Monitor Dimmer - by RA")
        try:
            self.root.iconbitmap(resource_path("moon.ico"))
        except Exception:
            pass
        self.root.configure(bg="#1e1e1e")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)

        # Create click-through overlays for each monitor
        self.overlays = {}
        now = time.time()
        for m in self.monitors:
            self.overlays[m["id"]] = self._create_overlay(m, now)

        self._build_gui()
        if "--minimized" in sys.argv:
            self.root.withdraw()
        self._setup_tray()
        self._tick()

    def _create_overlay(self, monitor, now):
        left, top, right, bottom = monitor["rect"]
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.configure(bg="black")
        win.geometry(f"{monitor['width']}x{monitor['height']}+{left}+{top}")
        win.attributes("-topmost", True)
        win.attributes("-alpha", 0.0)
        win.update_idletasks()

        hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
        GWL_EXSTYLE = -20
        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            ex_style | 0x00080000 | 0x00000020 | 0x00000080 | 0x08000000,
        )

        return {
            "window": win,
            "rect": monitor["rect"],
            "last_active": now,
            "current_alpha": 0.0,
        }

    def _on_startup_toggle(self):
        if not set_startup(self.startup_var.get()):
            self.startup_var.set(is_in_startup())

    def _build_gui(self):
        bg = "#1e1e1e"
        fg = "#ffffff"
        sub_fg = "#aaaaaa"
        accent = "#0078d7"

        container = tk.Frame(self.root, bg=bg, padx=20, pady=16)
        container.pack(fill="both", expand=True)

        # --- Header Row (Title + Support Button) ---
        header_row = tk.Frame(container, bg=bg)
        header_row.pack(fill="x")

        tk.Label(
            header_row, text="MyMoon 🌙", fg=fg, bg=bg,
            font=("Segoe UI", 14, "bold")
        ).pack(side="left")

        tk.Button(
            header_row,
            text="Buy Me A Coffee? :3",
            command=lambda: webbrowser.open("https://www.paypal.com/ncp/payment/VT3V6ALUF2UQA"),
            bg="#3a3222",
            fg="#f5c869",
            activebackground="#4d412b",
            activeforeground="#ffe099",
            relief="flat",
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=3,
            cursor="hand2",
        ).pack(side="right", pady=2)

        tk.Label(
            container, text="Dims inactive monitors automatically. Closing hides to tray.",
            fg=sub_fg, bg=bg, font=("Segoe UI", 8)
        ).pack(anchor="w", pady=(2, 12))

        # --- Monitor Selection ---
        tk.Label(
            container, text="Screens to Dim", fg=fg, bg=bg,
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(4, 4))

        self.monitor_vars = {}
        mon_frame = tk.Frame(container, bg="#252526", padx=10, pady=8)
        mon_frame.pack(fill="x", pady=(0, 12))

        for m in self.monitors:
            var = tk.BooleanVar(value=(m["id"] in self.config["enabled_monitors"]))
            self.monitor_vars[m["id"]] = var
            tag = " (Primary)" if m["is_primary"] else ""
            label_text = f"Screen {m['id']}{tag}  —  {m['width']}x{m['height']}"
            cb = tk.Checkbutton(
                mon_frame,
                text=label_text,
                variable=var,
                command=self._on_settings_change,
                bg="#252526",
                fg=fg,
                selectcolor="#3a3a3a",
                activebackground="#252526",
                activeforeground=fg,
                font=("Segoe UI", 9),
                anchor="w",
            )
            cb.pack(fill="x", pady=2)

        # --- Timeout Setting ---
        timeout_row = tk.Frame(container, bg=bg)
        timeout_row.pack(fill="x", pady=(0, 10))
        tk.Label(
            timeout_row, text="Inactivity Timeout (seconds):", fg=fg, bg=bg,
            font=("Segoe UI", 9, "bold")
        ).pack(side="left")

        self.timeout_var = tk.StringVar(value=str(self.config["idle_seconds"]))
        timeout_spin = tk.Spinbox(
            timeout_row,
            from_=0.5,
            to=300.0,
            increment=0.5,
            textvariable=self.timeout_var,
            command=self._on_settings_change,
            width=7,
            bg="#2d2d30",
            fg=fg,
            buttonbackground="#3e3e42",
            insertbackground=fg,
            relief="flat",
            font=("Segoe UI", 9),
        )
        timeout_spin.bind("<KeyRelease>", lambda e: self._on_settings_change())
        timeout_spin.pack(side="right")

        # --- Dim Level Slider + Value Input ---
        self.dim_var = tk.IntVar(value=int(round(self.config["dim_opacity"] * 100)))
        self.dim_entry_var = tk.StringVar(value=str(self.dim_var.get()))

        dim_row = tk.Frame(container, bg=bg)
        dim_row.pack(fill="x")
        self.dim_label = tk.Label(
            dim_row, text="Dim Darkness Level (%):",
            fg=fg, bg=bg, font=("Segoe UI", 9, "bold")
        )
        self.dim_label.pack(side="left")

        dim_spin = tk.Spinbox(
            dim_row,
            from_=0,
            to=100,
            increment=1,
            textvariable=self.dim_entry_var,
            command=self._on_dim_entry,
            width=7,
            bg="#2d2d30",
            fg=fg,
            buttonbackground="#3e3e42",
            insertbackground=fg,
            relief="flat",
            font=("Segoe UI", 9),
        )
        dim_spin.bind("<KeyRelease>", lambda e: self._on_dim_entry())
        dim_spin.pack(side="right")

        tk.Scale(
            container,
            from_=0,
            to=100,
            orient="horizontal",
            variable=self.dim_var,
            command=self._on_dim_slide,
            showvalue=False,
            length=290,
            bg=bg,
            fg=fg,
            troughcolor="#3a3a3a",
            activebackground=accent,
            highlightthickness=0,
            bd=0,
        ).pack(fill="x", pady=(2, 10))

        # --- Fade Speed Slider + Value Input ---
        default_speed_ui = max(5, min(100, int(round(self.config["fade_step"] / 0.002))))
        self.speed_var = tk.IntVar(value=default_speed_ui)
        self.speed_entry_var = tk.StringVar(value=str(default_speed_ui))

        speed_row = tk.Frame(container, bg=bg)
        speed_row.pack(fill="x")
        self.speed_label = tk.Label(
            speed_row, text=f"Dim Speed ({self._speed_name(default_speed_ui)}):",
            fg=fg, bg=bg, font=("Segoe UI", 9, "bold")
        )
        self.speed_label.pack(side="left")

        speed_spin = tk.Spinbox(
            speed_row,
            from_=5,
            to=100,
            increment=1,
            textvariable=self.speed_entry_var,
            command=self._on_speed_entry,
            width=7,
            bg="#2d2d30",
            fg=fg,
            buttonbackground="#3e3e42",
            insertbackground=fg,
            relief="flat",
            font=("Segoe UI", 9),
        )
        speed_spin.bind("<KeyRelease>", lambda e: self._on_speed_entry())
        speed_spin.pack(side="right")

        tk.Scale(
            container,
            from_=5,
            to=100,
            orient="horizontal",
            variable=self.speed_var,
            command=self._on_speed_slide,
            showvalue=False,
            length=290,
            bg=bg,
            fg=fg,
            troughcolor="#3a3a3a",
            activebackground=accent,
            highlightthickness=0,
            bd=0,
        ).pack(fill="x", pady=(2, 14))

        # --- Start with Windows ---
        self.startup_var = tk.BooleanVar(value=is_in_startup())
        tk.Checkbutton(
            container,
            text="Start with Windows (minimized to tray)",
            variable=self.startup_var,
            command=self._on_startup_toggle,
            bg=bg,
            fg=fg,
            selectcolor="#3a3a3a",
            activebackground=bg,
            activeforeground=fg,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        # --- Pause / Resume Button ---
        self.pause_btn = tk.Button(
            container,
            text="Pause Dimming",
            command=self.toggle_pause,
            bg="#3a3222",
            fg="#f5c869",
            activebackground="#4d412b",
            activeforeground="#ffe099",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            pady=6,
            cursor="hand2",
        )
        self.pause_btn.pack(fill="x")

    def _speed_name(self, val):
        if val <= 10:
            return "Slow"
        if val <= 30:
            return "Smooth"
        if val <= 70:
            return "Fast"
        return "Instant"

    def _on_dim_slide(self, val):
        pct = int(float(val))
        self.dim_entry_var.set(str(pct))
        self.config["dim_opacity"] = pct / 100.0
        save_config(self.config)

    def _on_dim_entry(self):
        try:
            pct = int(float(self.dim_entry_var.get()))
            pct = max(0, min(100, pct))
            self.dim_var.set(pct)
            self.config["dim_opacity"] = pct / 100.0
            save_config(self.config)
        except ValueError:
            pass

    def _on_speed_slide(self, val):
        v = int(float(val))
        self.speed_entry_var.set(str(v))
        self.speed_label.config(text=f"Dim Speed ({self._speed_name(v)}):")
        self.config["fade_step"] = 1.0 if v >= 95 else round(v * 0.002, 4)
        save_config(self.config)

    def _on_speed_entry(self):
        try:
            v = int(float(self.speed_entry_var.get()))
            v = max(5, min(100, v))
            self.speed_var.set(v)
            self.speed_label.config(text=f"Dim Speed ({self._speed_name(v)}):")
            self.config["fade_step"] = 1.0 if v >= 95 else round(v * 0.002, 4)
            save_config(self.config)
        except ValueError:
            pass

    def _on_settings_change(self):
        self.config["enabled_monitors"] = [
            mid for mid, var in self.monitor_vars.items() if var.get()
        ]
        try:
            t = float(self.timeout_var.get())
            if t >= 0:
                self.config["idle_seconds"] = t
        except ValueError:
            pass
        save_config(self.config)

    def toggle_pause(self, icon=None, item=None):
        self.paused = not self.paused
        self.root.after(0, self._update_pause_ui)

    def _update_pause_ui(self):
        if self.paused:
            self.pause_btn.config(
                text="Resume Dimming",
                bg="#c42b1c",
                fg="#ffffff",
                activebackground="#a02014",
                activeforeground="#ffffff",
            )
        else:
            self.pause_btn.config(
                text="Pause Dimming",
                bg="#3a3222",
                fg="#f5c869",
                activebackground="#4d412b",
                activeforeground="#ffe099",
            )
        if hasattr(self, "tray_icon"):
            self.tray_icon.update_menu()

    def show_window(self, icon=None, item=None):
        self.root.after(0, self._deiconify)

    def _deiconify(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide_window(self):
        self.root.withdraw()

    def quit_app(self, icon=None, item=None):
        if hasattr(self, "tray_icon"):
            self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def _setup_tray(self):
        self.tray_icon = pystray.Icon(
            "MyMoon",
            create_tray_icon_image(),
            "MyMoon - By Ramzi Azar (RA)",
            menu=pystray.Menu(
                pystray.MenuItem("Open Settings", self.show_window, default=True),
                pystray.MenuItem(
                    "Pause Dimming",
                    self.toggle_pause,
                    checked=lambda item: self.paused,
                ),
                pystray.MenuItem("Exit", self.quit_app),
            ),
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _tick(self):
        (cx, cy), fg_rect = get_active_monitor_rects()
        now = time.time()
        idle_limit = self.config["idle_seconds"]
        dim_opacity = self.config["dim_opacity"]
        fade_step = self.config["fade_step"]
        enabled = set(self.config["enabled_monitors"])

        for mid, ov in self.overlays.items():
            left, top, right, bottom = ov["rect"]
            is_active = (left <= cx < right and top <= cy < bottom) or (fg_rect == ov["rect"])

            if self.paused or mid not in enabled:
                target = 0.0
            elif is_active:
                ov["last_active"] = now
                target = 0.0
            elif (now - ov["last_active"]) >= idle_limit:
                target = dim_opacity
            else:
                target = 0.0

            cur = ov["current_alpha"]
            if abs(cur - target) > 0.001:
                if cur < target:
                    cur = min(target, cur + fade_step)
                else:
                    cur = max(target, cur - fade_step)
                ov["current_alpha"] = cur
                ov["window"].attributes("-alpha", cur)

        self.root.after(TICK_MS, self._tick)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    MonitorDimmerApp().run()
