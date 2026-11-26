"""Runs the real Bot loop against a recording in real time, with fake window/keyboard.
The recorded snake obviously ignores our keys, so 'turn fixes' are expected here; the
point is to exercise the whole loop (state machine, timing, key scheduling) end to end.
Run: python -m tests.dryrun_bot <video> [start_frame] [seconds]"""
import queue
import sys
import time

import cv2
import numpy as np

from zuelong_bot import bot as botmod
from zuelong_bot import winapi


def main(path, start=1900, seconds=25.0):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    for _ in range(int(seconds * fps)):
        ok, f = cap.read()
        if not ok:
            break
        frames.append(np.dstack([f, np.full(f.shape[:2], 255, np.uint8)]))
    h, w = frames[0].shape[:2]
    keys = []
    t0 = [None]

    def grab(self, left, top, gw, gh):
        if t0[0] is None:
            t0[0] = time.perf_counter()
        i = min(len(frames) - 1, int((time.perf_counter() - t0[0]) * fps))
        return frames[i][top:top + gh, left:left + gw]

    botmod.Bot._grab = grab
    winapi.find_roblox = lambda: 1
    winapi.client_rect = lambda hwnd: (0, 0, w, h)
    winapi.is_minimized = lambda hwnd: False
    winapi.is_foreground = lambda hwnd: True
    winapi.key_event = lambda d, up: keys.append((round(time.perf_counter() - t0[0], 3), d, up))
    winapi.release_all_keys = lambda: None
    botmod.Humanizer.move_and_click = lambda self, x, y, should_stop=None: True

    q = queue.Queue(maxsize=10000)
    b = botmod.Bot(botmod.BotSettings(target_level=100, games=1, auto_replay=False), q)
    b.start()
    b.join(timeout=seconds + 3)
    b.stop()
    b.join(timeout=2)
    last = None
    while not q.empty():
        s = q.get()
        if s.log:
            print("LOG", s.log)
        last = s
    downs = [k for k in keys if not k[2]]
    print(f"final: status={last.status} level={last.level} games_done={last.games_done}"
          f" tick_ms={last.tick_ms:.0f} fixes={last.corrections}")
    print(f"key presses: {len(downs)}  first few: {downs[:6]}")


if __name__ == "__main__":
    a = sys.argv
    main(a[1], int(a[2]) if len(a) > 2 else 1900, float(a[3]) if len(a) > 3 else 25.0)
