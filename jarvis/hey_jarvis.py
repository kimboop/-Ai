"""'헤이 자비스' 웨이크워드 → 'Yes, sir' 응답 프로그램 (openWakeWord 사용).

사용법:
    python hey_jarvis.py                 # 마이크로 계속 듣기 (Ctrl+C로 종료)
    python hey_jarvis.py --test some.wav # 마이크 대신 WAV 파일로 테스트

응답 소리: 이 파일과 같은 폴더의 yes_sir.wav 를 재생한다.
없으면 컴퓨터 기본 영어 TTS 음성으로 "Yes, sir" 라고 말한다.
"""
import argparse
import os
import platform
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# 대답 소리 파일: 앞에 있는 것부터 찾는다 (일레븐랩스에서 받은 mp3도 그대로 사용 가능)
YES_SIR_FILES = [os.path.join(HERE, n) for n in ("yes_sir.wav", "yes_sir.mp3")]
SAMPLE_RATE = 16000          # openWakeWord는 16kHz 모노 16bit 입력을 기대
CHUNK = 1280                 # 80ms 단위로 모델에 넣음
THRESHOLD = 0.5              # 이 점수 이상이면 '헤이 자비스'로 판단 (낮을수록 잘 반응, 높을수록 덜 반응)
COOLDOWN_SEC = 2.0           # 한 번 대답한 뒤 중복 반응 방지
GAIN = 1.0                   # 마이크 소리 키우기 배율 (작게 들어오는 블루투스 마이크용, settings.json)
SETTINGS_FILE = os.path.join(HERE, "settings.json")  # 켜져 있는 자비스가 2초마다 확인해 바로 반영
ON_WAKE = None               # 'Yes, sir' 다음에 할 일 (assistant.handle_wake). None이면 대답만.
ON_DETECT = None             # 알아들은 즉시 할 일 (화면 그래픽 띄우기)


def load_model():
    import openwakeword
    from openwakeword.model import Model
    from openwakeword.utils import download_models

    model_dir = os.path.join(os.path.dirname(openwakeword.__file__), "resources", "models")
    if not os.path.exists(os.path.join(model_dir, "hey_jarvis_v0.1.onnx")):
        print("hey_jarvis 모델 내려받는 중...")
        download_models(model_names=["hey_jarvis"])
    # onnx는 Windows/Mac/Linux 어디서나 설치가 쉬워서 onnx 백엔드를 쓴다
    return Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")


def pick_english_voice(voices):
    """영어 목소리 id를 고른다. Windows 목소리 id 경로의 'Tokens' 같은 글자에
    'en'이 들어 있어 한국어 목소리가 잘못 뽑히지 않도록, 이름/언어 코드로만 판단한다."""
    def lang_codes(v):
        out = []
        for x in (getattr(v, "languages", None) or []):
            if isinstance(x, bytes):
                x = x.decode("ascii", "ignore")
            out.append(str(x).strip("\x05 ").lower())
        return out
    for v in voices:  # 1순위: 이름에 English (Windows: "Microsoft Zira Desktop - English (United States)")
        if "english" in (v.name or "").lower():
            return v.id
    for v in voices:  # 2순위: 언어 코드 en / en-us / en_US
        if any(c == "en" or c.startswith(("en-", "en_")) for c in lang_codes(v)):
            return v.id
    for v in voices:  # 3순위: id에 en-us / en_us / en-gb 같은 지역 코드
        vid = (v.id or "").lower()
        if any(k in vid for k in ("en-us", "en_us", "en-gb", "en_gb", "enus", "engb")):
            return v.id
    return None


def speak_yes_sir():
    """yes_sir.wav(또는 .mp3) 재생, 없으면 기본 영어 TTS."""
    path = next((f for f in YES_SIR_FILES if os.path.exists(f)), None)
    if path:
        try:
            import sounddevice as sd
            import soundfile as sf
            data, sr = sf.read(path, dtype="float32")
            sd.play(data, sr)
            sd.wait()
            return
        except Exception as e:  # 오디오 장치 없음 등
            print(f"(wav 재생 실패: {e} → TTS로 대체)")
    try:
        import pyttsx3
        engine = pyttsx3.init()
        voice = pick_english_voice(engine.getProperty("voices"))
        if voice:
            engine.setProperty("voice", voice)
        engine.setProperty("rate", 165)  # 기본(200)은 너무 빨라 어색함
        engine.say("Yes, sir")
        engine.runAndWait()
        return
    except Exception as e:
        print(f"(pyttsx3 실패: {e} → OS 기본 명령 시도)")
    system = platform.system()
    cmds = {
        "Darwin": ["say", "Yes, sir"],
        "Windows": ["powershell", "-Command",
                    "Add-Type -AssemblyName System.Speech;"
                    "(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('Yes, sir')"],
    }.get(system, ["espeak", "Yes, sir"])
    try:
        subprocess.run(cmds, check=False)
    except FileNotFoundError:
        print("Yes, sir  (소리를 낼 TTS가 없어 글자로만 출력)")


