@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 자비스 자동 실행 켜기 ===
if not exist .venv\Scripts\pythonw.exe (
  echo 처음이라 설치부터 합니다. 몇 분 걸립니다...
  set PY=
  where py >nul 2>nul && set PY=py
  if not defined PY where python >nul 2>nul && set PY=python
  if not defined PY (echo [!] 파이썬이 없습니다. https://www.python.org/downloads/ & pause & exit /b 1)
  call %%PY%% -m venv .venv || (echo [!] 가상환경 만들기 실패 & pause & exit /b 1)
  .venv\Scripts\python.exe -m pip install -q -r requirements.txt || (echo [!] 설치 실패 & pause & exit /b 1)
)
rem 이미 켜져 있는 자비스는 끄고 새로 켠다
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*.exe' -and $_.CommandLine -like '*hey_jarvis.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
rem 윈도우 시작할 때 창 없이 실행되도록 '시작프로그램'에 바로가기 만들기
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\HeyJarvis.lnk'); $s.TargetPath='%CD%\.venv\Scripts\pythonw.exe'; $s.Arguments='hey_jarvis.py --device-name Hands-Free --quiet'; $s.WorkingDirectory='%CD%'; $s.Save()" || (echo [!] 시작프로그램 등록 실패 & pause & exit /b 1)
rem 지금 바로 백그라운드로 켜기
start "" "%CD%\.venv\Scripts\pythonw.exe" hey_jarvis.py --device-name Hands-Free --quiet
echo.
echo 완료! 지금부터 창 없이 항상 듣고 있습니다. 컴퓨터를 켤 때도 자동으로 켜집니다.
echo "Hey Jarvis" 라고 불러 보세요.
echo 끄고 싶으면 autostart_off_windows.bat 을 더블클릭하세요.
echo 기록(문제 생겼을 때 확인용): %CD%\jarvis.log
pause
