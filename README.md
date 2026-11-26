# Zuelooong Bot

A desktop app that plays the **Zuelooong** arcade game in Loomian Legacy (Atlanthian Arcade). You pick a goal: Level 100 (Zuelong Saddle), 110, 200 or 250 (max).

## Use it

1. Double-click **Zuelooong Bot** on your desktop.
2. Open Roblox in a window and walk to the Zuelooong machines.
3. Pick a goal and the number of games, then press **Start** or **F8**.
4. Press **F** at a machine. The bot takes over as soon as the board appears.
5. Keep Roblox as the focused window. **F8** stops the bot instantly.

If **Auto click Play Again** is on, the bot starts each next game itself. Every game costs 100 Loomicoins.

## How it works

- **Vision.** The bot screenshots the Roblox window and finds the yellow 16×16 board. Each move changes the board in exactly one frame, so the bot sees every move. It never reads or changes Roblox's memory.
- **Brain.** It plans along a Hamiltonian cycle with safe shortcuts. In the offline simulator it reached Level 250 in **1000 of 1000** games.
- **Hands.** It presses WASD with real scan-code input, timed inside each move window.
- **Human mode.** This adds varied reaction times and key holds, curved mouse movement to Play Again, pauses between games, longer breaks every few games, and slightly varied routes. The timing never goes outside the move window, so human mode can't cause a crash.

Measured from gameplay: the snake starts at length 7 at row 4 on the left edge. One move takes about 233 ms at Level 1 and speeds up until Level 50. Level 250 means the board is completely full.

## Developer notes

| Command | What it does |
|---|---|
| `python main.py` | Run from source |
| `python -m tests.test_planner 1000` | Simulate 1000 full games |
| `python -m tools.replay_video <video>` | Check vision and tracking against a recording |
| `python -m tests.dryrun_bot <video>` | Run the full bot loop against a recording |
| `powershell -ExecutionPolicy Bypass -File .\build.ps1` | Rebuild the .exe and the desktop shortcut |

Settings and game history are saved in `%APPDATA%\ZuelongBot\`.

Roblox's rules forbid automation. Use this at your own risk.
