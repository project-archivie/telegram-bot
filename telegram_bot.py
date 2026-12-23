"""Telegram Bot - control and check on your own Windows PC from Telegram.

First run:  a guided setup asks for the bot token and links your chat.
Next runs:  the bot starts straight away. Nothing in this file needs editing.

Options:
  --setup      run the guided setup again
  --reset      delete the saved settings and disable automatic startup
"""
import argparse
import base64
import ctypes
import io
import json
import os
import platform
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import winreg
from ctypes import wintypes
from pathlib import Path

import requests

APP_NAME = "Telegram Bot"
APP_ID = "ProjectArchiveTelegramBot"
CONFIG_FILE = Path(os.environ["APPDATA"]) / APP_ID / "config.json"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
TOKEN_PATTERN = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")

VIDEO_SECONDS = 5
VIDEO_FPS = 10
VIDEO_MAX_SIDE = 1280

KEYBOARD = {
    "keyboard": [
        [{"text": "/start"}, {"text": "PHOTO"}, {"text": "VIDEO"}],
        [{"text": "INFO"}, {"text": "REBOOT"}, {"text": "SHUTDOWN"}],
    ],
    "resize_keyboard": True,
}
HELP_TEXT = "Commands: /start, PHOTO, VIDEO, INFO, REBOOT, SHUTDOWN"


# --------------------------------------------------------------------------
# Settings (the token is encrypted by Windows for the current user)
# --------------------------------------------------------------------------

