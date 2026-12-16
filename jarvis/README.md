# 헤이 자비스 → "Yes, sir" → 질문하면 Claude가 짧게 대답

"헤이 자비스(Hey Jarvis)"라고 부르면 `yes_sir.wav`를 틀어 대답합니다.
`yes_sir.wav`가 없으면 컴퓨터 기본 영어 목소리로 "Yes, sir"라고 말합니다.
웨이크워드 인식은 openWakeWord의 기본 제공 `hey_jarvis` 모델을 씁니다(처음 실행 때 자동 다운로드).

## 가장 쉬운 방법 (더블클릭)

1. 파이썬이 없으면 https://www.python.org/downloads/ 에서 설치 (Windows는 첫 화면의 **"Add python.exe to PATH" 체크**).
2. 이 폴더를 내려받기: https://github.com/kimboop/-Ai/archive/refs/heads/claude/great-bardeen-amgkep.zip → 압축 풀기 → 안의 `jarvis` 폴더 열기.
3. **Windows**: `run_windows.bat` 더블클릭 / **Mac**: `run_mac.command`를 마우스 오른쪽 클릭 → "열기".
4. 마이크 찾기 단계에서 장치 이름이 뜰 때마다 말하고, 마지막에 나온 추천 번호를 입력 → "Hey Jarvis"라고 부르기.

## 설치 (내 컴퓨터, 마이크 필요)

```bash
pip install -r requirements.txt
```

Linux에서 `tflite-runtime` 오류가 나면:

```bash
pip install --no-deps openwakeword==0.6.0 && pip install onnxruntime scipy scikit-learn tqdm requests numpy sounddevice soundfile pyttsx3
```

(Linux는 `sudo apt install libportaudio2 espeak-ng`도 필요할 수 있습니다.)

## 실행

```bash
python hey_jarvis.py
```

"Hey Jarvis"라고 영어 발음으로 부르면 됩니다. 종료는 Ctrl+C.

- 내 목소리 파일을 쓰려면 `yes_sir.wav`를 이 폴더에 넣으세요.
- 민감도 조절: 기본 감지 기준은 0.5입니다. 불러도 잘 못 알아들으면 내리고(예: `--threshold 0.4`), 엉뚱한 소리에 자주 반응하면 올리세요(예: `--threshold 0.7`).
- 켜 둔 채로 바로 바꾸기: `python hey_jarvis.py --set-threshold 0.4` → 켜져 있는 자비스(백그라운드 포함)에 2초 안에 적용되고, 다음에 켤 때도 유지됩니다.
- 작은 목소리로 불러도 알아듣게 하려면 숫자를 더 낮추세요 (예: `--set-threshold 0.3`). 시험해 보니 0.3까지는 잘못 알아듣는 일이 드물었습니다.
- 마이크 소리 키우기: `python hey_jarvis.py --set-gain 2` (1~10배). 녹음 시작과 받아쓰기에 도움이 됩니다. 단, 호출어 인식 자체는 기준 숫자를 낮추는 쪽이 더 효과적입니다.
- 반응 속도: 화면 창 제목에 `받아쓰기 X초 · 답 Y초`가 나옵니다. 받아쓰기가 느리면 `JARVIS_WHISPER_MODEL=base`로 더 가벼운 모델을 쓸 수 있습니다.
- 마이크 없이 테스트: `python hey_jarvis.py --test 녹음파일.wav`

## 질문하기 (Claude가 대답)

"Hey Jarvis" → "Yes, sir" 다음에 **한국어로 질문**하면:
1. 말이 끝나고 1.2초 조용해지면 녹음을 멈추고, faster-whisper(`small` 모델)로 받아 적습니다.
2. `claude -p`로 물어보고, 두세 문장짜리 짧은 답을 **화면 오른쪽 아래 창**에 25초 동안 보여 줍니다 (클릭하면 닫힘).

- 준비(처음 한 번): `python hey_jarvis.py --setup` — claude가 없으면 공식 설치 스크립트로 설치, 로그인이 안 돼 있으면 `claude auth login`으로 로그인 창을 띄우고, 음성 인식 모델(약 500MB)을 내려받습니다. `autostart_on_windows.bat`이 이 단계를 자동으로 실행합니다.
- 질문 없이 "Yes, sir"만 하려면: `--no-assistant`
- 받아쓰기가 부정확하면 더 큰 모델: 환경변수 `JARVIS_WHISPER_MODEL=medium` (느려짐)
- Claude는 이 레포 밖의 `~/.jarvis` 폴더에서 도구 없이(답만) 실행됩니다.

## 대답 목소리를 자연스럽게 바꾸기

```bash
python make_voice.py --samples
```

추천 목소리 9개(가장 자연스러운 Multilingual 목소리 포함)를 차례로 들려주고, 고른 목소리로 `yes_sir.wav`를 만듭니다.
켜 둔 자비스는 다음 대답부터 바로 이 목소리를 씁니다. 원래 목소리로 돌리려면 `yes_sir.wav`를 지우세요.
(Microsoft 신경망 음성을 써서 인터넷 연결이 필요합니다. 블루투스 이어폰 마이크를 쓰는 동안은 통화 음질로 들립니다.)

### 가장 자연스러운 목소리: 일레븐랩스(ElevenLabs)

1. https://elevenlabs.io 가입 → **Text to Speech**.
2. 목소리 고르기: **Voice Library**에서 `butler`, `British`, `deep` 등으로 검색해 마음에 드는 목소리를 추가.
3. 문장 칸에 `Yes, sir.` 입력 → 생성 → 들어 보고 마음에 들면 **다운로드(mp3)**.
4. 받은 파일 이름을 `yes_sir.mp3`로 바꿔 이 `jarvis` 폴더에 넣기. (같은 폴더에 `yes_sir.wav`가 있으면 그게 먼저 쓰이니 지우세요.)

