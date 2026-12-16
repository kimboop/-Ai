@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 헤이 자비스 준비 중 (처음 한 번은 몇 분 걸립니다) ===
set PY=
where py >nul 2>nul && set PY=py
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo.
  echo [!] 파이썬이 설치돼 있지 않습니다.
  echo     https://www.python.org/downloads/ 에서 설치하세요.
  echo     설치 첫 화면 아래 "Add python.exe to PATH" 를 꼭 체크하세요.
  pause
  exit /b 1
)
if not exist .venv (
  %PY% -m venv .venv || (echo [!] 가상환경 만들기 실패 & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt || (echo [!] 설치 실패 - 위 메시지를 복사해서 보내 주세요 & pause & exit /b 1)
echo.
echo === 1단계: 마이크 찾기 (장치 이름이 뜰 때마다 말해 보세요) ===
python hey_jarvis.py --mic-test
echo.
set /p DEV=위 "추천 마이크" 번호를 입력하고 Enter (그냥 Enter = 기본 마이크): 
echo.
echo === 2단계: 실행 - "Hey Jarvis" 라고 불러 보세요. 끄려면 Ctrl+C ===
if "%DEV%"=="" (python hey_jarvis.py) else (python hey_jarvis.py --device %DEV%)
pause
