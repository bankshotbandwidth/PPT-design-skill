@echo off
chcp 65001 >nul
cd /d "%~dp0"
where node >nul 2>&1
if errorlevel 1 (
  echo 需要 Node.js 18 或更新版本。也可直接打开 HTML 文件离线投票。
  pause
  exit /b 1
)
node vote.cjs --lan
pause
