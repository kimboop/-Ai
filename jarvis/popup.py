"""자비스 HUD: 신비롭고 고대 마법진과 미래 기술이 융합된 비주얼 인터페이스.
(디자인·모션: Gemini가 설계, Claude가 검수·수정)

표준입력(stdin) JSON 프로토콜:
  {"title": ..., "body": ..., "seconds": n, "mode": "wake|listen|transcribe|think|answer|error"}
  {"level": 0.0 ~ 1.0}  (음성 입력 레벨)
클릭 시 숨김, stdin 종료 시 프로그램 종료.
"""
import json
import math
import os
import queue
import random
import sys
import threading
import time
import tkinter as tk

# 기본 설정 및 상수
BASE_W = 440
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")
LAYOUTS = {"center": 1.7, "corner": 1.0}
FPS_MS = 33
FONT = "Malgun Gothic" if sys.platform == "win32" else "Noto Sans CJK KR"
MONO = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"

# 투명 윈도우 키 및 심연 배경색 (Chroma-Key)
CHROMA = "#010306"
PORTAL_BG = "#080d16"
PANEL_BG = "#0b111c"

# 상태별 테마 색상, 회전 계수, 표기 텍스트
MODES = {
    "wake":       ("#4fd8ff", 2.0, "AWAKENING"),
    "listen":     ("#4fd8ff", 1.0, "LISTENING"),
    "transcribe": ("#a98bff", 2.2, "TRANSCRIBING"),
    "think":      ("#ffb23e", 3.8, "CONCENTRATING"),
    "act":        ("#ff6ad5", 3.0, "EXECUTING"),
    "answer":     ("#3fe6a8", 0.7, "COMMUNING"),
    "error":      ("#ff5454", 0.5, "DISRUPTED"),
}

msgs = queue.Queue()


def reader():
    """표준입력으로부터 JSON 패킷을 비동기로 수신."""
    for raw in sys.stdin.buffer:
        try:
            line = raw.decode("utf-8").strip()
            if line:
                msgs.put(json.loads(line))
        except Exception:
            pass
    msgs.put(None)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(c1, c2, t):
    """두 색상을 t(0~1) 비율로 보간 블렌딩 (빛 번짐/글로우 시뮬레이션)."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = hex2rgb(c1)
    r2, g2, b2 = hex2rgb(c2)
    return "#%02x%02x%02x" % (
        int(r1 + (r2 - r1) * t),
        int(g1 + (g2 - g1) * t),
        int(b1 + (b2 - b1) * t)
    )


# 64개의 성좌/에테르 파티클 초기화
PARTICLES = []
for _ in range(64):
    PARTICLES.append({
        "angle": random.uniform(0, math.pi * 2),
        "dist": random.uniform(30, 95),
        "speed": random.uniform(0.6, 1.8) * random.choice([-1, 1]),
        "size": random.uniform(1.0, 2.2),
        "phase": random.uniform(0, math.pi * 2),
    })

# 전역 상태 머신
S = {
    "mode": "listen", "color": MODES["listen"][0], "speed": 1.0,
    "angle": 0.0, "level": 0.0, "target_level": 0.0,
    "waveform": [0.0] * 24, "born": 0.0, "shock_born": -1.0,
    "alpha": 0.0, "fade_to": 0.0, "visible": False, "hide_job": None,
    "scale": 1.0, "where": "center", "w": BASE_W, "h": 220,
    "title_text": "", "body_full": "", "body_shown": "",
    "type_idx": 0, "type_last": 0.0, "error_flicker": 0.0,
}

# Tkinter 윈도우 구성
root = tk.Tk()
root.withdraw()
root.overrideredirect(True)
root.attributes("-topmost", True)
root.configure(bg=CHROMA)
if sys.platform == "win32":
    try:
        root.attributes("-transparentcolor", CHROMA)
    except tk.TclError:
        pass



def no_focus():
    """Windows: 자비스 창이 키보드 포커스를 뺏지 않게 한다 (입력·단축키가 원래 창으로 가도록)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
        GWL_EXSTYLE, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW = -20, 0x08000000, 0x00000080
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, u.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
    except Exception:
        pass


