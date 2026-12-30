@echo off
chcp 65001 >nul
echo Building KeyType.exe with custom icon...
call conda activate keyboard
where pyinstaller >nul 2>nul || pip install pyinstaller -q
pyinstaller --noconfirm --clean --windowed --onefile --name "KeyType" --icon "keytype.ico" --add-data "keytype.ico;." --exclude-module pynput --exclude-module pyperclip app_gui.py
echo.
echo Done. Output: dist\KeyType.exe
pause
