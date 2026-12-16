"""자비스 화면 표시: 오른쪽 아래에 뜨는 움직이는 원형 HUD + 질문/답 글.

표준입력으로 한 줄씩 JSON을 받는다.
  {"title": ..., "body": ..., "seconds": n, "mode": "wake|listen|transcribe|think|answer|error"}
      → 그 상태의 그래픽과 글로 바꿔 보여 준다. seconds 가 0이면 다음 메시지까지 계속,
        그 외에는 n초 뒤 천천히 사라진다.
  {"level": 0~1}
      → 지금 들리는 목소리 크기. 말하는 동안 가운데 빛과 막대가 목소리에 맞춰 움직인다.
창을 클릭하면 숨겨진다. 부모(자비스)가 끝나 표준입력이 닫히면 같이 종료한다.
"""
import json
import math
import os
import queue
import sys
import threading
import time
import tkinter as tk

BASE_W, BASE_H = 420, 205      # 크기 1배일 때 창 너비와 그래픽 높이
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")
LAYOUTS = {"center": 1.7, "corner": 1.0}   # 위치별 크기 배율
WIDTH, HUD_H, Z, WHERE = BASE_W, BASE_H, 1.0, "corner"
LAID_OUT = [False]
FPS_MS = 33                      # 약 30프레임
BG = "#0b1018"
FONT = "Malgun Gothic" if sys.platform == "win32" else "Noto Sans CJK KR"
MONO = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"

# 상태별 색, 회전 속도, 가운데 아래 글자
MODES = {
    "wake":       ("#4fd8ff", 2.5, "YES, SIR"),
    "listen":     ("#4fd8ff", 1.0, "LISTENING"),
    "transcribe": ("#a98bff", 2.0, "TRANSCRIBING"),
    "think":      ("#ffb23e", 4.0, "THINKING"),
    "answer":     ("#3fe6a8", 0.6, "RESPONSE"),
    "error":      ("#ff5f5f", 0.4, "ERROR"),
}

msgs = queue.Queue()


def reader():
    for raw in sys.stdin.buffer:
        try:
            msgs.put(json.loads(raw.decode("utf-8")))
        except Exception:
            pass
    msgs.put(None)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """색 a 와 b 를 t(0~1) 비율로 섞는다. 반투명 대신 배경색과 섞어 빛 번짐을 흉내 낸다."""
    t = max(0.0, min(1.0, t))
    ra, rb = hex2rgb(a), hex2rgb(b)
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(ra, rb))


root = tk.Tk()
root.withdraw()
root.overrideredirect(True)          # 제목 표시줄 없는 창
root.attributes("-topmost", True)
root.configure(bg=BG)

canvas = tk.Canvas(root, width=WIDTH, height=HUD_H, bg=BG, highlightthickness=0)
canvas.pack()
title = tk.Label(root, fg="#9fb3c8", bg=BG, anchor="w")
title.pack(fill="x")
body = tk.Label(root, fg="#eef3f8", bg=BG, justify="left", anchor="w")


def apply_layout():
    """settings.json 의 hud 값(center 기본 / corner)에 맞춰 크기를 정한다. 부를 때마다 다시 읽는다."""
    global WIDTH, HUD_H, Z, WHERE
    where = "center"
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            where = json.load(f).get("hud", "center")
    except Exception:
        pass
    if where not in LAYOUTS:
        where = "center"
    if where == WHERE and LAID_OUT[0]:
        return
    LAID_OUT[0] = True
    WHERE, Z = where, LAYOUTS[where]
    WIDTH, HUD_H = int(BASE_W * Z), int(BASE_H * Z)
    pad = int(16 * Z)
    canvas.config(width=WIDTH, height=HUD_H)
    title.config(font=(FONT, int(11 * Z), "bold"), padx=pad)
    body.config(font=(FONT, int(11 * Z)), padx=pad, pady=int(10 * Z), wraplength=WIDTH - 2 * pad)

S = {
    "mode": "listen", "color": MODES["listen"][0], "speed": 1.0,
    "angle": 0.0, "level": 0.0, "target_level": 0.0,
    "levels": [0.0] * 14, "born": 0.0, "alpha": 0.0, "fade_to": 0.0,
    "visible": False, "hide_job": None,
}


def set_alpha(a):
    try:
        root.attributes("-alpha", a)
    except tk.TclError:
        pass


def hide(_=None):
    S["fade_to"] = 0.0


for w in (root, canvas, title, body):
    w.bind("<Button-1>", hide)


def place():
    root.update_idletasks()
    h = root.winfo_reqheight()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    if WHERE == "center":
        x, y = (sw - WIDTH) // 2, max(20, (sh - h) // 2 - 40)
    else:
        x, y = sw - WIDTH - 24, sh - h - 72   # 작업 표시줄 위
    root.geometry(f"{WIDTH}x{h}+{x}+{y}")


def arc(cx, cy, r, start, extent, color, width):
    canvas.create_arc(cx - r, cy - r, cx + r, cy + r, start=start, extent=extent,
                      style="arc", outline=color, width=width)


