"""Path planning for Zuelooong (16x16 Snake).

Strategy: a Hamiltonian cycle (visits every cell once and loops) guarantees the snake
can never trap itself, so it can always fill the board (Level 250 = 256 cells).
While the snake is short we take *safe shortcuts* along the cycle toward the fruit.

Safety invariant (proved in comments below):
  Walking the cycle forward from the tail you meet every body cell before the head,
  i.e. body cells are monotone along the cycle. Then every cell strictly between the
  head and the tail (going forward) is free, so moving the head anywhere into that
  window is collision free and keeps the invariant.
"""
from __future__ import annotations

import random
from collections import deque  # noqa: F401  (used for BFS and in type hints)

N = 16
CELLS = N * N

# Directions: name -> (dr, dc)
DIRS = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}


def rc(cell: int) -> tuple[int, int]:
    return divmod(cell, N)


def idx(r: int, c: int) -> int:
    return r * N + c


def neighbors(cell: int):
    r, c = rc(cell)
    for name, (dr, dc) in DIRS.items():
        nr, nc = r + dr, c + dc
        if 0 <= nr < N and 0 <= nc < N:
            yield name, idx(nr, nc)


def direction_between(a: int, b: int) -> str:
    (ar, ac), (br, bc) = rc(a), rc(b)
    d = (br - ar, bc - ac)
    for name, v in DIRS.items():
        if v == d:
            return name
    raise ValueError(f"cells {a} and {b} are not adjacent")


# --------------------------------------------------------------------------- cycles
def _base_cycle() -> list[tuple[int, int]]:
    """Column 0 is the return lane; columns 1..15 are swept row by row."""
    path: list[tuple[int, int]] = []
    for r in range(N):
        cols = range(1, N) if r % 2 == 0 else range(N - 1, 0, -1)
        path.extend((r, c) for c in cols)
    path.extend((r, 0) for r in range(N - 1, -1, -1))
    return path


def make_cycle(variant: int = 0) -> list[int]:
    """One of 8 symmetric variants (rotations / mirrors) of the base cycle."""
    out = []
    for r, c in _base_cycle():
        if variant & 1:
            r, c = c, r
        if variant & 2:
            r = N - 1 - r
        if variant & 4:
            c = N - 1 - c
        out.append(idx(r, c))
    return out


def validate_cycle(cycle: list[int]) -> bool:
    if len(cycle) != CELLS or len(set(cycle)) != CELLS:
        return False
    return all(
        b in {n for _, n in neighbors(a)}
        for a, b in zip(cycle, cycle[1:] + cycle[:1])
    )


# --------------------------------------------------------------------------- planner
class Planner:
    """Chooses the next move. Pure logic, no I/O, so it can be simulated offline."""

    def __init__(self, cycle: list[int], rng: random.Random | None = None,
                 shortcut_limit: float = 0.5, buffer: int = 4, wander: float = 0.0):
        assert validate_cycle(cycle)
        self.cycle = cycle
        self.pos = [0] * CELLS
        for i, cell in enumerate(cycle):
            self.pos[cell] = i
        self.rng = rng or random.Random()
        self.shortcut_limit = shortcut_limit  # disable shortcuts above this fill ratio
        self.buffer = buffer                  # extra free cells kept in front of the head
        self.wander = wander                  # 0..1 chance of a "human" non-greedy safe pick

    def dist(self, a: int, b: int) -> int:
        """Forward distance along the cycle from a to b."""
        return (self.pos[b] - self.pos[a]) % CELLS

    def next_on_cycle(self, cell: int) -> int:
        return self.cycle[(self.pos[cell] + 1) % CELLS]

    def choose(self, body: deque[int] | list[int], growth: int, fruit: int | None,
               heading: str | None) -> str:
        """body[0] is the head, body[-1] the tail (on-board cells only).
        growth = segments still to be added (tail will not move for that many ticks)."""
        head, tail = body[0], body[-1]
        length = len(body) + growth
        safe_next = self.next_on_cycle(head)

        if not self.invariant_ok(body):
            # Only possible if the game did not take one of our inputs. Survive with a
            # flood-fill move until the body is back in cycle order (it self-heals as
            # the old body slides away).
            return self._recover(body, fruit, heading, growth)

        if length >= CELLS * self.shortcut_limit or fruit is None or len(body) < 1:
            return direction_between(head, safe_next)

        d_tail = self.dist(head, tail) if len(body) > 1 or growth else CELLS
        d_fruit = self.dist(head, fruit)
        body_set = set(body)
        # Space we must keep free in front of the head: pending growth + one more if we
        # might eat soon + a safety buffer.
        need = growth + 1 + self.buffer

        options: list[tuple[int, str, int]] = []
        for name, n in neighbors(head):
            if heading and name == OPPOSITE[heading]:
                continue
            if n in body_set:
                continue
            d = self.dist(head, n)
            if d == 0:
                continue
            if n != safe_next and d >= d_tail - need:
                continue  # would get too close behind the tail
            if d > d_fruit:
                continue  # would overshoot the fruit along the cycle
            options.append((d, name, n))

        if not options:
            return direction_between(head, safe_next)
        options.sort(reverse=True)  # largest safe jump toward the fruit first
        if self.wander and len(options) > 1 and self.rng.random() < self.wander:
            return options[1][1]
        return options[0][1]

    # ------------------------------------------------------------------ recovery
    def invariant_ok(self, body) -> bool:
        """Body cells must appear in cycle order from tail to head."""
        if len(body) < 2:
            return True
        tail = body[-1]
        prev = -1
        for cell in reversed(body):
            d = self.dist(tail, cell)
            if d <= prev and cell != tail:
                return False
            prev = d
        return True

    def _recover(self, body, fruit, heading, growth: int = 0) -> str:
        """Follow the cycle whenever that is provably survivable (the head can still
        reach its own tail afterwards); otherwise take the roomiest safe move. Following
        the cycle restores the invariant once the out-of-order cells have slid away."""
        head = body[0]
        body_list = list(body)
        nxt = self.next_on_cycle(head)
        scored = []
        for name, n in neighbors(head):
            if heading and name == OPPOSITE[heading]:
                continue
            new_body = [n] + (body_list if growth else body_list[:-1])
            if n in set(new_body[1:]):
                continue
            blocked = set(new_body[1:-1])  # the tail cell will be free by then
            reach_tail = self._reachable(n, new_body[-1], blocked)
            space = self._flood(n, blocked | {new_body[-1]})
            scored.append(((reach_tail, n == nxt, space,
                            -(self.dist(n, fruit) if fruit is not None else 0)), name))
        if not scored:
            return heading or "up"
        scored.sort(reverse=True)
        return scored[0][1]

    @staticmethod
    def _reachable(start: int, goal: int, blocked: set) -> bool:
        seen = {start}
        dq = deque([start])
        while dq:
            cur = dq.popleft()
            if cur == goal:
                return True
            for _, n in neighbors(cur):
                if n not in seen and n not in blocked:
                    seen.add(n)
                    dq.append(n)
        return False

    @staticmethod
    def _flood(start: int, blocked: set) -> int:
        seen = {start}
        stack = [start]
        while stack:
            cur = stack.pop()
            for _, n in neighbors(cur):
                if n not in seen and n not in blocked:
                    seen.add(n)
                    stack.append(n)
        return len(seen)
