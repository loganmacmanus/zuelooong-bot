"""Checks the bot's per-frame code against frames of a real recording.
Run: python -m tests.test_video_frames <video>   (needs opencv-python, dev only)"""
import sys

import cv2
import numpy as np

from zuelong_bot.bot import _border_state
from zuelong_bot.vision import Board, find_board, find_play_again


def frame(cap, i):
    cap.set(cv2.CAP_PROP_POS_FRAMES, i)
    ok, f = cap.read()
    assert ok
    return np.dstack([f, np.full(f.shape[:2], 255, np.uint8)])  # BGRA like mss


def main(path):
    cap = cv2.VideoCapture(path)
    fails = 0
    for i, want_state, want_btn in [(2100, "playing", False), (3250, "playing", False),
                                    (3275, "over", True), (1010, "over", True),
                                    (360, None, False)]:
        img = frame(cap, i)
        found = find_board(img)
        state = found[1] if found else None
        btn = find_play_again(img, found[0]) if found else None
        crop_state = None
        if found:
            b = found[0]
            m = int(b.cell)
            crop = img[b.y - m:int(b.y + b.size) + m, b.x - m:int(b.x + b.size) + m]
            crop_state = _border_state(crop, Board(m, m, b.size))
        ok = state == want_state and (btn is not None) == want_btn and crop_state == want_state
        fails += not ok
        print(f"frame {i}: state={state} crop_state={crop_state} play_again={btn}"
              f" -> {'OK' if ok else 'FAIL'}")
    print("all passed" if not fails else f"{fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
