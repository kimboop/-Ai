#!/bin/bash
cd "$(dirname "$0")"
echo "=== 헤이 자비스 준비 중 (처음 한 번은 몇 분 걸립니다) ==="
if ! command -v python3 >/dev/null 2>&1; then
  echo "[!] 파이썬이 없습니다. https://www.python.org/downloads/ 에서 설치한 뒤 다시 더블클릭하세요."
  read -p "Enter를 누르면 닫힙니다"; exit 1
fi
[ -d .venv ] || python3 -m venv .venv || { echo "[!] 가상환경 만들기 실패"; read -p ""; exit 1; }
source .venv/bin/activate
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt || { echo "[!] 설치 실패 - 위 메시지를 복사해서 보내 주세요"; read -p ""; exit 1; }
echo
echo "=== 1단계: 마이크 찾기 (장치 이름이 뜰 때마다 말해 보세요) ==="
echo "(마이크 권한 창이 뜨면 '허용'을 누르세요)"
python hey_jarvis.py --mic-test
echo
read -p "위 '추천 마이크' 번호를 입력하고 Enter (그냥 Enter = 기본 마이크): " DEV
echo
echo "=== 2단계: 실행 - 'Hey Jarvis' 라고 불러 보세요. 끄려면 Ctrl+C ==="
if [ -z "$DEV" ]; then python hey_jarvis.py; else python hey_jarvis.py --device "$DEV"; fi
