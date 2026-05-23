@echo off
chcp 65001 >nul
echo === GitHub Star 工具箱 - 打包 ===
echo.

cd /d "%~dp0"

echo [1/3] 安装依赖...
pip install -r requirements.txt
pip install pyinstaller beautifulsoup4

echo.
echo [2/3] 开始打包...
pyinstaller --onefile --windowed --name "GitHubStarToolbox" --icon icon.ico --add-data "icon.ico;." --hidden-import PySide6.QtWidgets --hidden-import PySide6.QtCore --hidden-import PySide6.QtGui --hidden-import sqlite3 --hidden-import json --hidden-import googletrans --hidden-import httpx app.py

echo.
echo [3/3] 移动到 release 目录...
if not exist "..\release" mkdir "..\release"
move /y dist\GitHubStarToolbox.exe ..\release\ >nul
rd /s /q dist build __pycache__ 2>nul
del *.spec 2>nul

echo.
echo 完成！输出: ..\release\GitHubStarToolbox.exe
pause