def foreground():
    """지금 사용자가 쓰고 있는 창 (Windows 전용)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        return ctypes.windll.user32.GetForegroundWindow()
    except Exception:
        return None


def give_back_focus(prev):
    """자비스 창이 나타나며 포커스를 가져갔다면 원래 창에 돌려준다."""
    if not prev:
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        if u.GetForegroundWindow() != prev:
            u.SetForegroundWindow(prev)
    except Exception:
        pass


canvas = tk.Canvas(root, bg=CHROMA, highlightthickness=0)
canvas.pack(fill="both", expand=True)


def set_alpha(a):
    try:
        root.attributes("-alpha", max(0.0, min(1.0, a)))
    except tk.TclError:
        pass


def hide(_=None):
    """부드럽게 마법진을 해제하며 소멸."""
    S["fade_to"] = 0.0


root.bind("<Button-1>", hide)
canvas.bind("<Button-1>", hide)


def apply_layout():
    """settings.json 레이아웃 반영 (center=1.7배 화면 중앙 / corner=1.0배 우하단)."""
    where = "center"
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                where = json.load(f).get("hud", "center")
    except Exception:
        pass
    S["where"] = where if where in LAYOUTS else "center"
    S["scale"] = LAYOUTS[S["where"]]


def relayout_window():
    """텍스트 길이에 맞춰 창 크기와 좌표를 계산 (타이핑 중 덜컹거림 방지)."""
    Z = S["scale"]
    w = int(BASE_W * Z)
    base_hud_h = int(222 * Z)
    extra_h = 0
    if S["title_text"] or S["body_full"]:
        # 실제로 줄바꿈될 높이를 미리 재서 패널 크기를 정한다 (타자기 효과 중 덜컹거림 방지)
        text_w = w - int(40 * Z) - int(28 * Z)
        body_h = 0
        if S["body_full"]:
            probe = canvas.create_text(-5000, -5000, anchor="nw", text=S["body_full"], width=text_w,
                                       font=(FONT, max(8, int(9.5 * Z))))
            x1, y1, x2, y2 = canvas.bbox(probe)
            canvas.delete(probe)
            body_h = y2 - y1 + int(10 * Z)
        extra_h = int(42 * Z) + body_h
    h = base_hud_h + extra_h
    S["w"], S["h"] = w, h

    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    if S["where"] == "center":
        x = (sw - w) // 2
        y = max(30, (sh - h) // 2 - int(40 * Z))
    else:
        x = sw - w - int(24 * Z)
        y = sh - h - int(60 * Z)

    root.geometry(f"{w}x{h}+{x}+{y}")
    canvas.config(width=w, height=h)


def draw_poly_star(cx, cy, r, rot, color, width):
    """신비로운 고대 헥사그램(이중 정삼각형) 소환."""
    for offset in (0, math.pi / 3):
        pts = []
        for i in range(3):
            ang = rot + offset + i * (2 * math.pi / 3)
            pts.extend([cx + r * math.cos(ang), cy + r * math.sin(ang)])
        canvas.create_polygon(pts, fill="", outline=color, width=width)


def draw_rounded_panel(x1, y1, x2, y2, r, fill, outline):
    """매끄러운 아케인 룬 텍스트 패널 렌더링."""
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1
    ]
    canvas.create_polygon(points, smooth=True, fill=fill, outline=outline, width=1)


def draw():
    """모션 그래픽스 프레임 렌더링 (단일 캔버스 일괄 드로우)."""
    now = time.time()
    canvas.delete("all")

    Z = S["scale"]
    cx = S["w"] / 2
    cy = int(105 * Z)
    color, mode = S["color"], S["mode"]
    born_dt = now - S["born"]

    # 에러 모드 노이즈/글리치 효과
    gx, gy = 0, 0
    if mode == "error":
        S["error_flicker"] = random.random()
        if S["error_flicker"] > 0.4:
            gx = random.uniform(-2.5, 2.5) * Z
            gy = random.uniform(-1.5, 1.5) * Z
    cx += gx
    cy += gy

    # 부드러운 상태 보간 및 호흡(Pulse) 연산
    S["level"] += (S["target_level"] - S["level"]) * 0.35
    S["target_level"] *= 0.82
    S["angle"] = (S["angle"] + S["speed"] * 0.038) % (math.pi * 2)
    lv = S["level"]
    a = S["angle"]
    pulse = 0.5 + 0.5 * math.sin(now * (8.0 if mode == "think" else 2.6))

    # 소멸(Fade-out) 시 마법진 축소 연출
    disperse = max(0.0, 1.0 - S["alpha"]) if S["fade_to"] == 0.0 else 0.0
    awake_prog = min(1.0, born_dt / 0.55)
    portal_r = int((88 * awake_prog * (1.0 - disperse * 0.7)) * Z)

    # 1. 심연의 포털 배경 디스크
    if portal_r > 3:
        canvas.create_oval(
            cx - portal_r, cy - portal_r, cx + portal_r, cy + portal_r,
            fill=PORTAL_BG, outline=mix(PORTAL_BG, color, 0.25), width=int(1.5 * Z)
        )

    # 2. 깨어남(Wake) 충격파 파동
    shock_dt = now - S["shock_born"]
    if 0.0 <= shock_dt < 0.6:
        st = shock_dt / 0.6
        shock_r = (18 + 76 * (1 - (1 - st) ** 2)) * Z
        shock_col = mix(PORTAL_BG, color, (1.0 - st) * 0.7)
        canvas.create_oval(
            cx - shock_r, cy - shock_r, cx + shock_r, cy + shock_r,
            outline=shock_col, width=max(1, int(2.5 * (1.0 - st) * Z))
        )

    # 3. 에테르 파티클 시스템 (나선 흡수 -> 궤도 선회 -> 외곽 확산)
    for p in PARTICLES:
        p["phase"] += 0.04
        if mode == "wake" and born_dt < 0.5:
            # 외부에서 코어로 빨려 들어오는 나선형 궤적
            e = 1 - (1 - born_dt / 0.5) ** 3          # 빨려 들어오다 부드럽게 멈춤
            p_dist = (170 + (p["dist"] - 170) * e) * Z
            p["angle"] += 0.09 * (1 - e) + 0.01
        elif disperse > 0.0:
            p_dist = (p["dist"] + disperse * 90.0) * Z
        else:
            p["angle"] += p["speed"] * (0.015 if mode != "think" else 0.045)
            p_dist = (p["dist"] + 4 * math.sin(p["phase"])) * Z

        px = cx + p_dist * math.cos(p["angle"])
        py = cy + p_dist * math.sin(p["angle"])
        sz = p["size"] * Z * (0.6 + 0.4 * math.sin(p["phase"]))
        p_col = mix(PORTAL_BG, color, min(1.0, 0.3 + 0.7 * (1.0 - disperse)))
        canvas.create_oval(px - sz, py - sz, px + sz, py + sz, fill=p_col, outline="")

    # 4. 아케인 마법진 & 룬 서클 (레이어 순차 생성)
    if awake_prog > 0.15 and disperse < 0.9:
        sigil_alpha = min(1.0, (awake_prog - 0.15) / 0.7) * (1.0 - disperse)
        w_line = max(1, int(1.2 * Z))

        # 외곽 눈금 링
        r_outer = 82 * Z * awake_prog
        for i in range(28):
            deg = i * (2 * math.pi / 28) - a * 0.4
            ro1 = r_outer
            ro2 = r_outer - (5 * Z if i % 4 == 0 else 2.5 * Z)
            col_tick = mix(PORTAL_BG, color, sigil_alpha * (0.2 + 0.6 * (i % 2)))
            canvas.create_line(
                cx + ro1 * math.cos(deg), cy + ro1 * math.sin(deg),
                cx + ro2 * math.cos(deg), cy + ro2 * math.sin(deg),
                fill=col_tick, width=w_line
            )

        # 헥사그램 인장 (Hexagram Sigil)
        r_sigil = 58 * Z * awake_prog
        draw_poly_star(cx, cy, r_sigil, a, mix(PORTAL_BG, color, 0.65 * sigil_alpha), w_line)

        # 역회전 내측 기하학 아크
        r_arc = 42 * Z * awake_prog
        for k in range(3):
            start_deg = math.degrees(-a * 1.6 + k * (2 * math.pi / 3))
            canvas.create_arc(
                cx - r_arc, cy - r_arc, cx + r_arc, cy + r_arc,
                start=start_deg, extent=65, style="arc",
                outline=mix(PORTAL_BG, color, 0.8 * sigil_alpha), width=max(1, int(1.8 * Z))
            )

    # 5. 원형 오디오 반응형 스파이크 (Circular Waveform Aura)
    base_wave_r = (24 + 5 * pulse) * Z
    if mode in ("listen", "wake"):
        S["waveform"] = S["waveform"][1:] + [lv]
    else:
        S["waveform"] = S["waveform"][1:] + [0.06 + 0.05 * math.sin(now * 6)]

    wave_n = len(S["waveform"])
    for i, w_val in enumerate(S["waveform"]):
        ang_w = i * (2 * math.pi / wave_n) + a
        h = (w_val * 32.0 + 3.0) * Z
        canvas.create_line(
            cx + base_wave_r * math.cos(ang_w),
            cy + base_wave_r * math.sin(ang_w),
            cx + (base_wave_r + h) * math.cos(ang_w),
            cy + (base_wave_r + h) * math.sin(ang_w),
            fill=mix(PORTAL_BG, color, 0.4 + 0.6 * min(1.0, w_val * 2.5)),
            width=max(1, int(1.6 * Z))
        )

    # 6. 마나 코어 (중심핵 점화 & 글로우)
    core_r = (14 + 10 * lv + 3 * pulse) * Z * awake_prog
    for i in range(4, 0, -1):
        glow_r = core_r + i * 4.5 * Z
        glow_c = mix(PORTAL_BG, color, (0.12 * (5 - i)) * (0.6 + 0.4 * pulse))
        canvas.create_oval(cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r, fill=glow_c, outline="")
    canvas.create_oval(cx - core_r, cy - core_r, cx + core_r, cy + core_r,
                       fill=mix(color, "#ffffff", 0.35 + 0.5 * lv), outline="")
    # 코어 중심 백색 발광점
    c_inner = core_r * 0.45
    canvas.create_oval(cx - c_inner, cy - c_inner, cx + c_inner, cy + c_inner, fill="#ffffff", outline="")

    # 7. 상태 식별 텍스트 (모드 룬 폰트)
    canvas.create_text(
        cx, cy + int(96 * Z), text=MODES[mode][2],
        fill=mix(PORTAL_BG, color, 0.85 * awake_prog), font=(MONO, max(8, int(9.5 * Z)), "bold")
    )

    # 8. 대화/응답 텍스트 패널 (타자기 효과 & 어두운 룬 카드)
    if S["title_text"] or S["body_full"]:
        # 타자기 효과 갱신 (~45 chars/sec)
        if len(S["body_shown"]) < len(S["body_full"]):
            S["type_idx"] = min(len(S["body_full"]), S["type_idx"] + (now - S["type_last"]) * 45)
            S["body_shown"] = S["body_full"][:int(S["type_idx"])]
            S["type_last"] = now

        px1 = int(20 * Z)
        px2 = S["w"] - px1
        py1 = int(216 * Z)
        py2 = S["h"] - int(12 * Z)
        if py2 > py1 + 20:
            draw_rounded_panel(px1, py1, px2, py2, int(8 * Z), PANEL_BG, mix(PORTAL_BG, color, 0.35))
            # 타이틀
            if S["title_text"]:
                canvas.create_text(
                    px1 + int(14 * Z), py1 + int(14 * Z), anchor="w",
                    text=S["title_text"], fill=mix("#ffffff", color, 0.4),
                    font=(FONT, max(9, int(10.5 * Z)), "bold")
                )
            # 본문 텍스트 (타자기 점진 출력)
            body_y = py1 + int(28 * Z) if S["title_text"] else py1 + int(14 * Z)
            canvas.create_text(
                px1 + int(14 * Z), body_y, anchor="nw",
                text=S["body_shown"], fill="#dae6f2",
                width=px2 - px1 - int(28 * Z),
                font=(FONT, max(8, int(9.5 * Z)))
            )


def apply_message(m):
    """자비스 메시지 수신 시 비주얼 상태 갱신."""
    mode = m.get("mode") or S["mode"]
    if mode not in MODES:
        mode = "answer"
    color, speed, _ = MODES[mode]

    # 각성(Wake) 이벤트 발생 시 마법진 재소환
    if not S["visible"] or mode == "wake":
        S["born"] = time.time()
        S["shock_born"] = time.time() + 0.42
        apply_layout()

    S["mode"], S["color"], S["speed"] = mode, color, speed
    S["title_text"] = m.get("title", "")
    new_body = m.get("body", "")

    # 새로운 본문이면 타자기 상태 리셋
    if new_body != S["body_full"]:
        S["body_full"] = new_body
        S["body_shown"] = ""
        S["type_idx"] = 0
        S["type_last"] = time.time()

    relayout_window()

    prev = foreground()
    if not S["visible"]:
        S["alpha"] = 0.0
        set_alpha(0.0)
        no_focus()
        root.deiconify()
        S["visible"] = True

    no_focus()
    root.lift()
    give_back_focus(prev)
    S["fade_to"] = 0.96

    if S["hide_job"]:
        root.after_cancel(S["hide_job"])
        S["hide_job"] = None
    if m.get("seconds"):
        S["hide_job"] = root.after(int(m["seconds"] * 1000), hide)


def tick():
    """메인 루프: 메시지 큐 소비 및 30fps 애니메이션 구동."""
    try:
        while True:
            m = msgs.get_nowait()
            if m is None:
                root.destroy()
                return
            if m.get("cmd") == "hide_now":
                # 스크린샷·클릭 전에 바로 숨김 (다음 메시지가 오면 다시 나타남)
                root.withdraw()
                S["visible"], S["alpha"], S["fade_to"] = False, 0.0, 0.0
            elif set(m) == {"level"}:
                S["target_level"] = max(S["target_level"], float(m["level"]))
            else:
                apply_message(m)
    except queue.Empty:
        pass

    if S["visible"]:
        # 페이드 인 / 아웃 감쇠 보간
        S["alpha"] += (S["fade_to"] - S["alpha"]) * 0.22
        set_alpha(S["alpha"])
        if S["fade_to"] == 0.0 and S["alpha"] < 0.02:
            root.withdraw()
            S["visible"] = False
        else:
            draw()

    root.after(FPS_MS, tick)


# 진입점
apply_layout()
threading.Thread(target=reader, daemon=True).start()
root.after(FPS_MS, tick)
root.mainloop()
