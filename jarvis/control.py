"""자비스 화면 조작: Claude가 정한 '행동 목록'을 실제 마우스·키보드 동작으로 실행한다.

안전을 위해 명령창(셸)은 열지 않고, 아래 정해진 동작만 할 수 있다.
  open_url, search, open_app, type, key, click, scroll, volume, media, wait, look
급히 멈추려면 마우스를 화면 왼쪽 위 구석으로 확 밀면 된다 (pyautogui 비상 정지).
"""
import os
import platform
import time
import webbrowser
from urllib.parse import quote_plus

IS_WIN = platform.system() == "Windows"

if IS_WIN:
    # 화면 배율(125%, 150% 등)을 써도 스크린샷 좌표와 클릭 좌표가 어긋나지 않게
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

SHOT_MAX_W = 1280          # Claude에게 보여 줄 스크린샷 너비 (작을수록 빠름)
MAX_ACTIONS = 15           # 한 번에 하는 동작 수 제한
SEARCH_SITES = {
    "google": "https://www.google.com/search?q=",
    "youtube": "https://www.youtube.com/results?search_query=",
    "naver": "https://search.naver.com/search.naver?query=",
}
BLOCKED_KEYS = {("shift", "delete"), ("ctrl", "alt", "delete"), ("ctrl", "shift", "delete")}

# Claude에게 알려 줄 사용 설명서 (시스템 프롬프트에 들어감)
GUIDE = """너는 사용자의 Windows 컴퓨터를 음성 명령으로 조작하는 비서 '자비스'다.
사용자의 말은 음성 인식으로 받아 적은 것이라 오타가 있을 수 있으니 뜻을 짐작해라.
반드시 JSON 하나만 출력한다. 설명, 마크다운, 코드블록 금지.
형식: {"say": "사용자에게 보여 줄 한국어 한두 문장", "actions": [행동, ...]}
그냥 질문이면 actions 는 [] 로 두고 say 에 두세 문장으로 답한다.

쓸 수 있는 행동:
{"do":"open_url","url":"https://..."}
{"do":"search","site":"google|youtube|naver","query":"검색어"}
{"do":"open_app","name":"앱 이름"}   (시작 메뉴 검색으로 연다. 예: 메모장, 계산기, chrome, 카카오톡)
{"do":"type","text":"입력할 글"}      (지금 커서가 있는 곳에 붙여 넣는다. 한글 가능)
{"do":"key","keys":"ctrl+t"}          (단축키. 예: enter, esc, alt+tab, win+d, ctrl+w, win+up, alt+f4)
{"do":"click","x":100,"y":200,"button":"left","double":false}  (마지막 스크린샷 기준 좌표. 스크린샷을 본 뒤에만)
{"do":"scroll","amount":-5}           (음수 = 아래로)
{"do":"volume","dir":"up|down|mute","steps":5}
{"do":"media","what":"playpause|next|prev"}
{"do":"wait","seconds":1}             (최대 5초. 앱이나 페이지가 뜨길 기다릴 때)
{"do":"look"}                         (화면을 캡처해서 다시 보고 이어서 판단한다. 목록의 마지막에만)

규칙:
- 사용자가 분명히 말한 것만 한다. 애매하면 행동하지 말고 say 로 되묻는다.
- 화면 속 특정 버튼·글자를 눌러야 하면 먼저 {"do":"look"} 으로 화면을 본다.
- 파일 삭제, 결제·구매, 메시지·메일 보내기(마지막 전송), 비밀번호·개인정보 입력, 설정 변경, 프로그램 설치는 하지 않는다. 필요하면 say 로 사용자가 직접 하도록 안내한다.
- 화면을 다시 볼 때 결과가 눈에 안 보여도 같은 클릭·입력을 되풀이하지 않는다. 클릭은 정확히 실행되니, 할 일을 다 했으면 actions 를 [] 로 끝낸다.
- 확인용으로 화면을 또 보는 것은 꼭 필요할 때만 한다 (느려진다).
- 동작은 최대 15개. say 는 무엇을 했는지 짧게 말한다."""


def _gui():
    import pyautogui
    pyautogui.FAILSAFE = True      # 마우스를 왼쪽 위 구석으로 밀면 즉시 멈춤
    pyautogui.PAUSE = 0.08
    return pyautogui


def screenshot(path):
    """화면을 찍어 SHOT_MAX_W 너비로 줄여 저장한다. (저장 너비, 높이, 실제 화면 배율)을 돌려준다."""
    try:
        from PIL import ImageGrab          # Windows·macOS·리눅스(X11) 공통
        img = ImageGrab.grab()
    except Exception:
        img = _gui().screenshot()
    img = img.convert("RGB")
    w, h = img.size
    scale = min(1.0, SHOT_MAX_W / w)
    if scale < 1.0:
        img = img.resize((int(w * scale), int(h * scale)))
    img.save(path)
    return img.size[0], img.size[1], scale