## 항상 켜 두기 (Windows, 컴퓨터 켜면 자동 실행)

- **켜기**: `autostart_on_windows.bat` 더블클릭 → 창 없이 백그라운드에서 항상 듣고, 컴퓨터를 켤 때도 자동으로 켜집니다.
- **끄기**: `autostart_off_windows.bat` 더블클릭 → 지금 끄고 자동 실행도 해제합니다.
- 블루투스 이어폰이 끊겼다 다시 연결돼도 이름(`Hands-Free`)으로 다시 찾아서 이어 듣습니다.
- 문제가 생기면 이 폴더의 `jarvis.log`를 열어 보세요.
- 주의: 자비스가 이어폰 마이크를 계속 쓰는 동안 이어폰 소리는 **통화 음질**로 바뀝니다. 음악·영상을 볼 때는 끄기를 누르세요.

## 인식이 안 될 때

실행하면 화면 아래에 `음량 [####    ] 최고점수 0.35` 같은 줄이 계속 바뀝니다.

1. **말해도 음량 막대가 안 차면** 마이크가 소리를 못 받는 것입니다.
   - `python hey_jarvis.py --mic-test`를 실행하면 마이크를 하나씩 3초씩 시험하고, 소리가 들어오는 번호를 알려 줍니다. 그 번호로 `python hey_jarvis.py --device 번호` 실행.
   - 모든 마이크가 "소리 안 들어옴"이면 아래 "마이크 권한 켜기"를 확인하세요.
2. **막대는 차는데 최고점수가 기준(0.5)보다 조금 낮으면** 기준을 내리세요: `--threshold 0.4`
3. **최고점수가 0.1 아래면** 발음 문제일 가능성이 큽니다. 영어로 "헤이-**자**-비스"보다 "Hey, **Jar**-vis"처럼 또박또박, 마이크에서 30cm~1m 거리에서 불러 보세요.

## 마이크 권한 켜기

- **Windows**: 설정 → 개인 정보 및 보안 → 마이크 → "마이크 액세스" 켜기, "앱에서 마이크에 액세스하도록 허용" 켜기, 그 아래 **"데스크톱 앱에서 마이크에 액세스하도록 허용"**도 켜기. 그다음 설정 → 시스템 → 소리 → 입력에서 쓰는 마이크를 고르고 "마이크 테스트" 막대가 움직이는지 확인.
- **Mac**: 시스템 설정 → 개인정보 보호 및 보안 → 마이크 → 사용하는 **터미널(또는 iTerm, VS Code)** 켜기. 켠 뒤 터미널을 완전히 껐다 다시 열어야 적용됩니다.
- 노트북 키보드의 마이크 음소거 키(🎤 표시)나 헤드셋의 음소거 스위치도 확인하세요.


## 블루투스 이어폰을 쓸 때

블루투스 이어폰은 **음악용 장치**와 **통화용(마이크) 장치**가 따로 잡힙니다. 마이크는 통화용 쪽(`Headset`, `Hands-Free`, `핸즈프리` 같은 이름)에만 있습니다.
`--mic-test`나 `--list-devices`에서 이런 장치에는 `[블루투스 이어폰 마이크로 보임]` 표시가 붙습니다.

- 이어폰 마이크를 쓰려면: 그 번호로 `python hey_jarvis.py --device 번호`. 마이크가 켜지는 동안 이어폰 소리가 통화 음질로 바뀌는 건 정상입니다.
- **추천**: 블루투스 마이크는 음질이 낮아 인식률이 떨어질 수 있습니다. 듣기는 **노트북 내장 마이크**(`--device 내장마이크번호`), 대답 소리는 이어폰으로 듣는 조합이 가장 잘 됩니다.
- Windows: 설정 → 시스템 → 소리 → 입력에서 이어폰이 "헤드셋/Hands-Free"로 보이는지 확인. 안 보이면 블루투스 설정에서 이어폰을 "제거" 후 다시 연결.
- Mac: 시스템 설정 → 사운드 → 입력에서 이어폰(AirPods 등)이 선택돼 있는지 확인.

## 화면 그래픽 (자비스 HUD)

'헤이 자비스'라고 부르면 화면 가운데에 마법진 같은 그래픽이 나타납니다 (디자인: Gemini, 검수·수정: Claude). 빛 입자가 소용돌이치며 모여들고, 코어가 켜지는 순간 충격파가 퍼진 뒤 마법진이 떠오릅니다. 답은 타자 치듯 한 글자씩 나오고, 사라질 때는 입자가 흩어집니다. Windows에서는 배경이 투명해 그래픽만 화면 위에 떠 보입니다.
- 위치 바꾸기: `python hey_jarvis.py --set-hud corner` (오른쪽 아래 작게) / `--set-hud center` (가운데 크게, 기본값). 다음에 부를 때부터 적용됩니다.
- 파란색 LISTENING: 듣는 중입니다. 말하면 가운데 빛과 양옆 막대가 목소리에 맞춰 움직입니다.
- 보라색 TRANSCRIBING: 받아 적는 중입니다.
- 주황색 THINKING: Claude가 생각하는 중입니다. 고리가 빠르게 돕니다.
- 초록색 RESPONSE: 답을 보여 줍니다. 25초 뒤 천천히 사라지고, 클릭하면 바로 사라집니다.
- 빨간색 ERROR: 못 들었거나 오류가 난 경우입니다.
