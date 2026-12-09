<div align="center">
  <img src="MyMoon.png" alt="MyMoon Logo" width="110" />

  # 🌙 MyMoon — Smart Monitor Dimmer By RA
  **Sleek Multi-Monitor OLED & Eye-Strain Saver by [Ramzi Azar (RA)](https://github.com/RoryVII)**

  [![Download Latest .EXE](https://img.shields.io/badge/⬇_Download_Windows_App-MyMoon.exe-0078D7?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/RoryVII/MyMoon/releases/latest/download/MyMoon.exe)
  [![Buy Me A Coffee](https://img.shields.io/badge/☕_Buy_Me_A_Coffee%3F_:3-Support_My_Journey-F59E0B?style=for-the-badge)](https://www.paypal.com/ncp/payment/VT3V6ALUF2UQA)
</div>

---

## 🌌 Overview

**MyMoon** is a lightweight, zero-bloat Windows system-tray utility built in Python that automatically dims inactive monitors while you focus on your main screen. Whether you want to prevent OLED burn-in, cut down late-night glare, or stay immersed in a game or movie, MyMoon fades idle displays smoothly using click-through overlays—packed into **one portable `.exe`** with zero installation required.

<div align="center">
  <img src="screenshot.png" alt="MyMoon App Screenshot" width="420" />
</div>

---

## 🚀 Quick Download (No Python Required!)

Want to run the app right away without downloading source files or installing Python?

1. Click **[Download `MyMoon.exe` (Latest Release)](https://github.com/RoryVII/MyMoon/releases/latest/download/MyMoon.exe)**.
2. Drop **`MyMoon.exe`** into a permanent folder (e.g., `C:\Apps\MyMoon\`) and double-click to launch!
   > *Note: Because this is an independent open-source `.exe` without a paid Microsoft corporate certificate, Windows SmartScreen may show a blue "Windows protected your PC" prompt on first launch. Click **More info → Run anyway**.*
   >
   > *Tip: If you enable **Start with Windows** and move `MyMoon.exe` later, simply uncheck and recheck the box to update its startup path.*

---

## ✨ Features

- **Per-Monitor Control:** Automatically detects all connected displays (and smartly selects non-primary screens on first launch) so you choose exactly which monitors dim.
- **Smart Activity Detection:** Tracks both your **mouse cursor** and **active foreground window** in real time—waking a screen the instant you look or click back.
- **Butter-Smooth Custom Fading:** Dial in your exact inactivity timeout (`0.5s` – `300s`), darkness level (`0%` – `100%`), and fade speed (*Slow*, *Smooth*, *Fast*, or *Instant*).
- **100% Click-Through Overlays:** Uses native Windows layered transparency so dimmed screens never steal window focus or block your mouse clicks.
- **Quiet System Tray Living:** Closing the window tucks MyMoon neatly into your system tray with a quick **Pause / Resume Dimming** toggle and one-click **Start with Windows** (minimized to tray).

---

## 🛠️ Run From Source (For Developers)

If you want to tweak the code or build it yourself:

```bash
git clone https://github.com/RoryVII/MyMoon.git
cd MyMoon
pip install -r requirements.txt
python MyMoon.py
```

### Build the Standalone `.exe`

```bash
pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name "MyMoon" --icon="moon.ico" --add-data "moon.ico;." MyMoon.py
```

---

## 🙏 Acknowledgments

Built with assistance from Google Gemini (code, GUI polish, and app icon generation).

## 💛 Support

If you find **MyMoon** useful and would like to support my journey, you can **[Buy Me A Coffee? :3](https://www.paypal.com/ncp/payment/VT3V6ALUF2UQA)**!
