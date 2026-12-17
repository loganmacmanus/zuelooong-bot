"""The bot loop: capture -> vision -> tracker -> planner -> humanized key presses."""
from __future__ import annotations

import queue
import random
import threading
import time
from dataclasses import dataclass, field

import mss
import numpy as np

from . import winapi
from .human import Humanizer, HumanProfile
from .planner import Planner, make_cycle
from .tracker import Tracker
from .vision import (RED, YELLOW, Board, board_signature, changed_pixels, find_board,
                     find_play_again, play_again_visible, read_cells)

MOVE_THRESHOLD = 0.004  # fraction of board pixels that must change in one frame = a tick


@dataclass
class BotSettings:
    target_level: int = 100
    games: int = 1                 # games to play this session
    auto_replay: bool = True       # click "Play Again" between games (costs 100 each)
    humanize: bool = True


@dataclass
class Snapshot:
    """What the GUI shows. Sent from the bot thread through a queue."""
    status: str = "Idle"
    detail: str = ""
    running: bool = False
    level: int = 0
    target: int = 100
    games_done: int = 0
    games_total: int = 1
    tick_ms: float = 0.0
    corrections: int = 0
    body: list = field(default_factory=list)
    fruit: int | None = None
    log: str | None = None
    result: dict | None = None


class Bot(threading.Thread):
    def __init__(self, settings: BotSettings, out: queue.Queue):
        super().__init__(daemon=True, name="zuelong-bot")
        self.s = settings
        self.out = out
        self._stop = threading.Event()
        self.rng = random.Random()
        self.human = Humanizer(HumanProfile(enabled=settings.humanize), self.rng)
        self.games_done = 0
        self.snap = Snapshot(running=True, target=settings.target_level,
                             games_total=settings.games)

    # ------------------------------------------------------------------ plumbing
    def stop(self) -> None:
        self._stop.set()

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    def _emit(self, **kw) -> None:
        for k, v in kw.items():
            setattr(self.snap, k, v)
        s = Snapshot(**{**self.snap.__dict__})
        self.snap.log = None
        self.snap.result = None
        try:
            self.out.put_nowait(s)
        except queue.Full:
            pass

    def log(self, msg: str) -> None:
        self._emit(log=time.strftime("%H:%M:%S  ") + msg)

    def _sleep(self, secs: float) -> bool:
        """Interruptible sleep. Returns False if the bot was stopped."""
        return not self._stop.wait(secs)

    # ------------------------------------------------------------------ main
    def run(self) -> None:
        try:
            with mss.mss() as sct:
                self.sct = sct
                self._main()
        except Exception as e:  # noqa: BLE001 - surface any crash in the GUI
            self.log(f"Error: {e!r}")
        finally:
            winapi.release_all_keys()
            self._emit(running=False, status="Stopped", detail="")

    def _grab(self, left: int, top: int, w: int, h: int) -> np.ndarray:
        return np.asarray(self.sct.grab({"left": left, "top": top, "width": w, "height": h}))

    def _window(self):
        hwnd = winapi.find_roblox()
        if not hwnd:
            self._emit(status="Waiting for Roblox", detail="Open Roblox (windowed).")
            return None, None
        if winapi.is_minimized(hwnd):
            self._emit(status="Roblox is minimized", detail="Restore the Roblox window.")
            return hwnd, None
        return hwnd, winapi.client_rect(hwnd)

    def _main(self) -> None:
        self.log(f"Started - target Level {self.s.target_level}, {self.s.games} game(s).")
        while not self.stopping and self.games_done < self.s.games:
            hwnd, rect = self._window()
            if not rect:
                self._sleep(0.5)
                continue
            img = self._grab(*rect)
            found = find_board(img)
            if not found:
                self._emit(status="Waiting for a game",
                           detail="Walk to a Zuelooong machine and press F to play.")
                self._sleep(0.25)
                continue
            board, state = found
            if state == "over":
                if self.s.auto_replay:
                    self._play_again(hwnd, rect, board)
                else:
                    self._emit(status="Game over screen",
                               detail="Press Play Again in Roblox to start the next game.")
                    self._sleep(0.3)
                continue
            # state == playing
            cells = read_cells(img, board)
            occupied = int(cells.occupied.sum())
            if occupied == 0:
                # fresh board, the snake spawns in a moment - poll fast so we see it
                self._emit(status="Game starting", detail="")
                self._sleep(0.01)
                continue
            if not (Tracker.at_start(cells) and occupied == 1):
                self._emit(status="Game already running",
                           detail="The bot takes over at the start of the next game.")
                self._sleep(0.1)
                continue
            self._play_game(hwnd, rect, board)
        if not self.stopping:
            self.log("All games finished.")
            self._emit(status="Done", detail=f"Played {self.games_done} game(s).")

    # ------------------------------------------------------------------ one game
    def _play_game(self, hwnd: int, rect, board_full: Board) -> None:
        # capture only the board (+1 cell margin) for speed
        m = int(board_full.cell)
        left, top = rect[0] + board_full.x - m, rect[1] + board_full.y - m
        size = int(board_full.size) + 2 * m
        board = Board(m, m, board_full.size)

        variant = self.rng.randrange(8)
        planner = Planner(make_cycle(variant), rng=self.rng,
                          wander=self.human.p.wander if self.s.humanize else 0.0)
        tr = Tracker()
        target = self.s.target_level
        self.log(f"Game {self.games_done + 1}: started (route style {variant + 1}/8).")
        self._emit(status="Playing", detail="", level=1, corrections=0)

        prev_sig = None
        prev_capture = time.perf_counter()
        commanded = tr.heading
        pending: list[tuple[float, str, str]] = []  # (time, 'down'|'up', direction)
        finishing = False
        last_emit = 0.0
        paused = False
        lost_since = 0.0
        last_fix_log = 0.0

        # First move: the snake waits ~0.75 s before it starts; decide now.
        first = planner.choose(tr.body, tr.growth, tr.fruit, tr.heading)
        if first != tr.heading:
            t = time.perf_counter() + (self.rng.uniform(0.12, 0.35) if self.s.humanize else 0.02)
            pending = [(t, "down", first), (t + self.human.hold_time(), "up", first)]
            commanded = first

        while not self.stopping:
            now = time.perf_counter()
            # due key events
            while pending and pending[0][0] <= now:
                _, kind, d = pending.pop(0)
                if kind == "up" or winapi.is_foreground(hwnd):
                    winapi.key_event(d, up=(kind == "up"))
            if not winapi.is_foreground(hwnd):
                if not paused:
                    paused = True
                    winapi.release_all_keys()
                    self._emit(status="Paused - Roblox not focused",
                               detail="Click the Roblox window. The snake keeps moving!")
            elif paused:
                paused = False
                self._emit(status="Playing", detail="")

            img = self._grab(left, top, size, size)
            t_cap = time.perf_counter()
            state = _border_state(img, board)
            if state == "over":
                break
            if state is None:
                # board covered or closed (menu, chat, window moved...)
                lost_since = lost_since or t_cap
                if t_cap - lost_since > 2.0:
                    self.log("Lost sight of the board - stopping this game.")
                    break
                time.sleep(0.005)
                continue
            lost_since = 0.0
            sig = board_signature(img, board)
            moved = prev_sig is not None and changed_pixels(sig, prev_sig) > MOVE_THRESHOLD
            prev_sig = sig
            cells = read_cells(img, board)
            ev = tr.observe(cells, moved, commanded, now=t_cap)
            if ev:
                if ev.corrected and t_cap - last_fix_log > 3.0:
                    last_fix_log = t_cap
                    self.log(f"Turn not taken at Level {tr.level} - adjusting "
                             f"({tr.corrections} so far).")
                if tr.level >= target and not finishing:
                    finishing = True
                    self.log(f"Reached Level {tr.level}! Letting the run end.")
                    self._emit(status="Target reached", detail="Letting the snake finish.")
                if not finishing:
                    nxt = planner.choose(tr.body, tr.growth, tr.fruit, tr.heading)
                    period = tr.period()
                    latency = (t_cap - prev_capture) / 2 + 0.012
                    t_press = ev.t + self.human.press_offset(period, latency)
                    if nxt != tr.heading or self.human.idle_tap():
                        for _, kind, d in pending:  # never leave a key stuck down
                            if kind == "up":
                                winapi.key_event(d, up=True)
                        pending = [(t_press, "down", nxt),
                                   (t_press + self.human.hold_time(), "up", nxt)]
                    commanded = nxt
                else:
                    commanded = tr.heading
            prev_capture = t_cap

            if now - last_emit > 0.1:
                last_emit = now
                self._emit(level=tr.level, tick_ms=tr.period() * 1000,
                           corrections=tr.corrections, body=list(tr.body), fruit=tr.fruit)
            # small yield; ticks are >= ~100 ms apart and one frame is enough to see them
            time.sleep(0.002)

        winapi.release_all_keys()
        if self.stopping:
            return
        self.games_done += 1
        ok = tr.level >= target
        self.log(f"Game {self.games_done} over at Level {tr.level}"
                 f" ({'target reached' if ok else 'missed target'}).")
        self._emit(games_done=self.games_done, level=tr.level,
                   result={"level": tr.level, "target": target, "ok": ok,
                           "corrections": tr.corrections, "time": time.time()})

    # ------------------------------------------------------------------ replay
    def _play_again(self, hwnd: int, rect, board: Board) -> bool:
        if self.games_done >= self.s.games:
            return False
        img = self._grab(*rect)
        if not play_again_visible(img, board):
            self._emit(status="Game over screen", detail="Waiting for the Play Again button.")
            self._sleep(0.3)
            return False
        wait = self.human.pause_between_games() if self.games_done else 0.6
        self._emit(status="Next game soon", detail=f"Play Again in {wait:.0f}s...")
        if not self._sleep(wait):
            return False
        if not winapi.is_foreground(hwnd):
            self._emit(status="Paused - Roblox not focused", detail="Click the Roblox window.")
            return False
        img = self._grab(*rect)
        found = find_board(img)
        pos = find_play_again(img, found[0]) if found and found[1] == "over" else None
        if pos is None:
            return False
        x, y = pos
        self.log("Clicking Play Again (100 Loomicoins).")
        self.human.move_and_click(rect[0] + x, rect[1] + y, should_stop=lambda: self.stopping)
        # wait for the new board
        for _ in range(40):
            if not self._sleep(0.1):
                return False
            f = find_board(self._grab(*rect))
            if f and f[1] == "playing":
                return True
        return False


def _border_state(img: np.ndarray, b: Board) -> str | None:
    """Fast check of the border colour just outside the board's top and left edges."""
    ys = [b.y - 4, b.y - 4, int(b.y + b.size / 2)]
    xs = [int(b.x + b.size / 3), int(b.x + 2 * b.size / 3), b.x - 4]
    px = np.array([img[y, x, :3] for y, x in zip(ys, xs)]).astype(int)
    if (np.abs(px - RED).max(-1) <= 35).sum() >= 2:
        return "over"
    if (np.abs(px - YELLOW).max(-1) <= 35).sum() >= 2:
        return "playing"
    return None