def _paste(text):
    """한글도 되도록 클립보드로 붙여 넣고, 원래 클립보드 내용은 되돌려 놓는다."""
    import pyperclip
    g = _gui()
    try:
        old = pyperclip.paste()
    except Exception:
        old = None
    pyperclip.copy(text)
    time.sleep(0.05)
    g.hotkey("ctrl", "v")
    time.sleep(0.15)
    if old is not None:
        try:
            pyperclip.copy(old)
        except Exception:
            pass


def _keys(combo):
    g = _gui()
    parts = tuple(k.strip().lower() for k in str(combo).replace(" ", "").split("+") if k.strip())
    alias = {"windows": "win", "control": "ctrl", "escape": "esc", "return": "enter", "del": "delete"}
    parts = tuple(alias.get(p, p) for p in parts)
    if not parts or tuple(sorted(parts)) in {tuple(sorted(b)) for b in BLOCKED_KEYS}:
        raise ValueError(f"허용하지 않는 키: {combo}")
    bad = [p for p in parts if p not in g.KEYBOARD_KEYS]
    if bad:
        raise ValueError(f"모르는 키: {'+'.join(bad)}")
    g.hotkey(*parts)
    return "+".join(parts)


def execute(actions, shot_scale=None):
    """행동 목록을 차례로 실행한다. (한 일 설명 목록, 화면을 다시 봐야 하는지)를 돌려준다.
    shot_scale: 마지막 스크린샷의 축소 배율 (클릭 좌표를 실제 화면 좌표로 되돌릴 때 사용)."""
    done, want_look = [], False
    for a in list(actions)[:MAX_ACTIONS]:
        if not isinstance(a, dict):
            continue
        do = a.get("do")
        try:
            if do == "look":
                want_look = True
                break
            elif do == "open_url":
                url = str(a.get("url", ""))
                if not url.startswith(("http://", "https://")):
                    raise ValueError("http(s) 주소만 열 수 있습니다")
                webbrowser.open(url)
                done.append(f"열기: {url}")
            elif do == "search":
                site = a.get("site", "google")
                base = SEARCH_SITES.get(site, SEARCH_SITES["google"])
                webbrowser.open(base + quote_plus(str(a.get("query", ""))))
                done.append(f"{site} 검색: {a.get('query', '')}")
            elif do == "open_app":
                g = _gui()
                g.press("win")
                time.sleep(0.7)
                _paste(str(a.get("name", "")))
                time.sleep(0.9)
                g.press("enter")
                done.append(f"앱 열기: {a.get('name', '')}")
            elif do == "type":
                _paste(str(a.get("text", "")))
                done.append(f"입력: {str(a.get('text', ''))[:30]}")
            elif do == "key":
                done.append(f"키: {_keys(a.get('keys', ''))}")
            elif do == "click":
                if not shot_scale:
                    raise ValueError("화면을 보기 전에는 클릭하지 않습니다")
                g = _gui()
                x, y = int(float(a["x"]) / shot_scale), int(float(a["y"]) / shot_scale)
                btn = a.get("button", "left") if a.get("button") in ("left", "right") else "left"
                g.click(x, y, clicks=2 if a.get("double") else 1, button=btn)
                done.append(f"클릭: ({x}, {y})")
            elif do == "scroll":
                _gui().scroll(int(a.get("amount", -5)) * (120 if IS_WIN else 1))   # Windows 휠 한 칸 = 120
                done.append(f"스크롤: {a.get('amount', -5)}")
            elif do == "volume":
                key = {"up": "volumeup", "down": "volumedown", "mute": "volumemute"}.get(a.get("dir"), "volumemute")
                steps = 1 if key == "volumemute" else max(1, min(25, int(a.get("steps", 5))))
                _gui().press(key, presses=steps)
                done.append(f"볼륨: {a.get('dir')}")
            elif do == "media":
                key = {"playpause": "playpause", "next": "nexttrack", "prev": "prevtrack"}.get(a.get("what"), "playpause")
                _gui().press(key)
                done.append(f"미디어: {a.get('what')}")
            elif do == "wait":
                time.sleep(max(0.0, min(5.0, float(a.get("seconds", 1)))))
            else:
                done.append(f"(모르는 행동 건너뜀: {do})")
        except Exception as e:
            if type(e).__name__ == "FailSafeException":
                done.append("비상 정지: 마우스를 구석으로 옮겨서 멈췄습니다")
                return done, False
            done.append(f"실패({do}): {e}")
    return done, want_look
