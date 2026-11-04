@echo off
echo === Schooly: lokaler EXE-Build ===
python -m pip install -r requirements.txt pyinstaller || goto :err
python -m PyInstaller --noconfirm --onefile --windowed --name Schooly schooly.py || goto :err
echo.
echo Fertig: dist\Schooly.exe
pause
exit /b 0
:err
echo Build fehlgeschlagen.
pause
exit /b 1
