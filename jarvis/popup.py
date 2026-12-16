"""화면 오른쪽 아래에 뜨는 작은 알림 창.

표준입력으로 한 줄씩 {"title": ..., "body": ..., "seconds": n} JSON을 받으면 그 내용으로 바꿔 보여 준다.
seconds 가 0이면 다음 메시지까지 계속, 그 외에는 n초 뒤 숨김. 창을 클릭해도 숨겨진다.
"""
import json
import queue
import sys
import threading
import tkinter as tk

WIDTH = 420
FONT = "Malgun Gothic" if sys.platform == "win32" else "Noto Sans CJK KR"

msgs = queue.Queue()


def reader():
    for raw in sys.stdin.buffer:
        try:
            msgs.put(json.loads(raw.decode("utf-8")))
        except Exception:
            pass
    msgs.put(None)  # 부모(자비스)가 끝나면 같이 종료


root = tk.Tk()
root.withdraw()
root.overrideredirect(True)          # 제목 표시줄 없는 깔끔한 창
root.attributes("-topmost", True)
root.configure(bg="#1f2430")
frame = tk.Frame(root, bg="#1f2430", padx=16, pady=12)
frame.pack(fill="both", expand=True)
title = tk.Label(frame, font=(FONT, 12, "bold"), fg="#8ab4ff", bg="#1f2430", anchor="w")
title.pack(fill="x")
body = tk.Label(frame, font=(FONT, 11), fg="#f1f3f7", bg="#1f2430", justify="left",
                anchor="w", wraplength=WIDTH - 32)
body.pack(fill="x", pady=(6, 0))
hide_job = [None]


def hide(_=None):
    root.withdraw()


for w in (root, frame, title, body):
    w.bind("<Button-1>", hide)


def place():
    root.update_idletasks()
    h = root.winfo_reqheight()
    x = root.winfo_screenwidth() - WIDTH - 24
    y = root.winfo_screenheight() - h - 72   # 작업 표시줄 위
    root.geometry(f"{WIDTH}x{h}+{x}+{y}")


def poll():
    try:
        while True:
            m = msgs.get_nowait()
            if m is None:
                root.destroy()
                return
            title.config(text=m.get("title", ""))
            body.config(text=m.get("body", ""))
            body.pack_forget() if not m.get("body") else body.pack(fill="x", pady=(6, 0))
            place()
            root.deiconify()
            root.lift()
            if hide_job[0]:
                root.after_cancel(hide_job[0])
                hide_job[0] = None
            if m.get("seconds"):
                hide_job[0] = root.after(int(m["seconds"] * 1000), hide)
    except queue.Empty:
        pass
    root.after(100, poll)


threading.Thread(target=reader, daemon=True).start()
root.after(100, poll)
root.mainloop()
