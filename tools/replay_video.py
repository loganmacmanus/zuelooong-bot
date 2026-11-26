"""Developer tool: run vision + tracker over a gameplay recording and report accuracy.

Usage: python -m tools.replay_video <video> [--verbose]
Needs opencv-python (dev only; the app itself does not use it).
"""
import sys

import cv2

from zuelong_bot.planner import rc
from zuelong_bot.tracker import Tracker
from zuelong_bot.vision import (board_signature, changed_pixels, find_board,
                                play_again_visible, read_cells)


def main(path: str, verbose: bool = False, scale: float = 1.0) -> None:
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 60
    i = 0
    tr: Tracker | None = None
    game = 0
    state_prev = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if scale != 1.0:  # simulate a smaller Roblox window
            frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        t = i / fps
        found = find_board(frame)
        state = found[1] if found else None
        if state == "playing" and state_prev != "playing":
            game += 1
            tr = None
            sig_prev = None
            print(f"\n=== game {game} board appears at frame {i} board={found[0]}")
        if state == "playing" and tr is None:
            cells = read_cells(frame, found[0])
            if Tracker.at_start(cells):
                tr = Tracker()
                print(f"  snake spawned, tracking from frame {i}")
        if state == "playing" and tr is not None:
            cells = read_cells(frame, found[0])
            sig = board_signature(frame, found[0])
            moved = sig_prev is not None and changed_pixels(sig, sig_prev) > 0.004
            sig_prev = sig
            ev = tr.observe(cells, moved, None, now=t)
            if ev:
                match = tr.body_matches(cells)
                # vision should see the whole modeled body (allow the still-sliding tail)
                if verbose or match < 0.85 or ev.ate:
                    print(f"  f{i:5d} tick {tr.ticks:3d} head={rc(ev.head)} {tr.heading:5s}"
                          f" lvl={tr.level} len={len(tr.body)} fruit={tr.fruit and rc(tr.fruit)}"
                          f" ate={ev.ate} body_seen={match:.2f}")
        if state == "over" and state_prev == "playing" and tr is not None:
            b = found[0]
            print(f"  game over at frame {i}: ticks={tr.ticks} level={tr.level}"
                  f" period={tr.period():.3f}s play_again={play_again_visible(frame, b)}")
        if state == "over" and i % 30 == 0 and verbose:
            print("   over; play again visible:", play_again_visible(frame, found[0]))
        state_prev = state
        i += 1


if __name__ == "__main__":
    sc = next((float(a.split("=")[1]) for a in sys.argv if a.startswith("--scale=")), 1.0)
    main(sys.argv[1], "--verbose" in sys.argv, sc)