def load_settings():
    import json
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def apply_settings(state):
    """settings.json 이 바뀌었으면 감지 기준·마이크 증폭을 바로 바꾼다 (자비스를 껐다 켤 필요 없음)."""
    global THRESHOLD, GAIN
    try:
        mtime = os.path.getmtime(SETTINGS_FILE)
    except OSError:
        return
    if mtime == state.get("settings_mtime"):
        return
    state["settings_mtime"] = mtime
    data = load_settings()
    try:
        t = float(data.get("threshold", THRESHOLD))
        if 0 < t < 1 and t != THRESHOLD:
            THRESHOLD = t
            print(f"\n[설정] 감지 기준을 {THRESHOLD:.2f}(으)로 바꿨습니다.")
        g = float(data.get("gain", GAIN))
        if 1 <= g <= 10 and g != GAIN:
            GAIN = g
            print(f"\n[설정] 마이크 소리를 {GAIN:g}배로 키웁니다.")
        if "assistant" in sys.modules:
            sys.modules["assistant"].GAIN = GAIN
    except Exception as e:
        print(f"\n(settings.json 읽기 실패: {e})")


def save_setting(key, value):
    import json
    data = load_settings()
    data[key] = value
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f)


def set_threshold(value):
    if not 0 < value < 1:
        print("기준은 0과 1 사이 숫자로 정해 주세요. (예: 0.4)")
        return False
    save_setting("threshold", value)
    print(f"감지 기준을 {value:.2f}(으)로 저장했습니다. 켜져 있는 자비스에 2초 안에 적용됩니다.")
    print("숫자가 낮을수록 잘 대답하고(엉뚱한 반응도 늘 수 있음), 높을수록 확실할 때만 대답합니다.")
    return True


def set_gain(value):
    if not 1 <= value <= 10:
        print("마이크 증폭은 1~10 사이로 정해 주세요. (예: 3 = 소리를 3배로)")
        return False
    save_setting("gain", value)
    print(f"마이크 소리를 {value:g}배로 키우도록 저장했습니다. 켜져 있는 자비스에 2초 안에 적용됩니다.")
    print("작은 목소리도 잘 알아듣게 됩니다. 너무 키우면 잡음에 반응할 수 있으니 2~4 정도를 권합니다.")
    return True


def set_control(state):
    save_setting("control", state)
    if state == "on":
        print("화면 조작을 켰습니다. '헤이 자비스, 크롬 열어 줘'처럼 말하면 직접 조작합니다.")
    else:
        print("화면 조작을 껐습니다. 질문에 답만 합니다.")
    return True


def set_hud(where):
    save_setting("hud", where)
    place = "화면 가운데에 크게" if where == "center" else "화면 오른쪽 아래에 작게"
    print(f"자비스 그래픽을 {place} 띄우도록 저장했습니다. 다음에 부를 때부터 적용됩니다.")
    return True


def amplify(audio):
    if GAIN == 1.0:
        return audio
    return np.clip(audio.astype(np.float32) * GAIN, -32768, 32767).astype(np.int16)


def detect(model, chunk, state):
    score = float(model.predict(chunk)["hey_jarvis"])
    state["peak"] = max(state.get("peak", 0.0), score)
    now = time.time()
    if score >= THRESHOLD and now - state["last"] > COOLDOWN_SEC:
        state["last"] = now
        print(f"\n[감지] 헤이 자비스! (점수 {score:.2f}) → Yes, sir")
        if ON_DETECT:
            try:
                ON_DETECT()
            except Exception:
                pass
        speak_yes_sir()
        model.reset()
        return True
    return False