def draw():
    now = time.time()
    color, mode = S["color"], S["mode"]
    # 처음 뜰 때 작은 원에서 튀어나오듯 커진다
    grow = min(1.0, (now - S["born"]) / 0.45)
    scale = (0.35 + 0.65 * (1 - (1 - grow) ** 3)) * Z
    w1, w2, w3 = max(1, round(Z)), max(2, round(2 * Z)), max(3, round(3 * Z))
    S["level"] += (S["target_level"] - S["level"]) * 0.35
    S["target_level"] *= 0.85              # 새 소리가 안 오면 서서히 가라앉음
    S["angle"] = (S["angle"] + S["speed"] * 2.2) % 360
    a, lv = S["angle"], S["level"]
    pulse = 0.5 + 0.5 * math.sin(now * (6 if mode == "think" else 2.5))

    canvas.delete("all")
    cx, cy = WIDTH / 2, 92 * Z

    # 바깥 눈금 고리: 밝은 부분이 원을 따라 돈다
    n = 72
    r1, r2 = 78 * scale, 84 * scale
    for i in range(n):
        deg = i * 360 / n
        ang = math.radians(deg)
        d = abs((deg - a * 0.6) % 360 - 180) / 180     # 밝은 곳에서 1
        rr = r2 + (4 * scale if i % 6 == 0 else 0)
        canvas.create_line(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang),
                           cx + rr * math.cos(ang), cy + rr * math.sin(ang),
                           fill=mix(BG, color, 0.12 + 0.75 * d ** 4), width=w1)

    # 서로 반대로 도는 고리 두 개
    for k in range(3):
        arc(cx, cy, 68 * scale, a + k * 120, 78, mix(BG, color, 0.9), w3)
    for k in range(2):
        arc(cx, cy, 57 * scale, -a * 1.4 + k * 180 + 20, 130, mix(BG, color, 0.45), w2)
    # 받아쓰기·생각 중에는 안쪽 고리가 빠르게 돈다
    if mode in ("think", "transcribe"):
        for k in range(8):
            arc(cx, cy, 47 * scale, a * 3 + k * 45, 22, mix(BG, color, 0.8), w2)
    else:
        arc(cx, cy, 47 * scale, 0, 359.9, mix(BG, color, 0.18), w1)

    # 가운데 빛: 목소리 크기와 숨쉬기에 맞춰 커졌다 작아진다
    core = (16 + 14 * lv + 3 * pulse) * scale
    for i in range(7, 0, -1):
        r = core + i * 3.2 * scale
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="",
                           fill=mix(BG, color, 0.06 + 0.05 * (7 - i) * (0.6 + 0.4 * pulse)))
    canvas.create_oval(cx - core, cy - core, cx + core, cy + core, outline="",
                       fill=mix(color, "#ffffff", 0.25 + 0.3 * lv))
    r = core * 0.45
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="", fill="#ffffff")

    # 양옆 음성 막대 (듣는 중에는 목소리를 따라, 나머지는 잔잔하게)
    if mode in ("listen", "wake"):
        S["levels"] = S["levels"][1:] + [lv]
    else:
        S["levels"] = S["levels"][1:] + [0.08 + 0.06 * math.sin(now * 5)]
    for side in (-1, 1):
        for i, v in enumerate(reversed(S["levels"])):
            x = cx + side * (102 + i * 7) * scale
            h = (3 + 34 * v * (1 - i / 16)) * scale
            canvas.create_line(x, cy - h, x, cy + h, fill=mix(BG, color, 0.75 - i * 0.04), width=w3)

    canvas.create_text(cx, cy + 102 * scale, text=MODES[mode][2],
                       fill=mix(BG, color, 0.9 * grow), font=(MONO, int(10 * Z), "bold"))


def apply_message(m):
    mode = m.get("mode") or S["mode"]
    if mode not in MODES:
        mode = "answer"
    color, speed, _ = MODES[mode]
    if not S["visible"] or mode == "wake":
        S["born"] = time.time()
        apply_layout()
    S["mode"], S["color"], S["speed"] = mode, color, speed
    title.config(text=m.get("title", ""), fg=mix(BG, color, 0.85))
    text = m.get("body", "")
    body.config(text=text)
    if text:
        body.pack(fill="x")
    else:
        body.pack_forget()
    place()
    if not S["visible"]:
        S["alpha"] = 0.0
        set_alpha(0.0)
        root.deiconify()
        S["visible"] = True
    root.lift()
    S["fade_to"] = 0.94
    if S["hide_job"]:
        root.after_cancel(S["hide_job"])
        S["hide_job"] = None
    if m.get("seconds"):
        S["hide_job"] = root.after(int(m["seconds"] * 1000), hide)


def tick():
    try:
        while True:
            m = msgs.get_nowait()
            if m is None:
                root.destroy()
                return
            if set(m) == {"level"}:
                S["target_level"] = max(S["target_level"], float(m["level"]))
            else:
                apply_message(m)
    except queue.Empty:
        pass
    if S["visible"]:
        # 부드럽게 나타나고 사라지기
        S["alpha"] += (S["fade_to"] - S["alpha"]) * 0.25
        set_alpha(S["alpha"])
        if S["fade_to"] == 0.0 and S["alpha"] < 0.03:
            root.withdraw()
            S["visible"] = False
        else:
            draw()
    root.after(FPS_MS, tick)


threading.Thread(target=reader, daemon=True).start()
root.after(FPS_MS, tick)
root.mainloop()
