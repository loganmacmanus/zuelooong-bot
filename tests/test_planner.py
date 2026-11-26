"""Run: python -m tests.test_planner [games]"""
import statistics
import sys
import time

from zuelong_bot.planner import make_cycle, validate_cycle
from zuelong_bot.sim import play


def main(games: int = 1000) -> int:
    for v in range(8):
        assert validate_cycle(make_cycle(v)), f"cycle variant {v} invalid"
    t = time.time()
    wins, moves, fails = 0, [], []
    for seed in range(games):
        wander = 0.15 if seed % 2 else 0.0
        g = play(seed, wander=wander, grow_delay=(seed % 4) < 2)
        if g.won:
            wins += 1
            moves.append(g.moves)
        else:
            fails.append((seed, g.level, g.moves))
    print(f"{wins}/{games} games reached Level 250 in {time.time() - t:.1f}s")
    if moves:
        print(f"moves per full game: median {statistics.median(moves):.0f}, max {max(moves)}")
    if fails:
        print("FAILURES (seed, level, moves):", fails[:20])
        return 1

    # How long each target takes (moves) - for the time estimate shown in the app
    for target in (100, 110, 200, 250):
        ms = [play(s, target_level=target, wander=0.12).moves for s in range(40)]
        print(f"target {target}: median {statistics.median(ms):.0f} moves")

    # Stress: the game drops 1 in 200 of our turns. Recovery should still usually win.
    ok = sum(play(s, target_level=110, wander=0.12, drop_rate=0.005).level >= 110
             for s in range(200))
    print(f"with 0.5% dropped inputs: {ok}/200 reached Level 110")
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000))
