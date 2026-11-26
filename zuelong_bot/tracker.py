"""Keeps an exact model of the snake by combining the known rules with what vision sees.

Each game tick the head enters exactly one new cell. Vision tells us *when* that happened
and *which* cell; the rules tell us the body order, which vision alone cannot.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from .planner import DIRS, N, OPPOSITE, direction_between, idx, rc
from .sim import START_GROWTH, START_HEAD, START_HEADING
from .vision import Cells

START_LEN = START_GROWTH + 1


@dataclass
class TickEvent:
    head: int
    ate: bool
    corrected: bool          # head was not where we expected (input missed / late)
    t: float


@dataclass
class Tracker:
    body: deque = field(default_factory=lambda: deque([START_HEAD]))
    heading: str = START_HEADING
    level: int = 1
    fruit: int | None = None
    ticks: int = 0
    corrections: int = 0
    lost: int = 0
    tick_times: list = field(default_factory=list)
    _occ: Cells | None = None

    # ------------------------------------------------------------------ properties
    @property
    def head(self) -> int:
        return self.body[0]

    @property
    def target_len(self) -> int:
        return START_LEN + self.level - 1

    @property
    def growth(self) -> int:
        return max(0, self.target_len - len(self.body))

    def period(self, default: float = 0.233) -> float:
        """Median seconds per tick over the recent ticks."""
        t = self.tick_times[-12:]
        if len(t) < 3:
            return default
        return float(np.median(np.diff(t)))

    def last_tick(self) -> float:
        return self.tick_times[-1] if self.tick_times else 0.0

    def expected_next(self, heading: str | None = None) -> int | None:
        r, c = rc(self.head)
        dr, dc = DIRS[heading or self.heading]
        nr, nc = r + dr, c + dc
        if 0 <= nr < N and 0 <= nc < N:
            return idx(nr, nc)
        return None

    # ------------------------------------------------------------------ update
    def observe(self, cells: Cells, moved: bool, commanded: str | None = None,
                now: float | None = None) -> TickEvent | None:
        """Feed one frame.
        moved     = vision saw the board jump this frame (one jump == one game tick).
        commanded = direction we told the game to take on this tick (None when unknown,
                    e.g. replaying a video)."""
        now = time.perf_counter() if now is None else now
        prev = self._occ
        self._occ = cells
        seen_fruit = idx(*cells.fruit) if cells.fruit is not None else None
        ev = None
        if moved and prev is not None:
            ev = self._tick(cells, prev, seen_fruit, commanded, now)
        if seen_fruit is not None and seen_fruit not in self.body:
            self.fruit = seen_fruit
        return ev

    def _tick(self, cells: Cells, prev: Cells, seen_fruit: int | None,
              commanded: str | None, now: float) -> TickEvent | None:
        head_r, head_c = rc(self.head)
        neck = self.body[1] if len(self.body) > 1 else None
        want = commanded or self.heading
        fruit_gone = self.fruit is not None and seen_fruit != self.fruit
        best = None
        for name, (dr, dc) in DIRS.items():
            r, c = head_r + dr, head_c + dc
            cell = idx(r, c) if (0 <= r < N and 0 <= c < N) else None
            if cell is None or cell == neck:
                continue
            if cell == self.fruit:
                # the fruit sprite hides the change; the fruit vanishing is the proof
                gain = 1.0 if fruit_gone else float(cells.snake[r, c] - prev.snake[r, c])
            else:
                gain = float(max(cells.nonbg[r, c] - prev.nonbg[r, c],
                                 cells.snake[r, c] - prev.snake[r, c]))
            score = gain + (0.15 if name == want else 0.0)
            if best is None or score > best[0]:
                best = (score, name, cell, gain)
        if best is None or (best[3] < 0.25 and best[1] != want):
            # nothing clearly entered: trust the rules (e.g. the head entering the cell
            # the tail just left, or a move into the wall which ends the game anyway)
            nxt = self.expected_next(want)
            if nxt is None:
                self.lost += 1
                return None
            best = (0.0, want, nxt, 0.0)
        _, name, new_head, _ = best
        corrected = commanded is not None and name != commanded
        if corrected:
            self.corrections += 1
        self.heading = name
        return self._advance(new_head, corrected, now)

    @staticmethod
    def at_start(cells: Cells) -> bool:
        """True when the freshly spawned snake sits on its start cell."""
        r, c = rc(START_HEAD)
        return bool(cells.nonbg[r, c] > 0.5)

    def _advance(self, new_head: int, corrected: bool, now: float) -> TickEvent:
        ate = self.fruit is not None and new_head == self.fruit
        self.body.appendleft(new_head)
        if ate:
            self.level += 1
            self.fruit = None
        while len(self.body) > self.target_len:
            self.body.pop()
        self.ticks += 1
        self.tick_times.append(now)
        if len(self.tick_times) > 64:
            del self.tick_times[:-32]
        return TickEvent(new_head, ate, corrected, now)

    def body_matches(self, cells: Cells) -> float:
        """Fraction of modeled body cells that vision also sees as occupied."""
        if not self.body:
            return 1.0
        hits = sum(1 for b in self.body if cells.occupied[rc(b)])
        return hits / len(self.body)
