"""'Yes, sir' 다음 단계: 말 녹음 → faster-whisper 한국어 받아쓰기 → claude -p 질문 → 짧은 답을 화면에 표시.

hey_jarvis.py 가 웨이크워드를 감지하면 handle_wake(stream, rate, block) 을 부른다.
claude 설치/로그인 준비는 setup() (콘솔 창에서 실행) 이 맡는다.
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IS_WIN = platform.system() == "Windows"
NO_WINDOW = 0x08000000 if IS_WIN else 0          # CREATE_NO_WINDOW: 창 없이 실행
NEW_CONSOLE = 0x00000010 if IS_WIN else 0        # CREATE_NEW_CONSOLE: 새 창으로 실행

WHISPER_MODEL = os.environ.get("JARVIS_WHISPER_MODEL", "small")  # tiny/base/small/medium
SYSTEM_PROMPT = ("너는 음성 비서다. 사용자의 말은 음성 인식으로 받아 적은 것이라 오타가 있을 수 있다. "
                 "한국어로 두세 문장으로 짧게 답하라. 마크다운, 목록, 이모지를 쓰지 마라.")
# claude 를 이 레포 폴더 밖에서 돌려야 레포의 CLAUDE.md 지침이 끼어들지 않는다
CLAUDE_CWD = os.path.join(os.path.expanduser("~"), ".jarvis")

# 녹음 설정 (블록 1개 = 80ms)
START_TIMEOUT_SEC = 6.0      # 이 시간 안에 말을 시작하지 않으면 취소
END_SILENCE_SEC = 0.8        # 말이 끝나고 이만큼 조용하면 녹음 끝 (짧을수록 빨리 넘어감)
MAX_RECORD_SEC = 15.0        # 최대 녹음 길이
MIN_SPEECH_LEVEL = 120       # 이보다 작은 소리는 말로 보지 않음 (int16 RMS, 작은 목소리도 잡히게)
GAIN = 1.0                   # hey_jarvis.py 가 settings.json 의 마이크 증폭 값을 넣어 준다


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- 화면 표시
class Popup:
    """popup.py 를 별도 프로세스로 띄워 두고, 표시할 내용을 한 줄씩 보낸다."""

    def __init__(self):
        self.proc = None

    def _ensure(self):
        if self.proc and self.proc.poll() is None:
            return True
        exe = sys.executable
        if IS_WIN:  # 콘솔 창이 같이 뜨지 않게 pythonw 사용
            w = os.path.join(os.path.dirname(exe), "pythonw.exe")
            exe = w if os.path.exists(w) else exe
        try:
            self.proc = subprocess.Popen([exe, os.path.join(HERE, "popup.py")],
                                         stdin=subprocess.PIPE, creationflags=NO_WINDOW)
            return True
        except Exception as e:
            log(f"(화면 표시 창을 못 띄움: {e})")
            self.proc = None
            return False

    def _send(self, data):
        if not self._ensure():
            return
        try:
            line = json.dumps(data, ensure_ascii=False)
            self.proc.stdin.write((line + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except Exception:
            self.proc = None

    def show(self, title, body="", seconds=0, mode="answer"):
        """seconds=0 이면 다음 메시지가 올 때까지 계속 표시.
        mode: wake / listen / transcribe / think / act / answer / error (그래픽 색과 움직임이 바뀜)"""
        log(f"[{title}] {body}".rstrip())
        self._send({"title": title, "body": body, "seconds": seconds, "mode": mode})

    def level(self, value):
        """말하는 동안 목소리 크기(0~1)를 보내 그래픽이 목소리에 맞춰 움직이게 한다."""
        if self.proc and self.proc.poll() is None:
            self._send({"level": round(max(0.0, min(1.0, value)), 3)})

    def hide_now(self):
        """그래픽을 즉시 숨긴다 (스크린샷·클릭 전에)."""
        self._send({"cmd": "hide_now"})

    def start(self):
        """처음 부를 때 늦지 않게 그래픽 창 프로그램을 미리 띄워 둔다."""
        self._ensure()


POPUP = Popup()


# ---------------------------------------------------------------- 녹음
def _rms(block):
    return float(np.sqrt(np.mean(block.astype(np.float32) ** 2)))


def record_command(stream, rate, block):
    """'Yes, sir' 직후 사용자의 말을 녹음해 16kHz float32 배열로 돌려준다. 말이 없으면 None."""
    from scipy.signal import resample_poly
    from math import gcd

    # 'Yes, sir' 재생하는 동안 쌓인 소리는 버린다
    try:
        while stream.read_available >= block:
            stream.read(block)
    except Exception:
        pass

    sec_per_block = block / rate
    noise = []
    chunks, pre = [], []
    started, silent_for, t = False, 0.0, 0.0
    while t < MAX_RECORD_SEC:
        audio, _ = stream.read(block)
        audio = audio[:, 0].astype(np.float32) * GAIN
        t += sec_per_block
        level = _rms(audio)
        POPUP.level(level / 2500.0)
        if len(noise) < 4:                       # 처음 0.3초로 주변 소음 크기 측정
            noise.append(level)
        threshold = max(MIN_SPEECH_LEVEL, 3.0 * float(np.median(noise)))
        if not started:
            pre = (pre + [audio])[-4:]            # 말 시작 직전 0.3초도 같이 담기
            if level > threshold:
                started, chunks = True, list(pre)
            elif t > START_TIMEOUT_SEC:
                return None
            continue
        chunks.append(audio)
        silent_for = silent_for + sec_per_block if level <= threshold else 0.0
        if silent_for >= END_SILENCE_SEC:
            break
    if not chunks:
        return None
    audio = np.clip(np.concatenate(chunks), -32768, 32767).astype(np.float32)
    if rate != 16000:
        g = gcd(16000, rate)
        audio = resample_poly(audio, 16000 // g, rate // g)
    return (audio / 32768.0).astype(np.float32)


# ---------------------------------------------------------------- 받아쓰기
_whisper = {"model": None, "error": None}
_whisper_ready = threading.Event()


def load_whisper_async():
    """첫 질문이 느리지 않게, 듣기 시작할 때 미리 음성 인식 모델을 불러 둔다."""
    def _load():
        try:
            from faster_whisper import WhisperModel
            _whisper["model"] = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8",
                                             cpu_threads=os.cpu_count() or 4)
        except Exception as e:
            _whisper["error"] = e
        finally:
            _whisper_ready.set()
    if not _whisper_ready.is_set() and _whisper["model"] is None:
        threading.Thread(target=_load, daemon=True).start()


def transcribe(audio16k):
    load_whisper_async()
    _whisper_ready.wait()
    if _whisper["model"] is None:
        raise RuntimeError(f"음성 인식 모델을 못 불러옴: {_whisper['error']}")
    segments, _ = _whisper["model"].transcribe(audio16k, language="ko", beam_size=1,
                                                   vad_filter=True, condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segments).strip()


# ---------------------------------------------------------------- Claude
def find_claude():
    p = shutil.which("claude")
    if p:
        return p
    home = os.path.expanduser("~")
    for cand in (os.path.join(home, ".local", "bin", "claude.exe"),
                 os.path.join(home, ".local", "bin", "claude"),
                 os.path.join(os.environ.get("APPDATA", ""), "npm", "claude.cmd")):
        if cand and os.path.exists(cand):
            return cand
    return None


def install_claude():
    """공식 설치 스크립트로 Claude Code 설치 (콘솔에서 진행 상황이 보이게)."""
    log("Claude Code(claude 명령)가 없어서 설치합니다...")
    if IS_WIN:
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
               "irm https://claude.ai/install.ps1 | iex"]
    else:
        cmd = ["bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"]
    subprocess.run(cmd)
    return find_claude()


def is_logged_in(claude):
    try:
        r = subprocess.run([claude, "auth", "status"], capture_output=True, timeout=60,
                           creationflags=NO_WINDOW)
        return r.returncode == 0
    except Exception:
        return False


def open_login(claude, wait):
    """claude auth login 실행 → 브라우저 로그인 창이 뜬다.
    wait=True: 지금 콘솔에서 끝날 때까지 기다림 / False: 새 창으로 띄우고 바로 돌아옴(백그라운드용)."""
    if wait:
        subprocess.run([claude, "auth", "login"])
    elif IS_WIN:
        subprocess.Popen([claude, "auth", "login"], creationflags=NEW_CONSOLE)
    else:
        subprocess.Popen([claude, "auth", "login"])


def setup():
    """콘솔에서 한 번: claude 설치 확인 → 로그인 확인 → 음성 인식 모델 내려받기."""
    claude = find_claude() or install_claude()
    if not claude:
        log("[!] claude 설치 후에도 명령을 못 찾았습니다. 새 PowerShell 창을 열고 다시 실행해 주세요.")
        return False
    log(f"claude 위치: {claude}")
    if is_logged_in(claude):
        log("Claude 로그인: 되어 있음")
    else:
        log("Claude 로그인이 필요합니다. 브라우저에서 로그인 창이 열립니다...")
        open_login(claude, wait=True)
        if not is_logged_in(claude):
            log("[!] 로그인이 아직 안 됐습니다. 로그인을 마친 뒤 다시 실행해 주세요.")
            return False
        log("Claude 로그인: 완료")
    log(f"음성 인식 모델({WHISPER_MODEL}) 준비 중... 처음 한 번은 몇 분 걸립니다 (약 500MB).")
    load_whisper_async()
    _whisper_ready.wait()
    if _whisper["model"] is None:
        log(f"[!] 음성 인식 모델 준비 실패: {_whisper['error']}")
        return False
    log("음성 인식 모델: 준비 완료")
    return True


def run_claude(prompt, system, allow_read=False):
    """claude -p 를 한 번 실행해 (출력 글, 오류 메시지) 를 돌려준다."""
    claude = find_claude()
    if not claude:
        return None, "claude 명령이 없습니다. autostart_on_windows.bat 을 다시 실행해 설치해 주세요."
    os.makedirs(CLAUDE_CWD, exist_ok=True)
    cmd = [claude, "-p",
           "--append-system-prompt", system,
           "--output-format", "text",
           "--no-session-persistence",
           "--strict-mcp-config"]          # 사용자 MCP 서버를 띄우지 않아 빠르게
    if allow_read:                         # 스크린샷 보기용: 파일 읽기만 허용
        cmd += ["--allowedTools", "Read", "--disallowedTools", "Bash", "Edit", "Write", "NotebookEdit",
                "WebFetch", "WebSearch", "Task"]
    else:
        cmd += ["--disallowedTools", "*"]   # 도구 없이 대답만
    try:
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120, cwd=CLAUDE_CWD, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return None, "Claude 응답이 너무 오래 걸려 취소했습니다."
    out = (r.stdout or "").strip()
    if r.returncode != 0 and not is_logged_in(claude):
        open_login(claude, wait=False)
        return None, "Claude 로그인이 필요합니다. 열린 창에서 로그인한 뒤 다시 불러 주세요."
    if r.returncode != 0 or not out:
        err = (r.stderr or r.stdout or "").strip().splitlines()
        return None, f"Claude 오류: {err[-1] if err else r.returncode}"
    return out, None


def ask_claude(question):
    """화면 조작 없이 질문에만 짧게 답한다."""
    return run_claude(question, SYSTEM_PROMPT)


def control_enabled():
    """settings.json 의 control 값 (기본: 켜짐)."""
    try:
        with open(os.path.join(HERE, "settings.json"), encoding="utf-8") as f:
            return json.load(f).get("control", "on") != "off"
    except Exception:
        return True


def plan(request, done, shot):
    """Claude에게 '무엇을 말하고 어떤 행동을 할지'를 JSON으로 받는다. (say, actions, 오류)"""
    import control
    lines = [f"사용자 요청: {request}"]
    if done:
        lines.append("지금까지 한 일: " + " / ".join(done))
    if shot:
        path, w, h = shot
        lines.append(f"방금 찍은 화면 스크린샷 파일: {path} (크기 {w}x{h}). Read 도구로 열어 보고, "
                     "클릭 좌표는 이 이미지 기준으로 정해라. 이어서 할 행동을 JSON으로 답해라.")
    out, err = run_claude("\n".join(lines), control.GUIDE, allow_read=bool(shot))
    if err:
        return None, [], err
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        return out, [], None              # JSON이 아니면 그냥 답으로 보여 준다
    acts = data.get("actions") or []
    return str(data.get("say", "")).strip(), acts if isinstance(acts, list) else [], None


MAX_LOOKS = 3                              # 화면을 다시 보고 이어서 하는 횟수 제한


def run_control(question):
    """요청을 행동으로 옮긴다. 화면을 봐야 하면 스크린샷을 찍어 최대 MAX_LOOKS 번 이어서 판단한다."""
    import control
    done, shot, scale, say = [], None, None, ""
    for _ in range(MAX_LOOKS + 1):
        say, actions, err = plan(question, done, shot)
        if err:
            return None, done, err
        if not actions:
            break
        POPUP.show("🖱 실행 중", say, mode="act")
        if any(isinstance(a, dict) and a.get("do") in ("click", "look") for a in actions):
            POPUP.hide_now()               # 화면 가운데 그래픽이 클릭·캡처를 가리지 않게
            time.sleep(0.35)
        new, want_look = control.execute(actions, scale)
        done += new
        log("(실행: " + " / ".join(new) + ")")
        if not want_look:
            break
        path = os.path.join(CLAUDE_CWD, "screen.png")
        try:
            w, h, scale = control.screenshot(path)
        except Exception as e:
            return say, done, f"화면을 캡처하지 못했어요: {e}"
        shot = (path, w, h)
        POPUP.show("👁 화면 보는 중", f"Q. {question}", mode="think")
    return say, done, None


# ---------------------------------------------------------------- 전체 흐름
def on_detect():
    """'헤이 자비스'를 알아들은 순간: 'Yes, sir'와 동시에 그래픽이 펼쳐진다."""
    POPUP.show("자비스", "", mode="wake")


def handle_wake(stream, rate, block):
    POPUP.show("🎙 말씀하세요", "질문을 말해 주세요...", mode="listen")
    audio = record_command(stream, rate, block)
    if audio is None:
        POPUP.show("자비스", "말씀을 못 들었어요. 다시 불러 주세요.", 5, mode="error")
        return
    POPUP.show("✍ 받아 적는 중", "", mode="transcribe")
    t0 = time.time()
    try:
        question = transcribe(audio)
    except Exception as e:
        POPUP.show("자비스 오류", str(e), 10, mode="error")
        return
    t1 = time.time()
    if not question:
        POPUP.show("자비스", "말씀을 알아듣지 못했어요. 다시 불러 주세요.", 5, mode="error")
        return
    POPUP.show("🤔 생각 중", f"Q. {question}", mode="think")
    done = []
    if control_enabled():
        try:
            answer, done, err = run_control(question)
        except Exception as e:
            answer, err = None, f"화면 조작 중 오류: {e}"
    else:
        answer, err = ask_claude(question)
    t2 = time.time()
    timing = f"받아쓰기 {t1 - t0:.1f}초 · 답 {t2 - t1:.1f}초"
    log(f"(걸린 시간: {timing}, 녹음 길이 {len(audio) / 16000:.1f}초)")
    did = ("\n\n✔ " + "\n✔ ".join(done)) if done else ""
    if err:
        POPUP.show("자비스", f"Q. {question}\n\n{err}{did}", 15, mode="error")
        return
    POPUP.show(f"💬 자비스  ({timing})", f"Q. {question}\n\nA. {answer}{did}", 25, mode="answer")
