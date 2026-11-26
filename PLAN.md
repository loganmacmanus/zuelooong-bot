# Zuelooong Bot — Plan

## What the game is (research)

Zuelooong is a minigame in the **Atlanthian Arcade** (Atlanthian City, Entertainment District, bottom floor) in the Roblox game Loomian Legacy. It was added in v0.4.18.

| Fact | Value |
|---|---|
| Genre | Snake clone. You steer a Zuelong and eat Powerfruits. |
| Cost | 100 Loomicoins per game |
| Growth | +1 level and +1 tail segment per Powerfruit |
| Speed | Gets faster until **Level 50**, then stays the same |
| Game over | Hitting a wall or yourself, **or reaching Level 250** (the max) |
| Reward | Tix, scaling with the level you reach |
| Unlock | **Zuelong Saddle L** in the Arcade Shop (1000 Tix) after reaching **Level 100+** |

"100%" here means **reaching Level 250**, the hard cap.

Not confirmed yet (I need your footage for these): the grid size, the starting length, the controls, and whether the game buffers inputs. The 250 cap points to a board of about 16×16 = 256 cells, where the snake would fill almost the whole board. If so, a normal "chase the fruit" bot will fail, which is why the design below uses a Hamiltonian cycle.

Sources: [Atlanthian Arcade wiki page](https://loomian-legacy.fandom.com/wiki/Atlanthian_Arcade), [Zuelong](https://loomian-legacy.fandom.com/wiki/Zuelong)

---

## How the bot works

```
 Roblox window ──screen capture──▶ Vision ──grid state──▶ Brain ──next move──▶ Input ──key press──▶ Roblox
      ▲                           (60+ fps)               (path planner)        (SendInput)
      └───────────────────────────────── loop every game tick ─────────────────────────────────┘
```

1. **Vision (reads the screen).** It captures only the arcade screen region with `mss` or DXcam, which is fast. It finds the grid once during calibration. Then on every frame it classifies each cell as empty, head, body or fruit by color. It does not read or inject into Roblox's memory. That approach gets accounts banned by Roblox's anti-cheat, so the bot only looks at pixels and presses keys, the same way a human does.
2. **Brain (decides the move).**
   - **Base strategy: Hamiltonian cycle.** It precomputes a path that visits every cell exactly once and loops. If the snake follows that path, it can never die and always fills the board. This is the guarantee behind "perfect".
   - **Speed-up: safe shortcuts.** While the snake is short, it may skip ahead along the cycle toward the fruit, but only when the skip cannot trap its own tail. As the snake grows, it shortcuts less and less, and near the end it just follows the cycle.
   - A simulator lets the brain be tested thousands of times offline, so we prove it reaches 250 before it ever touches your account.
3. **Input (presses the keys).** It sends real key events with `SendInput` (via pydirectinput), because Roblox ignores some simulated keys. Turns are timed to land on the correct cell, and a latency calibrator measures your PC's delay.
4. **Watchdog.** It stops instantly on a hotkey (F8), if the window loses focus, or if vision loses track of the board.

## The app

- A desktop GUI built with PySide6, with a dark theme and these controls: **Calibrate**, **Start / Stop (F8)**, a live mini-view of what the bot sees, current level, and a games/Tix counter.
- An optional **auto-replay** loop that restarts the machine after each game. Each game costs 100 Loomicoins, and this needs one extra calibration step.
- It is packaged with PyInstaller into a single `ZuelongBot.exe`, with a custom Zuelong-style icon and a **desktop shortcut** created by a small installer script.
- It saves settings such as the calibration and key bindings to `%APPDATA%\ZuelongBot\`.

## Build phases

1. **Measure:** analyze your recording to get the grid size, colors, tick speed, controls and input buffering.
2. **Simulator + brain:** build a Snake simulator with the same rules, plus the Hamiltonian cycle and shortcut planner. Done when it reaches 250 in 1000/1000 simulated runs.
3. **Vision:** grid detection and cell classification, tested against your screenshots.
4. **Input + timing:** a live test on Roblox at low levels.
5. **GUI + packaging:** the .exe, icon and desktop shortcut.
6. **Full run:** reach Level 100 (saddle), then 250.

## Risks

- **Roblox Terms of Use** forbid automation that gives an advantage. A screen-and-keyboard bot is much lower risk than an exploit, but it is not zero risk. Consider testing on an alt account first.
- If the snake moves faster than ~1 cell per frame at max speed, timing gets tight. We find out in phase 1.
- Game updates that change colors or layout mean recalibrating.
- Your Python is **3.15**. PyInstaller and PySide6 may not support it yet, so I may install Python 3.12 just for this project.
