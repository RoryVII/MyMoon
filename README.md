# MyMoon — Monitor Dimmer

A lightweight Windows system-tray utility that automatically dims inactive monitors after a set period of inactivity.

![MyMoon Screenshot](screenshot.png)

## Download (No Python Required)
1. Go to the **[Latest Release](https://github.com/RoryVII/MyMoon/releases/latest)** page and download `MyMoon.exe`.
2. Place `MyMoon.exe` in a permanent folder (e.g., `C:\Apps\MyMoon\`).
3. Double-click to run. *(If you enable **Start with Windows** and move the `.exe` later, uncheck and recheck the box to update the path.)*

## Features
- **Per-Monitor Selection:** Choose which screens dim in a multi-monitor setup.
- **Customizable Dimming:** Adjust inactivity timeout, darkness level, and fade speed.
- **System Tray Integration:** Runs quietly in the background with a Pause/Resume toggle.
- **Start with Windows:** Optional one-click startup toggle (launches minimized to tray).

<details>
<summary>Run or Build from Source (For Developers)</summary>

### Run From Source
```bash
pip install -r requirements.txt
python MyMoon.py
```

### Build the `.exe` Yourself
```bash
pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name "MyMoon" --icon="moon.ico" --add-data "moon.ico;." MyMoon.py
```
</details>
## Acknowledgments
Built with assistance from Google Gemini (code, GUI polish, and app icon generation).

## Support
If you find MyMoon useful, you can [Buy Me A Coffee!](https://www.paypal.com/ncp/payment/VT3V6ALUF2UQA).