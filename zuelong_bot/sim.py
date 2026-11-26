"""Offline simulator of Zuelooong, used to prove the planner reaches Level 250.

Rules measured from gameplay footage:
  * 16x16 board, snake starts with its head at row 3, column 0 heading right, the other
    6 segments still off-board to the left (length 7 at Level 1).
  * Each Powerfruit = +1 level and +1 segment. Level 250 -> length 256 = full board.
"""
from __future__ import annotations

import random
from collections import deque

from .planner import CELLS, DIRS, N, OPPOSITE, Planner, idx, make_cycle, rc

START_HEAD = idx(3, 0)
START_HEADING = "right"
START_GROWTH = 6  # off-board segments that slide in behind the head


class Game:
    def __init__(self, rng: random.Random, grow_delay: bool = True):
        self.rng = rng
        self.grow_delay = grow_delay
        self._pre_grown = False
        self.body: deque[int] = deque([START_HEAD])
        self.growth = START_GROWTH
        self.heading = START_HEADING
        self.level = 1
        self.alive = True
        self.won = False
        self.moves = 0
        self.fruit = self._spawn()

    def _spawn(self) -> int | None:
        occupied = set(self.body)
        free = [c for c in range(CELLS) if c not in occupied]
        return self.rng.choice(free) if free else None

    def step(self, move: str) -> None:
        if move == OPPOSITE[self.heading]:
            move = self.heading  # reversing is ignored by the game
        self.heading = move
        r, c = rc(self.body[0])
        dr, dc = DIRS[move]
        nr, nc = r + dr, c + dc
        self.moves += 1
        if not (0 <= nr < N and 0 <= nc < N):
            self.alive = False
            return
        new = idx(nr, nc)
        if not self.grow_delay and new == self.fruit:
            self.growth += 1  # variant: tail freezes on the eating tick itself
            self._pre_grown = True
        if self.growth > 0:
            self.growth -= 1
        else:
            self.body.pop()
        if new in self.body:
            self.alive = False
            return
        self.body.appendleft(new)
        if new == self.fruit:
            self.level += 1
            if not self._pre_grown:
                self.growth += 1
            self._pre_grown = False
            if self.level >= 250:
                self.won = True
                return
            self.fruit = self._spawn()


def play(seed: int, target_level: int = 250, wander: float = 0.0,
         variant: int | None = None, grow_delay: bool = True,
         drop_rate: float = 0.0) -> Game:
    """drop_rate = chance that the game ignores one of our key presses (stress test)."""
    rng = random.Random(seed)
    cycle_variant = rng.randrange(8) if variant is None else variant
    planner = Planner(make_cycle(cycle_variant), rng=random.Random(seed + 1), wander=wander)
    drops = random.Random(seed + 2)
    g = Game(rng, grow_delay=grow_delay)
    while g.alive and not g.won and g.level < target_level and g.moves < 200_000:
        move = planner.choose(g.body, g.growth, g.fruit, g.heading)
        if drop_rate and move != g.heading and drops.random() < drop_rate:
            # only drops that are survivable at all (not straight into a wall / body):
            # this tests the recovery logic, not bad luck
            r, c = rc(g.body[0])
            dr, dc = DIRS[g.heading]
            if 0 <= r + dr < N and 0 <= c + dc < N and idx(r + dr, c + dc) not in g.body:
                move = g.heading
        g.step(move)
    return g
