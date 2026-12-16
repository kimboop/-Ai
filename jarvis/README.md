# 헤이 자비스 → "Yes, sir"

"헤이 자비스(Hey Jarvis)"라고 부르면 `yes_sir.wav`를 틀어 대답합니다.
`yes_sir.wav`가 없으면 컴퓨터 기본 영어 목소리로 "Yes, sir"라고 말합니다.
웨이크워드 인식은 openWakeWord의 기본 제공 `hey_jarvis` 모델을 씁니다(처음 실행 때 자동 다운로드).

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
- 민감도 조절: 기본 감지 기준은 0.7입니다. 엉뚱한 소리에 자주 반응하면 올리고(예: `python hey_jarvis.py --threshold 0.8`), 불러도 잘 못 알아들으면 내리세요(예: `--threshold 0.5`).
- 마이크 없이 테스트: `python hey_jarvis.py --test 녹음파일.wav`

## 인식이 안 될 때

실행하면 화면 아래에 `음량 [####    ] 최고점수 0.35` 같은 줄이 계속 바뀝니다.

1. **말해도 음량 막대가 안 차면** 마이크가 소리를 못 받는 것입니다.
   - `python hey_jarvis.py --list-devices`로 마이크 번호를 보고 `python hey_jarvis.py --device 번호`로 실행하세요.
   - Windows/Mac 설정에서 터미널(또는 Python)의 마이크 권한을 켜세요.
2. **막대는 차는데 최고점수가 기준(0.7)보다 조금 낮으면** 기준을 내리세요: `--threshold 0.5`
3. **최고점수가 0.1 아래면** 발음 문제일 가능성이 큽니다. 영어로 "헤이-**자**-비스"보다 "Hey, **Jar**-vis"처럼 또박또박, 마이크에서 30cm~1m 거리에서 불러 보세요.

