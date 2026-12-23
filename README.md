<div align="center">

# 🤖 Telegram Bot

**Check on your own Windows PC, and control it, from Telegram.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-FFD400?style=for-the-badge&logo=python&logoColor=black&labelColor=111111)](https://www.python.org/downloads/)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-FFD400?style=for-the-badge&logo=windows&logoColor=black&labelColor=111111)](#-requirements)
[![Telegram](https://img.shields.io/badge/Telegram-Bot%20API-FFD400?style=for-the-badge&logo=telegram&logoColor=black&labelColor=111111)](https://core.telegram.org/bots/api)
[![Project Archive](https://img.shields.io/badge/Project-Archive-FFD400?style=for-the-badge&labelColor=111111)](https://projectarchivie.netlify.app)
[![License: MIT](https://img.shields.io/badge/License-MIT-FFD400?style=for-the-badge&labelColor=111111)](LICENSE)

![Last commit](https://img.shields.io/github/last-commit/project-archivie/telegram-bot?style=flat-square&color=FFD400&labelColor=111111)
![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-FFD400?style=flat-square&logo=opencv&logoColor=white&labelColor=111111)
![Pillow](https://img.shields.io/badge/Pillow-10%2B-FFD400?style=flat-square&labelColor=111111)
![psutil](https://img.shields.io/badge/psutil-5.9%2B-FFD400?style=flat-square&labelColor=111111)

[**⬇️ Download**](https://github.com/project-archivie/telegram-bot/archive/refs/heads/main.zip) · [**🌐 Website**](https://projectarchivie.netlify.app) · [**🐞 Report a bug**](https://github.com/project-archivie/telegram-bot/issues)

</div>

---

## ✨ Features

- 🔔 **Instant alert**: a Telegram message as soon as the PC is turned on and you sign in
- 📸 **Remote control**: screenshots, short screen recordings, system info, reboot and shutdown from your phone
- 🔒 **Encrypted token**: the bot token is encrypted for your Windows user, never stored in plain text
- 🛡️ **Only your chat**: messages from any other chat are blocked and reported to you
- ⚙️ **Guided setup**: paste the token from @BotFather and your chat is linked for you. No code to edit.

## 🎮 Commands

| Command | What it does |
|---|---|
| 📸 `PHOTO` | Screenshot of all monitors |
| 🎥 `VIDEO` | 5-second screen recording |
| ℹ️ `INFO` | System, Wi-Fi, battery and connected devices |
| 🔄 `REBOOT` | Restarts the PC immediately (unsaved work is lost) |
| ⏻ `SHUTDOWN` | Shuts down the PC immediately (unsaved work is lost) |

## 📋 Requirements

| | |
|---|---|
| 💻 System | Windows 10 or 11 |
| 🐍 Python | 3.10 or newer ([download](https://www.python.org/downloads/)) |
| ✈️ Telegram | An account, and a bot created with [@BotFather](https://t.me/BotFather) |

The libraries in `requirements.txt` are installed for you on first start.

## 🚀 Quick start

1. **Download** the zip and extract it into a folder you will keep (not inside the zip).
2. Open **`start.bat`**.
3. Follow the **guided setup**: paste the token from @BotFather, then send the code it shows you to your bot. Your chat ID is found for you.

## 🧰 Files

| File | What it does |
|---|---|
| `start.bat` | Starts the bot (the setup on first start) |
| `setup.bat` | Change the token or the linked chat |
| `uninstall.bat` | Deletes the settings and turns off automatic startup |
| `telegram_bot.py` | The bot itself |

## 💡 Good to know

- The bot starts when you sign in to Windows, not on the lock screen.
- Windows shows a notification each time the bot starts.
- Screenshots do not work while the PC is locked.
- On recent Windows 11 versions the Wi-Fi name needs location services on.

> [!WARNING]
> Never share your bot token. If it leaks, send `/revoke` to @BotFather and open `setup.bat`.

> [!IMPORTANT]
> Use it only on a PC you own. You are responsible for how you use it.

---

<div align="center">

Made by **[Project Archive](https://projectarchivie.netlify.app)** · *my push, your run*

Released under the [MIT License](LICENSE). If you download and modify this project, giving credit to the original source is **required**.

</div>
