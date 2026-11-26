"""Reads the Zuelooong board from a screenshot (numpy BGR/BGRA array).

Colors were sampled from real gameplay (BGR):
  border while playing  (73, 213, 237)  yellow
  border after game over (40, 44, 217)  red
  empty cell            (53, 64, 65)   / (54, 54, 65) after game over
  Play Again button     (148, 101, 47) blue circle left of the board
The board is a 16x16 grid inside the border.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

N = 16
YELLOW = np.array([73, 213, 237])
RED = np.array([40, 44, 217])
BG = np.array([53, 64, 65])
BTN_BLUE = np.array([148, 101, 47])

# Play Again button center relative to the board's inner top-left, in board widths.
PLAY_AGAIN_REL = (-0.202, 0.436)
QUIT_REL = (-0.202, 0.255)

# Sampling grid inside each cell (fractions of a cell). Central area avoids grid lines
# and most of the sprite overhang from neighbouring cells.
_S = np.linspace(0.32, 0.68, 7)


@dataclass
class Board:
    x: int  # inner left (px, in the image)
    y: int  # inner top
    size: float  # inner width == height (px)

    @property
    def cell(self) -> float:
        return self.size / N

    def cell_center(self, r: int, c: int) -> tuple[int, int]:
        return int(self.x + (c + 0.5) * self.cell), int(self.y + (r + 0.5) * self.cell)

    def rel_point(self, rel: tuple[float, float]) -> tuple[int, int]:
        return int(self.x + rel[0] * self.size), int(self.y + rel[1] * self.size)


def _near(img: np.ndarray, color: np.ndarray, tol: int) -> np.ndarray:
    return (np.abs(img[..., :3].astype(np.int16) - color).max(axis=-1) <= tol)


def _edge_runs(profile: np.ndarray, thresh: float) -> list[tuple[int, int]]:
    idxs = np.nonzero(profile >= thresh)[0]
    runs: list[tuple[int, int]] = []
    for i in idxs:
        if runs and i == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], i)
        else:
            runs.append((i, i))
    return runs


def find_board(img: np.ndarray) -> tuple[Board, str] | None:
    """Locate the board border. Returns (board, 'playing'|'over') or None."""
    small = img[::2, ::2]
    for state, color in (("playing", YELLOW), ("over", RED)):
        m = _near(small, color, 28)
        if m.sum() < 200:
            continue
        cols = m.sum(axis=0)
        rows = m.sum(axis=1)
        cruns = _edge_runs(cols, cols.max() * 0.6)
        rruns = _edge_runs(rows, rows.max() * 0.6)
        if len(cruns) < 2 or len(rruns) < 2:
            continue
        left, right = cruns[0], cruns[-1]
        top, bottom = rruns[0], rruns[-1]
        x0, x1 = (left[1] + 1) * 2, right[0] * 2 - 2
        y0, y1 = (top[1] + 1) * 2, bottom[0] * 2 - 2
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if w < 160 or h < 160 or abs(w - h) > max(8, 0.03 * w):
            continue
        # refine the inner edge at full resolution (2px precision from the half image)
        b = Board(x0, y0, (w + h) / 2)
        return _refine(img, b, color), state
    return None


def _refine(img: np.ndarray, b: Board, color: np.ndarray) -> Board:
    cy, cx = int(b.y + b.size / 2), int(b.x + b.size / 2)

    def scan(y, x, dy, dx):
        # walk outward from inside until we hit the border color
        for k in range(0, 12):
            yy, xx = y + dy * k, x + dx * k
            if 0 <= yy < img.shape[0] and 0 <= xx < img.shape[1]:
                if np.abs(img[yy, xx, :3].astype(int) - color).max() <= 28:
                    return k
        return 0

    # scan() returns the distance to the first border pixel; the inner edge is one before
    left = b.x + 4 - scan(cy, b.x + 4, 0, -1) + 1
    top = b.y + 4 - scan(b.y + 4, cx, -1, 0) + 1
    right = int(b.x + b.size) - 5 + scan(cy, int(b.x + b.size) - 5, 0, 1)
    bottom = int(b.y + b.size) - 5 + scan(int(b.y + b.size) - 5, cx, 1, 0)
    size = ((right - left) + (bottom - top)) / 2
    return Board(int(left), int(top), size)


@dataclass
class Cells:
    occupied: np.ndarray  # (16,16) bool
    fruit: tuple[int, int] | None
    nonbg: np.ndarray     # (16,16) fraction of non-background pixels
    blue: np.ndarray      # (16,16) fraction of Powerfruit-blue pixels
    snake: np.ndarray     # (16,16) fraction of non-background, non-fruit pixels


def read_cells(img: np.ndarray, b: Board) -> Cells:
    c = b.cell
    ys = (b.y + (np.arange(N)[:, None] + _S[None, :]) * c).astype(int).ravel()  # 16*7
    xs = (b.x + (np.arange(N)[:, None] + _S[None, :]) * c).astype(int).ravel()
    s = img[ys][:, xs, :3].astype(np.int16)  # (112,112,3)
    s = s.reshape(N, 7, N, 7, 3).transpose(0, 2, 1, 3, 4).reshape(N, N, 49, 3)
    bch, gch, rch = s[..., 0], s[..., 1], s[..., 2]
    diff = np.abs(s - BG).sum(-1)
    nonbg_px = diff > 60
    blue_px = (bch > rch + 25) & (bch > 95) & nonbg_px
    nonbg = nonbg_px.mean(-1)
    blue = blue_px.mean(-1)
    # the fruit sprite also has a green leaf / dark outline: within the fruit cell only
    # the dominant hue tells us whether the head is on top of it
    fruit = None
    if blue.max() > 0.12:
        r, cc = np.unravel_index(int(blue.argmax()), blue.shape)
        fruit = (int(r), int(cc))
    yellowish = (rch > 110) & (gch > 90) & (rch > bch + 40)
    whiteish = (rch > 170) & (gch > 170) & (bch > 150)
    snake = ((yellowish | whiteish) & nonbg_px).mean(-1)
    occupied = nonbg > 0.35
    if fruit is not None:
        occupied[fruit] = snake[fruit] > 0.35
    return Cells(occupied, fruit, nonbg, blue, snake)


def board_signature(img: np.ndarray, b: Board) -> np.ndarray:
    """Coarse copy of the board used to detect the instant the snake moves.
    In footage every move changes the board in a single frame and nothing else animates."""
    step = max(2, int(b.size / 230))
    y1, x1 = int(b.y + b.size), int(b.x + b.size)
    return img[b.y:y1:step, b.x:x1:step, :3].astype(np.int16)


def changed_pixels(a: np.ndarray, b: np.ndarray) -> float:
    if a.shape != b.shape:
        return 1.0
    return float((np.abs(a - b).max(-1) > 40).mean())


def find_play_again(img: np.ndarray, b: Board) -> tuple[int, int] | None:
    """Center of the blue Play Again button (left of the board), or None."""
    x0 = max(0, int(b.x - 0.5 * b.size))
    x1 = max(0, b.x - 2)
    y0, y1 = max(0, b.y), min(img.shape[0], int(b.y + 0.8 * b.size))
    if x1 <= x0 or y1 <= y0:
        return None
    region = img[y0:y1:2, x0:x1:2, :3].astype(np.int16)
    m = np.abs(region - BTN_BLUE).max(-1) <= 35
    need = max(20, int((b.size * 0.05) ** 2 / 4 * 0.5))  # about half a button's area
    if m.sum() < need:
        return None
    ys, xs = np.nonzero(m)
    return int(x0 + np.median(xs) * 2), int(y0 + np.median(ys) * 2)


def play_again_visible(img: np.ndarray, b: Board) -> bool:
    return find_play_again(img, b) is not None
