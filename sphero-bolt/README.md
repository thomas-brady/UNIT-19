# Drone vs Sphero

A cybersecurity training game and an IoT drone-tracking challenge.

| Mode | What you do | Runs on |
|---|---|---|
| **Simulator** | Hunt a virtual Sphero BOLT, beat bosses, answer security questions | Phone, tablet, computer |
| **Real BOLT + drone** | Keep a real Sphero BOLT in your drone camera's view | Computer or Raspberry Pi |

## Project layout

    game/main.py       Simulator (Pygame, packaged for the web with Pygbag)
    web/               Landing page and the real-hardware tracker page
    pi/bridge.py       Raspberry Pi link to a DJI Tello
    mobile.html        Phone behaviour added to the game page at build time
    build.py           Builds everything into dist/
    render.yaml        Render settings

## Deploy to Render

Create a **Static Site** from your repository with:

* Root Directory: `sphero-bolt-browser-edition` (blank if these files are at the top of the repository)
* Build Command: `pip install pygbag && python build.py`
* Publish Directory: `dist`

Push to GitHub and Render rebuilds the site.

## Run on your own computer

    pip install pygbag
    python build.py
    python -m http.server 8000 --directory dist

Open http://localhost:8000.

## Simulator

Destroy the Sphero before the timer ends. Then answer 3 security questions to earn an upgrade.
A wrong answer permanently costs 10 max HP. Collect every upgrade to unlock the final boss.
If the Sphero or its projectiles reach your crosshair, you take damage.

### Controls

| Action | Keyboard and mouse | Gamepad | Phone |
|---|---|---|---|
| Move | WASD / arrows, mouse | Either stick | On-screen stick |
| Shoot (hold on gamepad and phone) | Space / click | A, RB or RT | Crosshair button |
| AI Scan (once unlocked) | Q | X | Automatic |
| Pause | P or Esc | Start | Pause button |
| Menus | Arrows, Enter, number keys | D-pad or stick, A | Tap |
| Equip screen between levels | Tab | Y | Equip Weapon button |
| Quit to menu while paused | M | B | Main Menu button |

* **Phones:** hold the phone sideways. Tap the name box to change your name. Shots have a little extra aim assist.
* **Gamepads:** connect by USB or Bluetooth, then press any button so the browser detects it.
  The layout assumes a standard (Xbox-style) controller.
* Scores are saved in each browser; there is no shared online leaderboard.

## Real BOLT + drone

Open `tracker.html` in Chrome, Edge or Chromium.

1. **Video:** Tello through the Pi, a camera or capture card, or screen capture of your drone's app.
2. **Sphero BOLT:** press *Connect by Bluetooth*. It can roam by itself, be driven by a second
   player, or be moved by another app.
3. **Detection:** click the BOLT in the video to match its colour.
4. Press **Enter** to start a round. Keep the BOLT inside the ring for bonus points.
   Each round's data can be downloaded as a CSV file.

| Action | Keyboard | Gamepad |
|---|---|---|
| Up, down, turn | W S A D | Left stick |
| Move | Arrows | Right stick |
| Take off / land | T / L | Start (B lands) |
| Start or abort round | Enter | Y |
| Stop BOLT and hover drone | Space | - |
| Motors off (drone drops) | On-screen button | LB + RB |
| Second player drives BOLT | I J K L | Left stick of their own gamepad |

## Raspberry Pi 4 + DJI Tello

The Tello's Wi-Fi has no internet, so the Pi serves the tracker itself. While the Pi is online:

    sudo apt update && sudo apt install python3-opencv python3-numpy
    git clone <your repository>
    cd <repository>/sphero-bolt-browser-edition

In Chromium, open `chrome://flags`, enable **Experimental Web Platform features** and restart.

Practise without a drone:

    python3 pi/bridge.py --simulate

For the real drone, turn it on, join its `TELLO-xxxxxx` Wi-Fi, close the Tello phone app, then:

    python3 pi/bridge.py

Open http://localhost:8000/tracker.html on the Pi. The simulator link only works there if you have run `build.py`.

`--lan` lets other devices open the page. Anyone on that network can then fly the drone, and
Bluetooth and camera access will not work for them over plain HTTP.

### Flying tips

* First test with the propellers off: check Connect, video and battery.
* The camera looks forwards. Start about 2-3 m behind the BOLT, about 1 m high, and adjust
  *Aim point height*.
* The Tello holds position best in good light over a patterned floor.
* The Pi's Bluetooth and Wi-Fi share 2.4 GHz. If either drops, try a USB Bluetooth adapter.

## Safety

Use prop guards in a clear indoor space, away from faces and pets. The bridge hovers if stick
input stops and lands if the page goes silent for 5 seconds. Outdoors, check your local drone rules.

## Troubleshooting

| Problem | Try |
|---|---|
| Render build fails | Check the three settings above and read the build log |
| Old version still showing | Hard refresh, or clear the site's data |
| No Bluetooth button response | Use Chrome/Edge over HTTPS or localhost; iPhone Safari has no Web Bluetooth |
| BOLT not listed | Charge it, wake it and close the Sphero Edu app |
| Target keeps jumping | Click the BOLT again, lower colour tolerance, remove same-coloured objects |
| No Tello video | Join the Tello Wi-Fi first, restart `bridge.py`, check no other app is connected |