class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _dpapi(function_name, data):
    """Encrypt or decrypt bytes with the Windows Data Protection API."""
    buffer = ctypes.create_string_buffer(data, len(data))
    source = _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    result = _Blob()
    function = getattr(ctypes.windll.crypt32, function_name)
    if not function(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(result)):
        raise OSError("Windows could not protect or read the saved token.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(result.data, ctypes.c_void_p))


def save_config(token, chat_id):
    encrypted = _dpapi("CryptProtectData", token.encode("utf-8"))
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    content = {"token": base64.b64encode(encrypted).decode("ascii"), "chat_id": chat_id}
    CONFIG_FILE.write_text(json.dumps(content, indent=2), encoding="utf-8")


def load_config():
    """Return (token, chat_id), or None when the setup still has to be done."""
    try:
        content = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        token = _dpapi("CryptUnprotectData", base64.b64decode(content["token"])).decode("utf-8")
        return token, int(content["chat_id"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


# --------------------------------------------------------------------------
# Windows integration
# --------------------------------------------------------------------------

def startup_command():
    # pythonw.exe runs without leaving a console window open
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    interpreter = pythonw if pythonw.exists() else Path(sys.executable)
    return f'"{interpreter}" "{Path(__file__).resolve()}"'


def set_autostart(enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, APP_ID, 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(key, APP_ID)
            except FileNotFoundError:
                pass


def show_notification(title, message):
    try:
        from winotify import Notification
        Notification(app_id=APP_NAME, title=title, msg=message).show()
    except Exception:
        pass  # a missing notification must never stop the bot


def show_problem(message):
    """Show a problem in the console, or in a window when there is no console."""
    if sys.stdout is not None:
        print(f"\n{message}")
    else:
        ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x30)


def already_running():
    """Two copies would steal each other's messages, so only one may run."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    already_running.handle = kernel32.CreateMutexW(None, False, f"Local\\{APP_ID}")
    return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS


def run_hidden(command, timeout=15):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="oem",
        errors="replace",
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return result.stdout


# --------------------------------------------------------------------------
# Telegram
# --------------------------------------------------------------------------

class TelegramError(Exception):
    """A Telegram problem, described without ever including the token."""

    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code  # None means the network was not reachable


class Telegram:
    def __init__(self, token):
        self._url = f"https://api.telegram.org/bot{token}/"

    def call(self, method, data=None, files=None, timeout=15):
        try:
            if files:
                response = requests.post(self._url + method, data=data, files=files, timeout=timeout)
            else:
                response = requests.post(self._url + method, json=data or {}, timeout=timeout)
        except requests.RequestException:
            # "from None": the original error contains the address, and so the token
            raise TelegramError("Telegram cannot be reached. Check the internet connection.") from None
        try:
            body = response.json()
        except ValueError:
            raise TelegramError("Telegram sent an unreadable reply.", response.status_code) from None
        if not body.get("ok"):
            raise TelegramError(body.get("description", "Request refused."),
                                body.get("error_code", response.status_code))
        return body["result"]

    def send(self, chat_id, text, keyboard=False):
        data = {"chat_id": chat_id, "text": text[:4096]}
        if keyboard:
            data["reply_markup"] = KEYBOARD
        return self.call("sendMessage", data)

    def updates(self, offset=None, wait=30):
        data = {"timeout": wait, "allowed_updates": ["message"]}
        if offset is not None:
            data["offset"] = offset
        return self.call("getUpdates", data, timeout=wait + 10)

    def skip_old_updates(self):
        """Forget messages sent while the PC was off; return the next offset."""
        latest = self.updates(offset=-1, wait=0)
        return latest[-1]["update_id"] + 1 if latest else None


# --------------------------------------------------------------------------
# Guided setup
# --------------------------------------------------------------------------

def ask_yes_no(question):
    while True:
        answer = input(f"{question} [y/n]: ").strip().lower()
        if answer in ("y", "yes", "s", "si", "sì"):
            return True
        if answer in ("n", "no"):
            return False


def ask_token():
    while True:
        token = input("\nPaste the bot token here and press Enter: ").strip()
        if not TOKEN_PATTERN.fullmatch(token):
            print("That does not look like a token. Example: 123456789:AAE...")
            continue
        telegram = Telegram(token)
        try:
            bot = telegram.call("getMe")
            # A webhook would prevent this program from receiving messages
            telegram.call("deleteWebhook")
        except TelegramError as error:
            if error.code in (401, 404):
                print("Telegram does not recognise this token. Copy it again from @BotFather.")
            else:
                print(error)
            continue
        print(f"Token accepted: @{bot['username']}")
        return token, telegram, bot["username"]


def link_chat(telegram, username):
    """Wait for a one-time code, so that only the owner's chat gets linked."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    print("\nSTEP 2 - Link your Telegram account")
    print(f"  1. Open https://t.me/{username} and press START")
    print(f"  2. Send this code to the bot:  {code}")
    print("\nWaiting for the code... (Ctrl+C to cancel)")

    offset = None
    while True:
        try:
            updates = telegram.updates(offset, wait=20)
        except TelegramError as error:
            print(error)
            time.sleep(5)
            continue
        for update in updates:
            offset = update["update_id"] + 1
            message = update.get("message", {})
            chat = message.get("chat", {})
            if chat.get("type") == "private" and message.get("text", "").strip() == code:
                telegram.updates(offset, wait=0)  # mark the code as read
                return chat["id"]


def run_setup():
    print("=" * 62)
    print(" TELEGRAM BOT - FIRST SETUP")
    print("=" * 62)
    print("From Telegram this program can take screenshots, record the")
    print("screen for 5 seconds, show system info, restart and shut down")
    print("this PC. A Windows notification appears whenever it starts.")
    print("Install it only on a PC that you own.\n")
    if not ask_yes_no("Is this your PC, and do you want to continue?"):
        print("Setup cancelled. Nothing was saved.")
        return False

    print("\nSTEP 1 - Create your bot")
    print("  1. In Telegram, open the official @BotFather chat")
    print("  2. Send /newbot and follow the instructions")
    print("  3. Copy the token it gives you, and never share it")
    token, telegram, username = ask_token()
    chat_id = link_chat(telegram, username)
    save_config(token, chat_id)
    print("Account linked. Only this chat can control the PC.")

    print("\nSTEP 3 - Automatic startup")
    autostart = ask_yes_no("Start the bot every time you sign in to Windows?")
    set_autostart(autostart)

    print("\nSetup complete.")
    if autostart:
        print("Keep this folder where it is, or automatic startup will stop working.")
    return True


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

def grab_screen():
    from PIL import ImageGrab
    try:
        return ImageGrab.grab(all_screens=True).convert("RGB")
    except OSError:
        raise RuntimeError("The screen cannot be captured now. The PC may be locked.") from None


def take_photo():
    buffer = io.BytesIO()
    image = grab_screen()
    image.thumbnail((4096, 4096))  # stay within Telegram's photo limits
    image.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


def record_video(path, seconds=VIDEO_SECONDS):
    import cv2
    import numpy as np

    frames = []
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        frame_start = time.monotonic()
        image = grab_screen()
        image.thumbnail((VIDEO_MAX_SIDE, VIDEO_MAX_SIDE))
        # MP4 needs even dimensions
        image = image.crop((0, 0, image.width // 2 * 2, image.height // 2 * 2))
        frames.append(cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR))
        time.sleep(max(0, 1 / VIDEO_FPS - (time.monotonic() - frame_start)))

    # Slow PCs capture fewer frames: use the real speed so the clip lasts 5 seconds
    real_fps = len(frames) / (time.monotonic() - start)
    height, width = frames[0].shape[:2]
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), real_fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError("The video file could not be created.")
    try:
        for frame in frames:
            if frame.shape[:2] == (height, width):  # a monitor may be unplugged meanwhile
                writer.write(frame)
    finally:
        writer.release()


def wifi_name():
    for line in run_hidden(["netsh", "wlan", "show", "interfaces"]).splitlines():
        name, separator, value = line.partition(":")
        if separator and name.strip() == "SSID" and value.strip():
            return value.strip()
    return "Not available / Ethernet"


def battery_status():
    import psutil
    battery = psutil.sensors_battery()
    if battery is None:
        return "No battery"
    return f"{round(battery.percent)}% ({'plugged in' if battery.power_plugged else 'on battery'})"


def connected_devices():
    script = (
        "Get-PnpDevice -PresentOnly -Status OK | Where-Object { $_.FriendlyName -and $_.Class -in "
        "@('USB','Keyboard','Mouse','Bluetooth','Camera','Image','AudioEndpoint') } | "
        "Select-Object -ExpandProperty FriendlyName -Unique"
    )
    output = run_hidden(["powershell", "-NoProfile", "-Command", script], timeout=30)
    devices = [line.strip() for line in output.splitlines() if line.strip()]
    return "".join(f"\n- {device}" for device in devices[:20]) or " none found"


def system_info():
    lines = [f"System: {platform.system()} {platform.release()} ({platform.node()})"]
    sections = (("Wi-Fi: ", wifi_name), ("Battery: ", battery_status), ("Devices:", connected_devices))
    for label, read in sections:
        try:
            lines.append(label + read())
        except Exception:
            lines.append(f"{label} not available")
    return "\n".join(lines)


class Bot:
    def __init__(self, telegram, chat_id):
        self.telegram = telegram
        self.chat_id = chat_id
        self.offset = None
        self.video_lock = threading.Lock()
        self.reported_strangers = set()

    def reply(self, text, keyboard=False):
        self.telegram.send(self.chat_id, text, keyboard)

    def send_photo(self):
        self.telegram.call("sendPhoto", {"chat_id": self.chat_id},
                           {"photo": ("screenshot.jpg", take_photo(), "image/jpeg")}, timeout=60)

    def send_video(self):
        if not self.video_lock.acquire(blocking=False):
            self.reply("A video is already being recorded.")
            return
        path = None
        try:
            self.reply(f"Recording {VIDEO_SECONDS} seconds of the screen...")
            handle, path = tempfile.mkstemp(suffix=".mp4")
            os.close(handle)
            record_video(path)
            with open(path, "rb") as video:
                self.telegram.call("sendVideo", {"chat_id": self.chat_id},
                                   {"video": ("screen.mp4", video, "video/mp4")}, timeout=120)
        finally:
            self.video_lock.release()
            if path and os.path.exists(path):
                os.remove(path)

    def power(self, option, text):
        self.reply(text)
        # Mark the command as read first, or it would run again at every startup
        self.telegram.updates(self.offset, wait=0)
        subprocess.run(["shutdown", option, "/t", "0"], check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)

    def guarded(self, action, *args):
        """Run a command and explain any failure in the chat."""
        try:
            action(*args)
        except Exception as error:
            if isinstance(error, (TelegramError, RuntimeError)):
                text = str(error)
            else:
                text = f"The command failed ({type(error).__name__})."
            try:
                self.reply(f"⚠️ {text}", keyboard=True)
            except TelegramError:
                pass

    def handle(self, message):
        chat_id = message.get("chat", {}).get("id")
        if chat_id != self.chat_id:
            if chat_id is not None and chat_id not in self.reported_strangers:
                self.reported_strangers.add(chat_id)
                self.guarded(self.reply, f"Blocked an access attempt from chat ID {chat_id}")
            return

        command = message.get("text", "").strip().upper()
        if command == "/START":
            self.guarded(self.reply, f"Bot active. {HELP_TEXT}", True)
        elif command in ("PHOTO", "FOTO"):
            self.guarded(self.send_photo)
        elif command == "VIDEO":
            threading.Thread(target=self.guarded, args=(self.send_video,), daemon=True).start()
        elif command == "INFO":
            self.guarded(lambda: self.reply(system_info(), True))
        elif command == "REBOOT":
            self.guarded(self.power, "/r", "Restarting the PC...")
        elif command == "SHUTDOWN":
            self.guarded(self.power, "/s", "Shutting down the PC...")
        elif command:
            self.guarded(self.reply, f"Unknown command. {HELP_TEXT}", True)

    def announce_startup(self):
        """Wait for the network, drop old messages and tell the owner the PC is on."""
        while True:
            try:
                self.offset = self.telegram.skip_old_updates()
                self.reply("The PC has just started.", True)
                return
            except TelegramError as error:
                if error.code in (401, 403, 404):
                    raise
                time.sleep(5)

    def run(self):
        self.announce_startup()
        offline_since = None
        while True:
            try:
                updates = self.telegram.updates(self.offset)
                if offline_since is not None:
                    seconds = int(time.time() - offline_since)
                    offline_since = None
                    self.guarded(self.reply, f"Connection restored after about {seconds} seconds.")
            except TelegramError as error:
                if error.code in (401, 404):
                    raise
                if error.code is None and offline_since is None:
                    offline_since = time.time()
                time.sleep(5)
                continue
            for update in updates:
                self.offset = update["update_id"] + 1
                self.handle(update.get("message", {}))


# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Control your own Windows PC from Telegram.")
    parser.add_argument("--setup", action="store_true", help="run the guided setup again")
    parser.add_argument("--setup-if-needed", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--reset", action="store_true", help="delete settings and automatic startup")
    options = parser.parse_args()

    if options.reset:
        set_autostart(False)
        CONFIG_FILE.unlink(missing_ok=True)
        print("Settings deleted and automatic startup disabled.")
        print("If the bot is still running, it stops when you sign out or restart.")
        return 0

    config = load_config()
    if options.setup_if_needed and config:
        return 0
    if options.setup or options.setup_if_needed or config is None:
        if sys.stdin is None:
            show_problem("The bot is not set up yet. Open start.bat to begin.")
            return 1
        if not run_setup():
            return 1
        if options.setup or options.setup_if_needed:
            return 0
        config = load_config()

    if already_running():
        show_problem("The bot is already running.")
        return 0

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # full-size captures on scaled screens
    except (AttributeError, OSError):
        pass

    show_notification("Telegram Bot is active",
                      "This PC can be viewed and controlled from the linked Telegram chat.")
    token, chat_id = config
    try:
        Bot(Telegram(token), chat_id).run()
    except TelegramError as error:
        show_problem(f"Telegram refused the connection: {error}\n"
                     "The token may have been revoked, or the bot blocked. Run setup.bat.")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        sys.exit(1)
