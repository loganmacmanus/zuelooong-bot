"""Human-like timing and mouse movement.

Every random delay is clamped to the time the game actually allows, so humanizing can
never make the bot miss a turn.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

from . import winapi


@dataclass
class HumanProfile:
    enabled: bool = True
    reaction: float = 0.35      # typical press point as a fraction of a tick
    jitter: float = 0.35        # spread of that press point
    hold_ms: tuple[float, float] = (38.0, 95.0)
    idle_tap_chance: float = 0.03  # sometimes re-tap the current direction, like people do
    wander: float = 0.12        # chance to take a slightly less greedy (still safe) path
    break_every: tuple[int, int] = (4, 9)        # games between longer breaks
    break_secs: tuple[float, float] = (18.0, 55.0)
    between_games: tuple[float, float] = (2.2, 6.5)


class Humanizer:
    def __init__(self, profile: HumanProfile, rng: random.Random | None = None):
        self.p = profile
        self.rng = rng or random.Random()
        self._games_until_break = self.rng.randint(*profile.break_every)

    # ------------------------------------------------------------------ key timing
    def press_offset(self, period: float, latency: float) -> float:
        """Seconds after a detected tick at which to press the key for the next tick.
        latency = how late we noticed the tick. The window we may use is what is left of
        the tick minus a safety margin."""
        usable = period - latency - max(0.025, 0.18 * period)
        if usable <= 0.004:
            return 0.0
        if not self.p.enabled:
            return min(0.004, usable)
        # log-normal-ish: most presses early-mid, a few lazy ones; never past `usable`
        center = self.p.reaction * usable
        x = self.rng.lognormvariate(math.log(max(center, 0.003)), self.p.jitter)
        return max(0.0, min(x, usable))

    def hold_time(self) -> float:
        if not self.p.enabled:
            return 0.03
        lo, hi = self.p.hold_ms
        return self.rng.triangular(lo, hi, lo + (hi - lo) * 0.35) / 1000.0

    def idle_tap(self) -> bool:
        return self.p.enabled and self.rng.random() < self.p.idle_tap_chance

    # ------------------------------------------------------------------ between games
    def pause_between_games(self) -> float:
        if not self.p.enabled:
            return 1.0
        self._games_until_break -= 1
        if self._games_until_break <= 0:
            self._games_until_break = self.rng.randint(*self.p.break_every)
            return self.rng.uniform(*self.p.break_secs)
        return self.rng.uniform(*self.p.between_games)

    # ------------------------------------------------------------------ mouse
    def move_and_click(self, x: int, y: int, should_stop=lambda: False) -> bool:
        """Curved, eased mouse path with a little overshoot, then a click.
        Returns False if interrupted."""
        sx, sy = winapi.cursor_pos()
        tx = x + self.rng.gauss(0, 3)
        ty = y + self.rng.gauss(0, 3)
        dist = math.hypot(tx - sx, ty - sy)
        if self.p.enabled:
            dur = min(0.9, 0.18 + dist / self.rng.uniform(1400, 2400))
            # bezier control point pushed sideways for a natural arc
            mx, my = (sx + tx) / 2, (sy + ty) / 2
            nx, ny = -(ty - sy), (tx - sx)
            norm = math.hypot(nx, ny) or 1
            bend = self.rng.uniform(-0.18, 0.18) * dist
            cx, cy = mx + nx / norm * bend, my + ny / norm * bend
            over = self.rng.uniform(0.0, 0.04)
            steps = max(12, int(dur * 120))
            t0 = time.perf_counter()
            for i in range(1, steps + 1):
                if should_stop():
                    return False
                u = i / steps
                if u < 0.85:  # ease in-out to slightly past the target...
                    k = u / 0.85
                    e = k * k * (3 - 2 * k) * (1 + over)
                else:         # ...then settle back onto it
                    e = 1 + over * (1 - (u - 0.85) / 0.15)
                px = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e * e * tx
                py = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e * e * ty
                winapi.mouse_move(px, py)
                winapi.precise_sleep_until(t0 + dur * u)
            time.sleep(self.rng.uniform(0.06, 0.18))
        winapi.mouse_move(tx, ty)
        time.sleep(0.03)
        winapi.mouse_button(True)
        time.sleep(self.rng.uniform(0.055, 0.13) if self.p.enabled else 0.05)
        winapi.mouse_button(False)
        return True
