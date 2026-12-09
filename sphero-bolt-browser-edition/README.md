# Sphero Bolt Game Version 4 — Browser Edition

This is a browser-ready adaptation of the supplied Version 4 Pygame game.
It uses Pygbag to package Pygame as a WebAssembly browser game.

## Browser edition changes

- Keeps the simulated drone-versus-Sphero gameplay, levels, bosses, weapons,
  upgrades, cybersecurity quiz and score leaderboard.
- Replaces local Ollama movement calls with built-in simulated Sphero AI.
- Disables physical Sphero SDK and real drone camera support.
- Stores the leaderboard in browser `localStorage` when running in WebAssembly.
- Uses an asynchronous game loop so the browser can render and process input.

## Test locally (Windows)

Install Python from python.org, then open PowerShell in this folder and run:

```powershell
py -m pip install --upgrade pygbag
py -m pygbag --ume_block=0 .
```

Open `http://localhost:8000` in Chrome or Edge. The first browser load can take
longer while Pygbag downloads its runtime files.

## Deploy to Render Static Site

Create a **Static Site** connected to your GitHub repository and use:

- Root Directory: `sphero-bolt-browser-edition`
- Build Command: `pip install pygbag && python -m pygbag --build --ume_block=0 .`
- Publish Directory: `build/web`

If you put the contents of this folder directly in the repository root, leave
Root Directory blank instead.

The site is static: Render serves the generated `build/web` files. It does not
run the Python game as a server process.

## Controls

- WASD or arrow keys: move/aim
- Mouse: aim
- Space or left click: shoot
- 1–4: answer quiz questions / select weapons where shown
- 1–5: choose an upgrade
- Enter: continue / start
- Tab: open weapon selection between levels
- Escape: return/exit where supported

## Notes

The leaderboard is saved separately in each player's browser. Clearing browser
site data will clear that player's scores. This is not a shared online leaderboard.