def open_input_stream(sd, device):
    """16kHz로 열어 보고, 마이크가 지원 안 하면 장치 기본 속도로 열어 16kHz로 변환한다."""
    try:
        sd.check_input_settings(device=device, samplerate=SAMPLE_RATE,
                                channels=1, dtype="int16")
        rate = SAMPLE_RATE
    except Exception:
        rate = int(sd.query_devices(device, "input")["default_samplerate"])
    block = int(CHUNK * rate / SAMPLE_RATE)
    stream = sd.InputStream(device=device, samplerate=rate, channels=1,
                            dtype="int16", blocksize=block)
    return stream, rate, block


def run_microphone(model, device=None, show_meter=True):
    import sounddevice as sd
    from scipy.signal import resample_poly
    from math import gcd

    info = sd.query_devices(device, "input")
    stream, rate, block = open_input_stream(sd, device)
    g = gcd(SAMPLE_RATE, rate)
    print(f"마이크: {info['name']} ({rate}Hz)")
    print("듣는 중... 'Hey Jarvis'라고 불러 보세요. (종료: Ctrl+C)")
    if show_meter:
        print(f"아래 줄: 음량(말할 때 막대가 차야 정상) / 최고점수({THRESHOLD:.2f} 넘으면 대답)")
    state = {"last": 0.0, "peak": 0.0}
    apply_settings(state)
    level, last_print = 0, time.time()
    started, heard, warned = time.time(), False, False
    with stream:
        while True:
            audio, _ = stream.read(block)
            audio = amplify(audio[:, 0])
            level = max(level, int(np.abs(audio).max()))
            heard = heard or level >= 300
            if not heard and not warned and time.time() - started > 8:
                warned = True
                print("\n[주의] 8초 동안 소리가 거의 안 들어옵니다. "
                      "Ctrl+C로 끄고 'python hey_jarvis.py --mic-test'로 마이크를 찾아보세요.")
            if rate != SAMPLE_RATE:
                audio = resample_poly(audio.astype(np.float32), SAMPLE_RATE // g, rate // g)
                audio = np.clip(audio, -32768, 32767).astype(np.int16)
            if time.time() - state.get("settings_checked", 0) > 2:
                state["settings_checked"] = time.time()
                apply_settings(state)
            if detect(model, audio[:CHUNK], state) and ON_WAKE:
                try:
                    ON_WAKE(stream, rate, block)   # 질문 녹음 → 받아쓰기 → Claude → 화면 표시
                except Exception as e:
                    print(f"\n(질문 처리 중 오류: {e})")
                model.reset()
                state["last"] = time.time()        # 방금 대화 직후 바로 다시 반응하지 않게
            if show_meter and time.time() - last_print > 0.5:
                bar = "#" * min(20, level * 20 // 8000)
                print(f"\r음량 [{bar:<20}] 최고점수 {state['peak']:.2f}   ", end="", flush=True)
                level, state["peak"], last_print = 0, 0.0, time.time()


BT_WORDS = ("hands-free", "handsfree", "headset", "bluetooth", "airpods", "buds", "핸즈프리", "헤드셋")


def device_label(sd, i, d):
    try:
        api = sd.query_hostapis(d["hostapi"])["name"]
    except Exception:
        api = ""
    bt = "  [블루투스 이어폰 마이크로 보임]" if any(w in d["name"].lower() for w in BT_WORDS) else ""
    return f"{i}: {d['name']}" + (f" ({api})" if api else "") + bt


def mic_test(seconds=4):
    """모든 마이크를 하나씩 열어 소리가 들어오는지 확인하고, 제일 잘 들리는 번호를 알려 준다."""
    import sounddevice as sd
    results = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] <= 0:
            continue
        print(f"\n[{device_label(sd, i, d)}] — 지금 {seconds}초 동안 아무 말이나 해 보세요...", flush=True)
        try:
            stream, rate, block = open_input_stream(sd, i)
            peak, end = 0, time.time() + seconds
            with stream:
                while time.time() < end:
                    audio, _ = stream.read(block)
                    peak = max(peak, int(np.abs(audio).max()))
            print(f"    최고 음량 {peak}" + ("  (소리 안 들어옴)" if peak < 300 else "  ← 소리 들어옴"))
            results.append((peak, i, d["name"]))
        except Exception as e:
            print(f"    열 수 없음: {e}")
    good = [r for r in results if r[0] >= 300]
    print()
    if good:
        peak, i, name = max(good)
        print(f"추천 마이크: {i}번 ({name})\n실행: python hey_jarvis.py --device {i}")
    else:
        print("어느 마이크에서도 소리가 안 들어왔습니다. 마이크 권한(README '마이크 권한 켜기')을 확인하세요.")


def diagnose():
    """원인 파악용 정보를 한 번에 출력한다 (개인정보·파일 내용은 출력하지 않음)."""
    print(f"OS: {platform.system()} {platform.release()} / Python {platform.python_version()}")
    rel = platform.release().lower()
    if "microsoft" in rel or "wsl" in rel:
        print("!! WSL(리눅스 가상 환경)에서 실행 중 → 마이크가 안 잡힙니다. Windows의 PowerShell/명령 프롬프트에서 실행하세요.")
    try:
        import sounddevice as sd
    except Exception as e:
        print(f"!! sounddevice 불러오기 실패: {e}")
        return
    try:
        print("오디오 방식:", ", ".join(h["name"] for h in sd.query_hostapis()))
        print(f"기본 입력 장치 번호: {sd.default.device[0]}")
        print("입력 장치 목록:")
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0:
                print("  " + device_label(sd, i, d))
    except Exception as e:
        print(f"!! 장치 목록을 못 읽음: {e}")
        return
    print("\n기본 마이크로 3초 녹음합니다. 지금 말해 보세요...", flush=True)
    try:
        stream, rate, block = open_input_stream(sd, None)
        chunks, end = [], time.time() + 3
        with stream:
            while time.time() < end:
                a, overflow = stream.read(block)
                chunks.append(a[:, 0].copy())
        a = np.concatenate(chunks)
        print(f"녹음 {rate}Hz, 최고 음량 {int(np.abs(a).max())}, 0이 아닌 샘플 비율 {np.count_nonzero(a) / len(a):.0%}")
        if not np.any(a):
            print("!! 완전한 0(무음) → OS가 마이크를 막고 있을 가능성이 큽니다 (README '마이크 권한 켜기').")
    except Exception as e:
        print(f"!! 기본 마이크 열기 실패: {e}")


def run_test_file(model, path):
    import soundfile as sf
    audio, sr = sf.read(path, dtype="int16")
    if audio.ndim > 1:
        audio = audio[:, 0]
    if sr != SAMPLE_RATE:
        from scipy.signal import resample_poly
        audio = resample_poly(audio, SAMPLE_RATE, sr).astype(np.int16)
    audio = np.concatenate([audio, np.zeros(SAMPLE_RATE, dtype=np.int16)])
    state = {"last": 0.0}
    hits = sum(detect(model, audio[i:i + CHUNK], state)
               for i in range(0, len(audio) - CHUNK + 1, CHUNK))
    print(f"테스트 끝: 감지 {hits}회")
    return hits


def setup_log_if_no_console():
    """창 없이(pythonw) 실행되면 print가 갈 곳이 없으므로 jarvis.log 파일에 기록한다."""
    if sys.stdout is None or sys.stderr is None:
        log = open(os.path.join(HERE, "jarvis.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
        print(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} 자비스 시작 ---")


_LOCK = None


def single_instance_lock(port=47321):
    """두 개가 동시에 떠서 'Yes, sir'를 두 번 하지 않도록, 로컬 포트를 잠금처럼 쓴다."""
    import socket
    global _LOCK
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
    except OSError:
        return False
    _LOCK = s
    return True


def resolve_device(sd, device, device_name):
    """--device-name이 있으면 이름에 그 글자가 든 첫 입력 장치 번호를, 없으면 --device를 쓴다."""
    if not device_name:
        return device
    key = device_name.lower()
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and key in d["name"].lower():
            return i
    print(f"'{device_name}' 마이크를 못 찾아 기본 마이크를 씁니다.")
    return None


def listen_forever(model, device, device_name, show_meter):
    """마이크가 끊겨도(블루투스 꺼짐 등) 꺼지지 않고 5초마다 다시 연결을 시도한다."""
    import sounddevice as sd
    last_err = None
    while True:
        try:
            dev = resolve_device(sd, device, device_name)
            run_microphone(model, dev, show_meter)
        except KeyboardInterrupt:
            print("\n종료합니다.")
            return
        except Exception as e:  # 마이크 없음 / 권한 거부 / 블루투스 끊김
            if str(e) != last_err:
                print(f"\n마이크를 쓸 수 없습니다: {e}\n"
                      "→ 5초마다 다시 시도합니다. 이어폰 연결과 마이크 권한을 확인하세요. (끄기: Ctrl+C)")
                last_err = str(e)
            time.sleep(5)
            try:  # 장치 목록 새로 읽기 (블루투스 재연결 반영)
                sd._terminate()
                sd._initialize()
            except Exception:
                pass
            model.reset()


def main():
    p = argparse.ArgumentParser(description="헤이 자비스 → Yes, sir")
    p.add_argument("--test", metavar="WAV", help="마이크 대신 이 WAV 파일로 테스트")
    p.add_argument("--threshold", type=float, default=THRESHOLD,
                   help=f"감지 기준 점수 0~1 (기본 {THRESHOLD}, 높을수록 덜 민감)")
    p.add_argument("--list-devices", action="store_true", help="마이크 목록 보기")
    p.add_argument("--device", type=int, default=None,
                   help="쓸 마이크 번호 (--list-devices로 확인)")
    p.add_argument("--diagnose", action="store_true", help="문제 원인 파악용 정보 출력")
    p.add_argument("--mic-test", action="store_true",
                   help="모든 마이크를 차례로 시험해 소리가 들어오는 번호 찾기")
    p.add_argument("--device-name", default=None,
                   help="마이크 이름 일부로 고르기 (예: Hands-Free). 블루투스 재연결로 번호가 바뀌어도 찾음")
    p.add_argument("--set-threshold", type=float, metavar="숫자",
                   help="감지 기준 저장 (켜져 있는 자비스에도 바로 적용). 예: --set-threshold 0.4")
    p.add_argument("--set-gain", type=float, metavar="배율",
                   help="마이크 소리 키우기 저장 (켜져 있는 자비스에도 바로 적용). 예: --set-gain 3")
    p.add_argument("--set-hud", choices=["center", "corner"],
                   help="그래픽 위치: center = 화면 가운데 크게, corner = 오른쪽 아래 작게")
    p.add_argument("--set-control", choices=["on", "off"],
                   help="화면 조작 켜기/끄기 (on = 말로 앱 열기·입력·클릭 등, off = 답만)")
    p.add_argument("--setup", action="store_true",
                   help="Claude 설치·로그인 확인 + 음성 인식 모델 내려받기 (처음 한 번)")
    p.add_argument("--no-assistant", action="store_true",
                   help="질문·대답 없이 'Yes, sir' 만 하기")
    p.add_argument("--quiet", action="store_true", help="음량/점수 표시 끄기")
    args = p.parse_args()
    globals()["THRESHOLD"] = args.threshold
    setup_log_if_no_console()
    if args.list_devices:
        import sounddevice as sd
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0:
                print(device_label(sd, i, d))
        return
    if args.diagnose:
        diagnose()
        return
    if args.mic_test:
        mic_test()
        return
    if args.set_threshold is not None or args.set_gain is not None or args.set_hud or args.set_control:
        ok = True
        if args.set_control:
            ok = set_control(args.set_control) and ok
        if args.set_hud:
            ok = set_hud(args.set_hud) and ok
        if args.set_threshold is not None:
            ok = set_threshold(args.set_threshold) and ok
        if args.set_gain is not None:
            ok = set_gain(args.set_gain) and ok
        sys.exit(0 if ok else 1)
    if args.setup:
        import assistant
        sys.exit(0 if assistant.setup() else 1)
    model = load_model()
    if args.test:
        sys.exit(0 if run_test_file(model, args.test) else 1)
    if not single_instance_lock():
        print("자비스가 이미 실행 중입니다 (백그라운드 포함). 하나만 실행됩니다.")
        sys.exit(0)
    if not args.no_assistant:
        global ON_WAKE, ON_DETECT
        try:
            import assistant
            assistant.load_whisper_async()       # 첫 질문이 느리지 않게 미리 불러 두기
            assistant.POPUP.start()              # 그래픽 창 프로그램도 미리 준비
            ON_WAKE = assistant.handle_wake
            ON_DETECT = assistant.on_detect
            print("질문 모드: 'Yes, sir' 다음에 질문하면 Claude가 짧게 답해 화면에 보여 줍니다.")
        except Exception as e:
            print(f"(질문 모드를 켤 수 없어 'Yes, sir'만 합니다: {e})")
    listen_forever(model, args.device, args.device_name, not args.quiet)

if __name__ == "__main__":
    main()
