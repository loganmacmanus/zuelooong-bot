## ⚠️ WARNING: FOR TESTING AND EDUCATIONAL PURPOSES ONLY

**Using this bot breaks Roblox's Terms of Use. Your Roblox account can be permanently banned.** This repository is shared to show the computer-vision and automation techniques. It is not an invitation to use it on a live account. You use it entirely at your own risk; the author accepts no responsibility for bans, lost progress or anything else.

---

<p align="center"><img src="assets/icon.png" width="96" alt="Zuelooong Bot icon"></p>

<h1 align="center">Zuelooong Bot</h1>

<p align="center">A Windows app that plays the <b>Zuelooong</b> snake game in the Atlanthian Arcade of the Roblox game <b>Loomian Legacy</b>.<br>Pick a goal level, press Start, and it plays for you.</p>

---

## What it does

Zuelooong is the arcade's Snake game. You steer a Zuelong around a 16×16 board and eat Powerfruits. Each fruit is +1 level. The game ends when you hit a wall or yourself, or when you reach Level 250 (the board is full).

| Goal | Why pick it | Time per game |
|---|---|---|
| **100** | Unlocks the **Zuelong Saddle L** in the Arcade Shop | ~8 min |
| **110** | Level 100 with a safety margin | ~9 min |
| **200** | Large Tix payout | ~20 min |
| **250** | Maximum: fills the whole board | ~22 min |

The bot plays until it reaches your goal, then lets the run end so the level counts. It can also play several games in a row and click **Play Again** for you. Each game costs 100 Loomicoins.

## Download and install

1. Open this repo's **[Releases](../../releases)** page and download **`ZuelongBot.exe`**. You don't need Python.
2. Windows may show *"Windows protected your PC"* because the app isn't code-signed. Click **More info → Run anyway**.
3. Optional: right-click the exe → **Send to → Desktop (create shortcut)** for a desktop icon.

**Requirements:** Windows 10 or 11, with Roblox running **in a window** (not fullscreen).

## How to use

1. Open Roblox and walk to the Zuelooong machines in the Atlanthian Arcade (Entertainment District).
2. Open **Zuelooong Bot**, pick a goal and how many games to play, then press **Start** (or **F8**).
3. Press **F** at a machine to start a game. The bot takes over as soon as the board appears.
4. Keep the Roblox window focused while it plays. Press **F8** at any time to stop instantly.

Your settings and game history (best level, whether the saddle is unlocked) are saved in `%APPDATA%\ZuelongBot\`.

## How it works

- **Sees the screen.** It screenshots the Roblox window, finds the yellow board, and reads each cell by its color. It never reads or changes Roblox's memory.
- **Plans safe moves.** It follows a *Hamiltonian cycle*, a fixed path that visits every cell once and loops, so the snake can never trap itself. While the snake is short it takes safe shortcuts toward the fruit. In 1000 simulated games it reached Level 250 every time.
- **Presses keys.** It sends real **W A S D** key presses, timed to land between the game's moves.
- **Plays like a human** (optional, on by default):
  - reaction times and key-hold lengths vary;
  - the mouse moves in curves when clicking Play Again;
  - it pauses between games and takes longer breaks now and then;
  - the route style changes every game.

  The timing always stays inside the game's move window, so human mode can't cause a crash.

Game facts the bot is built on, measured from real gameplay:
- 16×16 board; the snake starts with 7 segments on the left edge.
- At Level 1 the snake moves one cell about every 233 ms, and it keeps speeding up until Level 50.
- On game over, the border turns red and a blue **Play Again** button appears.

## Build from source

Needs Python 3.15 on Windows.

```powershell
git clone https://github.com/loganmacmanus/zuelooong-bot.git
cd zuelooong-bot
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

`build.ps1` installs the pinned packages from `requirements.txt`, builds `dist\ZuelongBot.exe`, and puts a **Zuelooong Bot** shortcut on your desktop. To run without building, use `python main.py`.

### Project layout

| Path | What's inside |
|---|---|
| `zuelong_bot/vision.py` | Finds the board and reads cells, the fruit and the Play Again button |
| `zuelong_bot/tracker.py` | Keeps an exact model of the snake from move to move |
| `zuelong_bot/planner.py` | Hamiltonian-cycle planner with safe shortcuts and recovery |
| `zuelong_bot/human.py` | Human-like timing and mouse movement |
| `zuelong_bot/bot.py` | Main loop: capture → read → plan → press |
| `zuelong_bot/gui.py` | The desktop window |
| `zuelong_bot/winapi.py` | Windows input and window helpers |
| `zuelong_bot/sim.py` | Offline game simulator used for testing |
| `tests/` | Simulator test, plus checks against a gameplay recording |
| `tools/` | Icon generator and a video replay checker |

### Tests

```powershell
python -m tests.test_planner 1000                # 1000 simulated full games
python -m tools.replay_video <recording.mkv>     # vision + tracking on real footage
python -m tests.test_video_frames <recording.mkv>
python -m tests.dryrun_bot <recording.mkv>       # full bot loop against a recording
```

The recording tests need `opencv-python` and your own gameplay video. Recordings are never committed, because they show usernames and chat.

## Disclaimer

This is a fan-made tool, not affiliated with Roblox or Loomian Legacy. Roblox's rules forbid automation, so use it at your own risk.
