"""Desktop window for the Zuelooong bot (tkinter, ships with Python)."""
from __future__ import annotations

import os
import queue
import sys
import time
import tkinter as tk
from tkinter import font as tkfont

from . import __version__, config, winapi
from .bot import Bot, BotSettings, Snapshot
from .planner import N, rc

BG = "#13151b"
PANEL = "#1c1f28"
PANEL2 = "#232733"
LINE = "#2c3140"
TEXT = "#e9eaf0"
MUTED = "#8a90a2"
GOLD = "#f2c84b"
GOLD_DARK = "#c99a1c"
BLUE = "#55b4ff"
GREEN = "#43c463"
RED = "#ef5a4f"

TARGETS = [
    (100, "Saddle", "Unlocks the Zuelong Saddle L"),
    (110, "Safe +10", "100 with a margin"),
    (200, "Expert", "Big Tix payout"),
    (250, "Max", "Fills the whole board"),
]
# median simulated moves per target, ~0.15 s per move on average
EST_MIN = {100: 8, 110: 9, 200: 20, 250: 22}


def resource(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(base, "assets", name)


class PillButton(tk.Canvas):
    """Rounded, colour-controlled button (tk buttons can't be styled on Windows)."""

    def __init__(self, master, text, command, w=120, h=40, fill=PANEL2, fg=TEXT,
                 hover=None, font=None, radius=12):
        super().__init__(master, width=w, height=h, bg=master["bg"], highlightthickness=0,
                         cursor="hand2")
        self.command, self.w, self.h, self.r = command, w, h, radius
        self.fill, self.fg, self.hover = fill, fg, hover or fill
        self.font = font
        self.text = text
        self.sub = None
        self._draw(self.fill)
        self.bind("<Enter>", lambda e: self._draw(self.hover))
        self.bind("<Leave>", lambda e: self._draw(self.fill))
        self.bind("<Button-1>", lambda e: self.command())

    def configure_look(self, text=None, fill=None, fg=None, hover=None, sub=None):
        if text is not None:
            self.text = text
        if fill is not None:
            self.fill = fill
        if fg is not None:
            self.fg = fg
        if hover is not None:
            self.hover = hover
        self.sub = sub
        self._draw(self.fill)

    def _draw(self, color):
        self.delete("all")
        w, h, r = self.w, self.h, self.r
        pts = [r, 0, w - r, 0, w, 0, w, r, w, h - r, w, h, w - r, h, r, h, 0, h, 0, h - r,
               0, r, 0, 0]
        self.create_polygon(pts, smooth=True, fill=color, outline="")
        if self.sub:
            self.create_text(w / 2, h / 2 - 8, text=self.text, fill=self.fg, font=self.font)
            self.create_text(w / 2, h / 2 + 12, text=self.sub, fill=self.fg,
                             font=("Segoe UI", 8))
        else:
            self.create_text(w / 2, h / 2, text=self.text, fill=self.fg, font=self.font)


class App:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Zuelooong Bot")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        try:
            self.root.iconbitmap(resource("icon.ico"))
        except tk.TclError:
            pass

        self.f_title = tkfont.Font(family="Segoe UI Semibold", size=17)
        self.f_h = tkfont.Font(family="Segoe UI Semibold", size=10)
        self.f_body = tkfont.Font(family="Segoe UI", size=10)
        self.f_small = tkfont.Font(family="Segoe UI", size=9)
        self.f_big = tkfont.Font(family="Segoe UI Semibold", size=30)
        self.f_btn = tkfont.Font(family="Segoe UI Semibold", size=12)

        s = config.load_settings()
        self.target = tk.IntVar(value=s["target_level"])
        self.games = tk.IntVar(value=s["games"])
        self.auto = tk.BooleanVar(value=s["auto_replay"])
        self.human = tk.BooleanVar(value=s["humanize"])

        self.q: queue.Queue = queue.Queue(maxsize=200)
        self.bot: Bot | None = None
        self.snap = Snapshot()
        self._f8_was_down = False
        self.history = config.load_history()

        self._build()
        self._select_target(self.target.get())
        self._refresh_history()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(40, self._tick)

    # ------------------------------------------------------------------ layout
    def _card(self, parent, title=None):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        if title:
            tk.Label(f, text=title.upper(), bg=PANEL, fg=MUTED, font=self.f_small,
                     anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        return f

    def _build(self) -> None:
        r = self.root
        head = tk.Frame(r, bg=BG)
        head.pack(fill="x", padx=18, pady=(16, 8))
        tk.Label(head, text="Zuelooong Bot", bg=BG, fg=GOLD, font=self.f_title).pack(side="left")
        tk.Label(head, text=f"  v{__version__} - Atlanthian Arcade", bg=BG, fg=MUTED,
                 font=self.f_small).pack(side="left", pady=(8, 0))
        self.pill = tk.Label(head, text="  Idle  ", bg=PANEL2, fg=MUTED, font=self.f_h,
                             padx=10, pady=3)
        self.pill.pack(side="right")

        body = tk.Frame(r, bg=BG)
        body.pack(fill="both", padx=18)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="y")
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", padx=(14, 0))

        # --- goal
        goal = self._card(left, "Goal level")
        goal.pack(fill="x")
        row = tk.Frame(goal, bg=PANEL)
        row.pack(padx=12, pady=(4, 4))
        self.target_btns = {}
        for lvl, tag, _ in TARGETS:
            b = PillButton(row, str(lvl), lambda v=lvl: self._select_target(v), w=78, h=52,
                           font=self.f_btn)
            b.pack(side="left", padx=3)
            self.target_btns[lvl] = (b, tag)
        self.goal_note = tk.Label(goal, text="", bg=PANEL, fg=MUTED, font=self.f_small,
                                  anchor="w", justify="left")
        self.goal_note.pack(fill="x", padx=14, pady=(0, 12))

        # --- options
        opt = self._card(left, "Session")
        opt.pack(fill="x", pady=(10, 0))
        g = tk.Frame(opt, bg=PANEL)
        g.pack(fill="x", padx=14, pady=(4, 2))
        tk.Label(g, text="Games to play", bg=PANEL, fg=TEXT, font=self.f_body).pack(side="left")
        spin = tk.Spinbox(g, from_=1, to=99, width=4, textvariable=self.games,
                          bg=PANEL2, fg=TEXT, buttonbackground=PANEL2, relief="flat",
                          insertbackground=TEXT, font=self.f_body, justify="center")
        spin.pack(side="right")
        self._check(opt, self.auto, "Auto click Play Again", "Each game costs 100 Loomicoins")
        self._check(opt, self.human, "Play like a human",
                    "Natural reaction times, key holds, mouse curves, breaks")
        tk.Frame(opt, bg=PANEL, height=8).pack()

        # --- start
        self.start_btn = PillButton(left, "Start   (F8)", self._toggle, w=344, h=54,
                                    fill=GOLD, fg="#1a1400", hover="#ffd866", font=self.f_btn,
                                    radius=16)
        self.start_btn.pack(pady=(12, 0))

        # --- how to
        how = self._card(left, "How to use")
        how.pack(fill="x", pady=(12, 0))
        steps = ("1.  Open Roblox in a window and go to the Zuelooong machines.\n"
                 "2.  Press Start (or F8) here.\n"
                 "3.  Press F at a machine to play. The bot takes over\n"
                 "     when the board appears. Keep Roblox focused.\n"
                 "4.  F8 stops instantly at any time.")
        tk.Label(how, text=steps, bg=PANEL, fg=TEXT, font=self.f_small, justify="left",
                 anchor="w").pack(fill="x", padx=14, pady=(2, 12))

        # --- live view
        live = self._card(right, "Live view")
        live.pack(fill="x")
        top = tk.Frame(live, bg=PANEL)
        top.pack(padx=14, pady=(4, 12))
        self.cell = 13
        size = self.cell * N
        self.canvas = tk.Canvas(top, width=size, height=size, bg="#2b2f24",
                                highlightthickness=2, highlightbackground=GOLD_DARK)
        self.canvas.pack(side="left")
        stats = tk.Frame(top, bg=PANEL)
        stats.pack(side="left", padx=(16, 0), fill="y")
        tk.Label(stats, text="LEVEL", bg=PANEL, fg=MUTED, font=self.f_small).pack(anchor="w")
        self.lvl_lbl = tk.Label(stats, text="-", bg=PANEL, fg=TEXT, font=self.f_big)
        self.lvl_lbl.pack(anchor="w")
        self.prog = tk.Canvas(stats, width=130, height=8, bg=PANEL2, highlightthickness=0)
        self.prog.pack(anchor="w", pady=(0, 10))
        self.stat_lbls = {}
        for key, label in (("speed", "Speed"), ("games", "Games"), ("fixes", "Turn fixes")):
            fr = tk.Frame(stats, bg=PANEL)
            fr.pack(anchor="w", fill="x", pady=1)
            tk.Label(fr, text=label, bg=PANEL, fg=MUTED, font=self.f_small, width=9,
                     anchor="w").pack(side="left")
            v = tk.Label(fr, text="-", bg=PANEL, fg=TEXT, font=self.f_small, anchor="w")
            v.pack(side="left")
            self.stat_lbls[key] = v
        self.detail = tk.Label(live, text="Press Start when you're at the arcade.", bg=PANEL,
                               fg=MUTED, font=self.f_small, anchor="w", justify="left",
                               wraplength=330)
        self.detail.pack(fill="x", padx=14, pady=(0, 12))

        # --- history
        hist = self._card(right, "Your record")
        hist.pack(fill="x", pady=(10, 0))
        self.hist_lbl = tk.Label(hist, text="", bg=PANEL, fg=TEXT, font=self.f_body,
                                 justify="left", anchor="w")
        self.hist_lbl.pack(fill="x", padx=14, pady=(2, 12))

        # --- log
        logc = self._card(right, "Activity")
        logc.pack(fill="both", pady=(10, 0))
        self.log = tk.Text(logc, height=7, width=46, bg=PANEL, fg=TEXT, relief="flat",
                           font=("Consolas", 9), wrap="word", state="disabled",
                           highlightthickness=0)
        self.log.pack(fill="both", padx=12, pady=(2, 12))

        tk.Label(r, text="F8 = start / stop from anywhere   -   use at your own risk "
                         "(Roblox rules forbid automation)",
                 bg=BG, fg=MUTED, font=self.f_small).pack(pady=(10, 12))
        self._draw_board([], None)

    def _check(self, parent, var, text, sub):
        f = tk.Frame(parent, bg=PANEL)
        f.pack(fill="x", padx=10, pady=(6, 0))
        cb = tk.Checkbutton(f, variable=var, bg=PANEL, activebackground=PANEL,
                            selectcolor=PANEL2, fg=TEXT, activeforeground=TEXT,
                            text=text, font=self.f_body, anchor="w", cursor="hand2",
                            command=self._save)
        cb.pack(fill="x")
        tk.Label(f, text=sub, bg=PANEL, fg=MUTED, font=self.f_small, anchor="w").pack(
            fill="x", padx=(26, 0))

    # ------------------------------------------------------------------ actions
    def _select_target(self, lvl: int) -> None:
        self.target.set(lvl)
        for v, (b, tag) in self.target_btns.items():
            on = v == lvl
            b.configure_look(fill=GOLD if on else PANEL2, fg="#1a1400" if on else TEXT,
                             hover="#ffd866" if on else LINE, sub=tag)
        note = next(n for v, _, n in TARGETS if v == lvl)
        self.goal_note.configure(text=f"{note}  -  about {EST_MIN[lvl]} min per game")
        self._save()

    def _save(self) -> None:
        try:
            games = max(1, min(99, int(self.games.get())))
        except (tk.TclError, ValueError):
            games = 1
        config.save_settings({"target_level": self.target.get(), "games": games,
                              "auto_replay": self.auto.get(), "humanize": self.human.get()})

    def _toggle(self) -> None:
        if self.bot and self.bot.is_alive():
            self.bot.stop()
            self._add_log(time.strftime("%H:%M:%S  ") + "Stopping...")
            return
        self._save()
        s = config.load_settings()
        self.bot = Bot(BotSettings(s["target_level"], s["games"], s["auto_replay"],
                                   s["humanize"]), self.q)
        self.bot.start()
        self.start_btn.configure_look(text="Stop   (F8)", fill=RED, fg="white", hover="#ff7a70")

    def _on_close(self) -> None:
        if self.bot and self.bot.is_alive():
            self.bot.stop()
            self.bot.join(timeout=1.5)
        winapi.release_all_keys()
        self.root.destroy()

    # ------------------------------------------------------------------ updates
    def _tick(self) -> None:
        down = winapi.key_down_now(winapi.VK_F8)
        if down and not self._f8_was_down:
            self._toggle()
        self._f8_was_down = down

        latest = None
        while True:
            try:
                s = self.q.get_nowait()
            except queue.Empty:
                break
            if s.log:
                self._add_log(s.log)
            if s.result:
                self.history = config.add_history(s.result)
                self._refresh_history()
            latest = s
        if latest:
            self._render(latest)
        if self.bot and not self.bot.is_alive() and self.start_btn.fill == RED:
            self.start_btn.configure_look(text="Start   (F8)", fill=GOLD, fg="#1a1400",
                                          hover="#ffd866")
        self.root.after(40, self._tick)

    def _render(self, s: Snapshot) -> None:
        color = {"Playing": GREEN, "Target reached": GOLD, "Done": GOLD}.get(s.status, BLUE)
        if not s.running:
            color = MUTED
        if s.status.startswith("Paused") or s.status.startswith("Waiting for Roblox"):
            color = RED
        self.pill.configure(text=f"  {s.status}  ", fg=color)
        if s.detail or not s.running:
            self.detail.configure(text=s.detail or "Press Start when you're at the arcade.")
        self.lvl_lbl.configure(text=str(s.level) if s.level else "-",
                               fg=GOLD if s.level >= s.target else TEXT)
        self.stat_lbls["speed"].configure(text=f"{s.tick_ms:.0f} ms / move" if s.tick_ms else "-")
        self.stat_lbls["games"].configure(text=f"{s.games_done} / {s.games_total}")
        self.stat_lbls["fixes"].configure(text=str(s.corrections))
        self.prog.delete("all")
        frac = min(1.0, s.level / max(1, s.target)) if s.level else 0
        self.prog.create_rectangle(0, 0, 130 * frac, 8, fill=GOLD, outline="")
        self._draw_board(s.body, s.fruit)

    def _draw_board(self, body, fruit) -> None:
        c, cv = self.cell, self.canvas
        cv.delete("all")
        for i in range(1, N):
            cv.create_line(i * c, 0, i * c, N * c, fill="#353a2c")
            cv.create_line(0, i * c, N * c, i * c, fill="#353a2c")
        if fruit is not None:
            r, k = rc(fruit)
            cv.create_oval(k * c + 2, r * c + 2, k * c + c - 2, r * c + c - 2, fill=BLUE,
                           outline="")
        for i, cell in enumerate(body):
            r, k = rc(cell)
            col = "#ffffff" if i == 0 else (GOLD if i % 2 else "#e3b53c")
            cv.create_rectangle(k * c + 1, r * c + 1, k * c + c - 1, r * c + c - 1, fill=col,
                                outline="")

    def _refresh_history(self) -> None:
        h = self.history
        if not h:
            self.hist_lbl.configure(text="No games yet.")
            return
        best = max(e.get("level", 0) for e in h)
        hits = sum(1 for e in h if e.get("ok"))
        saddle = "unlocked" if best >= 100 else f"need {100 - best} more levels"
        self.hist_lbl.configure(
            text=f"Best level: {best}     Games: {len(h)}     Targets hit: {hits}\n"
                 f"Zuelong Saddle: {saddle}")

    def _add_log(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    App().run()
