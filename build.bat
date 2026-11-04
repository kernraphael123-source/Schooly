@echo off
echo === Gemini Overlay: lokaler EXE-Build ===
python -m pip install -r requirements.txt pyinstaller || goto :err
python -m PyInstaller --noconfirm --onefile --windowed --name GeminiOverlay gemini_overlay.py || goto :err
echo.
echo Fertig: dist\GeminiOverlay.exe
pause
exit /b 0
:err
echo Build fehlgeschlagen.
pause
exit /b 1
