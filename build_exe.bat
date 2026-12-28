@echo off
cd /d "%~dp0"
python -m pip install pyinstaller pypdf || goto fail
python -m PyInstaller --onefile --noconsole --clean --name LifeQuest life_quest.py || goto fail
echo.
echo Done. Your program is dist\LifeQuest.exe
pause
exit /b 0
:fail
echo.
echo Build failed. Please copy the messages above.
pause
