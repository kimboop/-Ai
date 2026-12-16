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
- 너무 자주/안 반응하면 `hey_jarvis.py`의 `THRESHOLD`(기본 0.5)를 올리거나 내리세요.
- 마이크 없이 테스트: `python hey_jarvis.py --test 녹음파일.wav`
