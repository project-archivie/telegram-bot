TELEGRAM BOT
Check on your own Windows PC, and control it, from Telegram.

REQUIREMENTS
- Windows 10 or 11
- Python 3.10 or newer: https://www.python.org/downloads/
- A Telegram account

START
1. Extract the whole zip into a folder you will keep (not inside the zip).
2. Open start.bat.
3. Follow the guided setup: it asks for the token from @BotFather, then
   gives you a code to send to your bot. Your chat ID is found for you.

COMMANDS
PHOTO     screenshot of all monitors
VIDEO     5-second screen recording
INFO      system, Wi-Fi, battery and connected devices
REBOOT    restarts the PC immediately (unsaved work is lost)
SHUTDOWN  shuts down the PC immediately (unsaved work is lost)

OTHER FILES
setup.bat      change the token or the linked chat, then restart the PC
uninstall.bat  delete the settings and turn off automatic startup

GOOD TO KNOW
- The bot starts when you sign in to Windows, not on the lock screen.
- Windows shows a notification each time the bot starts.
- Screenshots do not work while the PC is locked.
- On recent Windows 11 versions the Wi-Fi name needs location services on.
- The token is encrypted for your Windows user. Never share it. If it leaks,
  send /revoke to @BotFather and open setup.bat.
- Use it only on a PC you own. You are responsible for how you use it.
