import asyncio
import pygame
import random
import math
import sys
import json
import os

pygame.init()
pygame.joystick.init()
pygame.mouse.set_visible(False)

WIDTH, HEIGHT = 1100, 700
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Drone vs Sphero - Browser Edition")
clock = pygame.time.Clock()

FONT = pygame.font.SysFont("arial", 24)
SMALL = pygame.font.SysFont("arial", 19)
BIG = pygame.font.SysFont("arial", 42, bold=True)
TITLE = pygame.font.SysFont("arial", 58, bold=True)

# Colours
BLACK = (8, 12, 18)
WHITE = (240, 245, 250)
GREY = (120, 130, 145)
DARK_GREY = (35, 42, 52)
GREEN = (60, 220, 120)
RED = (235, 70, 70)
YELLOW = (245, 205, 65)
CYAN = (60, 210, 240)
BLUE = (80, 140, 245)
PURPLE = (180, 100, 240)
ORANGE = (245, 145, 55)

# ------------------------------------------------------------
# Game data
# ------------------------------------------------------------

LEVEL_HP = {
    1: 5,
    2: 8,
    3: 12,
    4: 16,
    5: 20,
    6: 25,
    7: 30,
    8: 36,
}

QUESTIONS = [
    {
        "question": "Which password is the strongest?",
        "answers": [
            "A) password123",
            "B) Oliver2026",
            "C) A long unique passphrase with mixed characters",
            "D) 12345678",
        ],
        "correct": 2,
    },
    {
        "question": "What is phishing?",
        "answers": [
            "A) A way to back up files",
            "B) A fake message designed to trick you into giving information",
            "C) A type of computer monitor",
            "D) A safe password manager",
        ],
        "correct": 1,
    },
    {
        "question": "What does MFA add to an account?",
        "answers": [
            "A) Multiple monitors",
            "B) Extra authentication factors",
            "C) More storage",
            "D) Faster internet",
        ],
        "correct": 1,
    },
    {
        "question": "What is malware?",
        "answers": [
            "A) Malicious software",
            "B) A secure website",
            "C) A backup device",
            "D) A type of keyboard",
        ],
        "correct": 0,
    },
    {
        "question": "What does encryption do?",
        "answers": [
            "A) Deletes every file",
            "B) Makes data unreadable without the appropriate key",
            "C) Makes Wi-Fi faster",
            "D) Turns off a computer",
        ],
        "correct": 1,
    },
    {
        "question": "You receive an unexpected email asking you to click a link urgently. What should you do?",
        "answers": [
            "A) Click it immediately",
            "B) Send your password",
            "C) Verify the message and sender before acting",
            "D) Forward it to everyone",
        ],
        "correct": 2,
    },
    {
        "question": "What is social engineering?",
        "answers": [
            "A) Designing social media apps",
            "B) Manipulating people into revealing information or taking an action",
            "C) Building a computer",
            "D) Encrypting a hard drive",
        ],
        "correct": 1,
    },
    {
        "question": "Why should software and operating systems be updated?",
        "answers": [
            "A) Updates can fix security vulnerabilities",
            "B) Updates always remove files",
            "C) Updates disable security",
            "D) Updates are only for appearance",
        ],
        "correct": 0,
    },
    {
        "question": "Which is a safer way to use public Wi-Fi?",
        "answers": [
            "A) Share passwords over public Wi-Fi",
            "B) Use secure connections and avoid sensitive activity on untrusted networks",
            "C) Turn off every security feature",
            "D) Use the same password everywhere",
        ],
        "correct": 1,
    },
    {
        "question": "What is a firewall mainly used for?",
        "answers": [
            "A) Controlling network traffic using security rules",
            "B) Cooling the computer",
            "C) Increasing screen brightness",
            "D) Creating passwords",
        ],
        "correct": 0,
    },
]

UPGRADES = [
    ("TARGET LOCK", "Shots lock on from further away. Unlocks the PIERCING weapon."),
    ("RAPID FIRE", "Less time between shots. Unlocks the SNIPER weapon."),
    ("SHIELD", "Reduces damage taken from the Sphero."),
    ("DOUBLE SHOT", "Hits do double damage. Unlocks the SHOTGUN weapon."),
    ("AI SCAN", "Temporarily highlights the Sphero through the arena."),
    ("HEALTH +25", "Adds 25 to your maximum drone health."),
]

LEADERBOARD_FILE = os.path.join(os.path.dirname(__file__), "leaderboard.json")
LEADERBOARD_LIMIT = 8
TRACKER_URL = "../tracker.html"   # real Sphero BOLT + drone mode
SCAN_COOLDOWN = 8.0
PAD_DEADZONE = 0.2

INPUT_MODE = "mouse"          # "mouse", "touch" or "pad": whatever was used last
STICK_CENTRE, STICK_RADIUS = (150, 465), 95
FIRE_CENTRE, FIRE_RADIUS = (950, 465), 80
PAUSE_CENTRE, PAUSE_RADIUS = (1055, 125), 30
RESUME_RECT = pygame.Rect(WIDTH // 2 - 160, 350, 320, 70)
MENU_RECT = pygame.Rect(WIDTH // 2 - 160, 440, 320, 70)
EQUIP_RECT = pygame.Rect(WIDTH // 2 - 150, 530, 300, 60)
NAME_RECT = pygame.Rect(760, 80, 220, 76)


def press_word():
    return {"touch": "Tap", "pad": "Press A"}.get(INPUT_MODE, "Press ENTER or click")


def load_leaderboard():
    """Load scores from browser localStorage (or JSON when run on desktop)."""
    try:
        if sys.platform == "emscripten":
            import platform
            saved = platform.window.localStorage.getItem("sphero_bolt_leaderboard")
            data = json.loads(saved) if saved else []
        else:
            if not os.path.exists(LEADERBOARD_FILE):
                return []
            with open(LEADERBOARD_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        if not isinstance(data, list):
            return []
        cleaned = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name", "PLAYER")).strip() or "PLAYER"
            score = int(entry.get("score", 0) or 0)
            cleaned.append({"name": name[:12].upper(), "score": max(0, score)})
        return sorted(cleaned, key=lambda item: item["score"], reverse=True)[:LEADERBOARD_LIMIT]
    except Exception:
        return []


def save_leaderboard(entries):
    """Save scores in browser localStorage, with a desktop JSON fallback."""
    try:
        sorted_entries = sorted(entries, key=lambda item: item["score"], reverse=True)[:LEADERBOARD_LIMIT]
        if sys.platform == "emscripten":
            import platform
            platform.window.localStorage.setItem(
                "sphero_bolt_leaderboard", json.dumps(sorted_entries)
            )
        else:
            with open(LEADERBOARD_FILE, "w", encoding="utf-8") as f:
                json.dump(sorted_entries, f, indent=2)
    except Exception:
        pass

# ------------------------------------------------------------
# Weapons
# ------------------------------------------------------------
# Each weapon defines simple stats used by `Game.fire()`.
WEAPONS = [
    ("BASIC", {"damage": 1, "cooldown": 0.45, "aim_radius": 60, "desc": "Standard blaster."}),
    ("SHOTGUN", {"damage": 1, "pellets": 3, "cooldown": 0.7, "aim_radius": 80, "desc": "Fires multiple pellets in a spread."}),
    ("SNIPER", {"damage": 4, "cooldown": 1.2, "aim_radius": 35, "desc": "High damage, narrow aim."}),
    ("PIERCING", {"damage": 2, "cooldown": 0.9, "aim_radius": 60, "desc": "Deals extra score on hit."}),
]

# ------------------------------------------------------------
# Utility drawing functions
# ------------------------------------------------------------

def draw_text(text, font, colour, x, y, center=False):
    surf = font.render(text, True, colour)
    rect = surf.get_rect()
    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)
    screen.blit(surf, rect)
    return rect

def draw_wrapped_text(text, font, colour, rect, line_gap=5):
    words = text.split()
    lines = []
    current = ""

    for word in words:
        test = current + (" " if current else "") + word
        if font.size(test)[0] <= rect.width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    y = rect.top
    for line in lines:
        draw_text(line, font, colour, rect.left, y)
        y += font.get_height() + line_gap

    return y

def draw_bar(x, y, width, height, value, maximum, fill_colour, label):
    pygame.draw.rect(screen, DARK_GREY, (x, y, width, height), border_radius=5)
    ratio = 0 if maximum <= 0 else max(0, min(1, value / maximum))
    pygame.draw.rect(
        screen,
        fill_colour,
        (x, y, int(width * ratio), height),
        border_radius=5,
    )
    pygame.draw.rect(screen, WHITE, (x, y, width, height), 2, border_radius=5)
    draw_text(f"{label}: {max(0, int(value))}/{int(maximum)}",
              SMALL, WHITE, x + 8, y + 4)

def draw_pad_circle(centre, radius, pressed=False):
    """Semi-transparent round control, so the arena stays visible behind it."""
    size = radius * 2 + 4
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    mid = (size // 2, size // 2)
    pygame.draw.circle(surf, (48, 46, 62, 215), mid, radius)
    pygame.draw.circle(surf, (70, 130, 170, 235) if pressed else (28, 27, 36, 215), mid, radius - 9)
    screen.blit(surf, (centre[0] - size // 2, centre[1] - size // 2))


def draw_touch_controls(stick, fire_held):
    cx, cy = STICK_CENTRE
    draw_pad_circle(STICK_CENTRE, STICK_RADIUS)
    far, near, half = STICK_RADIUS - 16, STICK_RADIUS - 28, 9
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        pygame.draw.polygon(screen, GREY, [
            (cx + dx * far, cy + dy * far),
            (cx + dx * near - dy * half, cy + dy * near + dx * half),
            (cx + dx * near + dy * half, cy + dy * near - dx * half)])
    knob = (int(cx + stick[0] * 45), int(cy + stick[1] * 45))
    pygame.draw.circle(screen, (20, 19, 26), (knob[0], knob[1] + 5), 44)
    pygame.draw.circle(screen, (60, 58, 76), knob, 42)
    pygame.draw.circle(screen, (44, 42, 56), knob, 34)

    fx, fy = FIRE_CENTRE
    draw_pad_circle(FIRE_CENTRE, FIRE_RADIUS, fire_held)
    pygame.draw.circle(screen, WHITE, FIRE_CENTRE, 28, 7)
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        pygame.draw.line(screen, WHITE, (fx + dx * 18, fy + dy * 18), (fx + dx * 41, fy + dy * 41), 9)

    px, py = PAUSE_CENTRE
    draw_pad_circle(PAUSE_CENTRE, PAUSE_RADIUS)
    for offset in (-7, 7):
        pygame.draw.rect(screen, WHITE, (px + offset - 3, py - 11, 6, 22))


def draw_button(rect, label, highlight=False):
    pygame.draw.rect(screen, (38, 56, 40) if highlight else (28, 34, 46), rect, border_radius=14)
    pygame.draw.rect(screen, GREEN if highlight else CYAN, rect, 3, border_radius=14)
    draw_text(label, FONT, WHITE, rect.centerx, rect.centery, center=True)


# ------------------------------------------------------------
# Simulated movement AI
# ------------------------------------------------------------
# The real Sphero BOLT is handled by the separate hardware mode (tracker.html).

class MovementAI:
    def __init__(self):
        self.direction = (1.0, 0.0)
        self.behaviour = "RANDOM"

    def request_decision(self, level, sphero_x, sphero_y, drone_x, drone_y):
        dx = drone_x - sphero_x
        dy = drone_y - sphero_y

        if math.hypot(dx, dy) < 150:
            angle = math.atan2(-dy, -dx)
            self.behaviour = "EVADE"
        elif random.random() < 0.35:
            angle = math.atan2(dy, dx)
            self.behaviour = "CHASE"
        else:
            angle = random.uniform(0, math.tau)
            self.behaviour = "RANDOM"

        # Higher levels add more variation to each new heading.
        angle += random.uniform(-0.35, 0.35) * min(level, 10) / 10
        self.direction = (math.cos(angle), math.sin(angle))

# ------------------------------------------------------------
# Sphero
# ------------------------------------------------------------

EASY_BOSS_PATTERNS = [
    {"name": "DUAL ORB", "count": 2, "hp_bonus": 2, "orbit": 72, "speed": 0.9, "attack": "burst"},
    {"name": "BULWARK", "count": 2, "hp_bonus": 3, "orbit": 80, "speed": 0.8, "attack": "pulse"},
    {"name": "TRIAD", "count": 3, "hp_bonus": 3, "orbit": 84, "speed": 1.0, "attack": "shards"},
]

HARD_BOSS_PATTERNS = [
    {"name": "DUAL ORB", "count": 2, "hp_bonus": 4, "orbit": 82, "speed": 1.1, "attack": "burst"},
    {"name": "TRIAD", "count": 3, "hp_bonus": 5, "orbit": 94, "speed": 1.25, "attack": "shards"},
    {"name": "QUAD CORE", "count": 4, "hp_bonus": 6, "orbit": 108, "speed": 1.45, "attack": "storm"},
    {"name": "BULWARK", "count": 2, "hp_bonus": 8, "orbit": 92, "speed": 1.0, "attack": "pulse"},
    {"name": "BROOD", "count": 5, "hp_bonus": 9, "orbit": 126, "speed": 1.6, "attack": "burst"},
    {"name": "NEXUS", "count": 6, "hp_bonus": 11, "orbit": 140, "speed": 1.8, "attack": "storm"},
]

BOSS_PATTERNS = EASY_BOSS_PATTERNS + HARD_BOSS_PATTERNS

class Sphero:
    def __init__(self, level):
        self.level = level
        # The final boss is numbered 99, but must not be 99 times as hard.
        self.difficulty = min(level, 7)
        self.is_boss = level > 1
        self.boss_name = "SPHERO BOLT"
        self.parts = []
        self.projectiles = []
        self.attack_timer = random.uniform(1.0, 1.7)

        if self.is_boss:
            self._setup_boss()
        else:
            self._setup_regular()

    def _setup_regular(self):
        self.max_hp = LEVEL_HP.get(self.level, 36 + (self.level - 8) * 7)
        self.hp = self.max_hp

        self.x = random.uniform(-420, 420)
        self.y = random.uniform(-250, 250)

        self.vx = random.choice([-1, 1]) * random.uniform(45, 80)
        self.vy = random.choice([-1, 1]) * random.uniform(35, 70)

        self.base_speed = 75 + self.level * 17
        # Keep the progression consistent from Level 1 onward. The old formula
        # gave Level 1 a noticeably different dodge/randomness curve than the
        # rest of the run, which made the reticle-dodge behaviour feel off.
        level_progression = max(0, self.level - 1)
        self.dodge_strength = min(0.90, 0.18 + level_progression * 0.08)
        self.direction_timer = 0
        self.wander_x, self.wander_y = 1.0, 0.0
        self.wander_speed = self.base_speed
        self.dodge_timer = 0
        self.dodge_time_left = 0
        self.flash_timer = 0
        self.ai = MovementAI()
        self.ai_decision_timer = 0
        self.parts = [{"x": self.x, "y": self.y, "radius": 24}]

    def _setup_boss(self):
        if self.level >= 99:
            self.pattern = {"name": "CORE SPHERO", "count": 3, "hp_bonus": 3, "orbit": 78, "speed": 0.9, "attack": "pulse"}
            self.boss_name = "CORE SPHERO"
            self.count = 3
            self.attack_style = "pulse"
        else:
            if self.level <= 5:
                pool = EASY_BOSS_PATTERNS
            else:
                pool = HARD_BOSS_PATTERNS
            self.pattern = random.choice(pool)
            self.boss_name = self.pattern["name"]
            self.count = self.pattern["count"]
            self.attack_style = self.pattern["attack"]

            if self.level <= 3:
                self.count = max(2, self.count - 1)
            elif self.level <= 5:
                self.count = max(2, min(self.count, 3))

        self.x = random.uniform(-300, 300)
        self.y = random.uniform(-180, 180)
        self.vx = random.choice([-1, 1]) * random.uniform(55, 85)
        self.vy = random.choice([-1, 1]) * random.uniform(45, 75)
        self.base_speed = 55 + self.difficulty * 12
        self.dodge_strength = min(0.95, 0.18 + self.difficulty * 0.06)
        self.flash_timer = 0

        self.parts = []
        if self.level >= 99:
            part_base = 2
            orbit_bonus = 12
        else:
            part_base = 3 if self.level <= 3 else 4 if self.level <= 5 else 5
            orbit_bonus = 0
        for i in range(self.count):
            angle = (i / self.count) * math.tau + random.uniform(0.0, 0.7)
            part_hp = part_base + min(4, self.level // 3) if self.level < 99 else 8
            self.parts.append({
                "angle": angle,
                "radius": self.pattern["orbit"] + orbit_bonus + random.uniform(-10, 15),
                "size": random.randint(17, 30),
                "x": self.x,
                "y": self.y,
                "hp": part_hp,
                "max_hp": part_hp,
                "alive": True,
            })

        self.max_hp = sum(part["max_hp"] for part in self.parts)
        self.total_parts = len(self.parts)
        self.hp = self.max_hp

    def _update_boss_positions(self, dt):
        dist = math.hypot(self.x, self.y)
        if dist > 20:
            pull = 38 + self.difficulty * 7
            self.vx -= (self.x / dist) * pull * dt
            self.vy -= (self.y / dist) * pull * dt

        self.x += self.vx * dt
        self.y += self.vy * dt

        left, right = -260, 260
        top, bottom = -170, 170
        if self.x < left:
            self.x = left
            self.vx = abs(self.vx) * 0.9
        elif self.x > right:
            self.x = right
            self.vx = -abs(self.vx) * 0.9

        if self.y < top:
            self.y = top
            self.vy = abs(self.vy) * 0.9
        elif self.y > bottom:
            self.y = bottom
            self.vy = -abs(self.vy) * 0.9

        if abs(self.x) < 30:
            self.vx += random.choice([-1, 1]) * 12 * dt
        if abs(self.y) < 30:
            self.vy += random.choice([-1, 1]) * 12 * dt

        self.vx = max(-160, min(160, self.vx))
        self.vy = max(-140, min(140, self.vy))

        orbit_speed = (0.85 + self.difficulty * 0.22) * self.pattern["speed"]
        alive_parts = []
        for i, part in enumerate(self.parts):
            if not part.get("alive", True):
                continue
            angle = part["angle"] + (dt * orbit_speed * (1.25 + i * 0.15))
            part["angle"] = angle
            part["x"] = self.x + math.cos(angle) * part["radius"]
            part["y"] = self.y + math.sin(angle) * part["radius"]
            alive_parts.append(part)
        self.parts = alive_parts

    def _spawn_boss_projectiles(self):
        if self.level < 2:
            return

        level_scale = max(0, self.level - 2)
        alive_parts = max(1, sum(1 for part in self.parts if part.get("alive", True)))
        lost_parts = max(0, self.count - alive_parts)

        if self.level >= 99:
            level_scale = 0
            lost_parts = max(0, lost_parts - 1)

        if self.attack_style == "burst":
            shots = max(2, 4 + level_scale * 2 - lost_parts)
            if self.level >= 99:
                shots = max(2, shots - 1)
            spread = math.tau / shots
            speed = (95 + self.difficulty * 14) * 0.74 if self.level >= 99 else 95 + self.difficulty * 14
            for i in range(shots):
                angle = i * spread + random.uniform(-0.2, 0.2)
                self.projectiles.append({
                    "x": self.x,
                    "y": self.y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed,
                    "life": 2.4 + max(0, 5 - self.level) * 0.25,
                    "radius": 7,
                    "kind": "burst",
                })

        elif self.attack_style == "shards":
            shots = max(3, 6 + level_scale * 3 - lost_parts)
            if self.level >= 99:
                shots = max(3, shots - 2)
            speed = (100 + self.difficulty * 18) * 0.75 if self.level >= 99 else 100 + self.difficulty * 18
            for i in range(shots):
                angle = (i / shots) * math.tau + random.uniform(-0.12, 0.12)
                self.projectiles.append({
                    "x": self.x,
                    "y": self.y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed,
                    "life": 2.7 + max(0, 5 - self.level) * 0.3,
                    "radius": 6,
                    "kind": "shards",
                })

        elif self.attack_style == "storm":
            shots = max(4, 8 + level_scale * 4 - lost_parts)
            if self.level >= 99:
                shots = max(4, shots - 3)
            speed = (105 + self.difficulty * 20) * 0.72 if self.level >= 99 else 105 + self.difficulty * 20
            for i in range(shots):
                angle = random.uniform(0, math.tau)
                self.projectiles.append({
                    "x": self.x,
                    "y": self.y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed,
                    "life": 3.0 + max(0, 5 - self.level) * 0.35,
                    "radius": 7,
                    "kind": "storm",
                })

        else:  # pulse
            shots = max(3, 5 + level_scale * 2 - lost_parts)
            if self.level >= 99:
                shots = max(3, shots - 2)
            speed = (85 + self.difficulty * 16) * 0.7 if self.level >= 99 else 85 + self.difficulty * 16
            for i in range(shots):
                angle = (i / shots) * math.tau + math.pi / 2
                self.projectiles.append({
                    "x": self.x,
                    "y": self.y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed,
                    "life": 3.3 + max(0, 5 - self.level) * 0.35,
                    "radius": 9,
                    "kind": "pulse",
                })

        if self.level >= 6 and self.level < 99:
            extra = max(0, min(12, 2 + self.level - 6) - lost_parts)
            for _ in range(extra):
                angle = random.uniform(0, math.tau)
                speed = 120 + self.difficulty * 25
                self.projectiles.append({
                    "x": self.x,
                    "y": self.y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed,
                    "life": 2.5,
                    "radius": 6,
                    "kind": "homing",
                })

    def update(self, dt, drone_x, drone_y, crosshair_x, crosshair_y):
        self.flash_timer = max(0, self.flash_timer - dt)

        if self.is_boss:
            self._update_boss_positions(dt)
            self.attack_timer -= dt
            if self.attack_timer <= 0:
                self._spawn_boss_projectiles()
                if self.level >= 99:
                    self.attack_timer = 2.0
                else:
                    self.attack_timer = max(0.8, 2.4 - self.level * 0.16)

            for projectile in self.projectiles[:]:
                if projectile.get("kind") == "homing":
                    dx = drone_x - projectile["x"]
                    dy = drone_y - projectile["y"]
                    dist = max(1.0, math.hypot(dx, dy))
                    steer = (90 + self.difficulty * 18) * dt
                    projectile["vx"] += (dx / dist) * steer
                    projectile["vy"] += (dy / dist) * steer
                    speed = math.hypot(projectile["vx"], projectile["vy"])
                    max_speed = 160 + self.difficulty * 10
                    if speed > max_speed:
                        projectile["vx"] = (projectile["vx"] / speed) * max_speed
                        projectile["vy"] = (projectile["vy"] / speed) * max_speed

                projectile["x"] += projectile["vx"] * dt
                projectile["y"] += projectile["vy"] * dt
                projectile["life"] -= dt
                if projectile["life"] <= 0:
                    self.projectiles.remove(projectile)

            # Keep boss projectiles inside arena bounds.
            for projectile in self.projectiles:
                if abs(projectile["x"]) > 520:
                    projectile["vx"] = -math.copysign(projectile["vx"], projectile["x"])
                if abs(projectile["y"]) > 330:
                    projectile["vy"] = -math.copysign(projectile["vy"], projectile["y"])
            return

        self.direction_timer -= dt
        self.dodge_timer -= dt
        self.dodge_time_left -= dt

        self.ai_decision_timer -= dt
        if self.ai_decision_timer <= 0:
            self.ai.request_decision(self.level, self.x, self.y, drone_x, drone_y)
            self.ai_decision_timer = max(0.25, random.uniform(0.9, 1.6) - self.level * 0.08)

        # Pick a new heading a few times a second (not every frame) and keep it.
        if self.direction_timer <= 0:
            ai_x, ai_y = self.ai.direction
            randomness = min(0.85, 0.18 + max(0, self.level - 1) * 0.08)
            angle = random.uniform(0, math.tau)
            move_x = ai_x * (1.0 - randomness) + math.cos(angle) * randomness
            move_y = ai_y * (1.0 - randomness) + math.sin(angle) * randomness
            length = math.hypot(move_x, move_y) or 1.0
            self.wander_x, self.wander_y = move_x / length, move_y / length
            self.wander_speed = self.base_speed * random.uniform(0.65, 1.10 + self.level * 0.025)
            self.direction_timer = random.uniform(0.3, 0.7)

        if self.dodge_time_left <= 0:
            self.vx = self.wander_x * self.wander_speed
            self.vy = self.wander_y * self.wander_speed

        dx = self.x - crosshair_x
        dy = self.y - crosshair_y
        if math.hypot(dx, dy) < 100 + self.level * 8 and self.dodge_timer <= 0:
            if random.random() < self.dodge_strength:
                angle = math.atan2(dy, dx) + random.choice([-1, 1]) * math.pi / 2
                speed = self.base_speed * (1.1 + self.level * 0.035)
                self.vx = math.cos(angle) * speed
                self.vy = math.sin(angle) * speed
                self.dodge_time_left = 0.22
                self.dodge_timer = max(0.3, 0.75 - self.level * 0.045)

        self.x += self.vx * dt
        self.y += self.vy * dt

        left, right = -480, 480
        top, bottom = -285, 285

        if self.x < left:
            self.x = left
            self.vx = abs(self.vx)
            self.wander_x = abs(self.wander_x)
        elif self.x > right:
            self.x = right
            self.vx = -abs(self.vx)
            self.wander_x = -abs(self.wander_x)

        if self.y < top:
            self.y = top
            self.vy = abs(self.vy)
            self.wander_y = abs(self.wander_y)
        elif self.y > bottom:
            self.y = bottom
            self.vy = -abs(self.vy)
            self.wander_y = -abs(self.wander_y)

        self.parts = [{"x": self.x, "y": self.y, "radius": 22}]

    def hit(self, damage, target_part=None):
        if self.is_boss:
            if target_part is not None:
                target_part["hp"] -= damage
                if target_part["hp"] <= 0:
                    target_part["alive"] = False
                    self.parts = [part for part in self.parts if part.get("alive", True)]
                else:
                    target_part["alive"] = True
                self.flash_timer = 0.15
            else:
                for part in self.parts:
                    if part["alive"]:
                        target_part = part
                        break
                if target_part is not None:
                    target_part["hp"] -= damage
                    if target_part["hp"] <= 0:
                        target_part["alive"] = False
                        self.parts = [part for part in self.parts if part.get("alive", True)]
                    else:
                        target_part["alive"] = True
                    self.flash_timer = 0.15

            self.hp = sum(part["hp"] for part in self.parts if part["alive"])
        else:
            self.hp -= damage
            self.flash_timer = 0.15

    def is_dead(self):
        if self.is_boss:
            return not any(part["alive"] for part in self.parts)
        return self.hp <= 0

# ------------------------------------------------------------
# Main game class
# ------------------------------------------------------------

class Game:
    def __init__(self):
        self.reset()

    def reset(self):
        self.state = "menu"
        self.level = 1
        self.menu_selection = 0
        self.leaderboard = load_leaderboard()
        self.player_name = getattr(self, "player_name", "PLAYER")
        self.score_logged = False
        self.name_editing = True

        self.drone_max_hp = 100
        self.drone_hp = 100

        self.final_boss_unlocked = False
        self.final_boss_defeated = False

        self.sphero = None
        self.time_left = 120.0

        # Simulated first-person camera orientation.
        self.look_x = 0.0
        self.look_y = 0.0
        self.aim_x = 0.0
        self.aim_y = 0.0
        self.move_x = 0.0
        self.move_y = 0.0

        self.shoot_cooldown = 0.0
        self.message = ""
        self.message_timer = 0.0

        self.questions_correct = 0
        self.question_mistakes = 0
        self.pending_health_penalty = 0
        self.pending_level_heal = 0
        self.current_question = None
        self.question_pool = []
        self.selected_answer = None
        self.question_feedback = ""

        self.upgrades = []
        self.available_upgrades = []
        self.selected_upgrade = None

        # Weapons: unlocked list and currently equipped weapon name
        self.unlocked_weapons = [WEAPONS[0][0]]  # BASIC unlocked by default
        self.equipped_weapon = WEAPONS[0][0]

        self.shield_active = False
        self.ai_scan_timer = 0.0
        self.scan_cooldown = 0.0
        self.paused = False

        self.shot_flash = 0.0
        self.damage_flash = 0.0
        self.cinematic_timer = 0.0
        self.background_phase = 0.0
        self.score = 0
        self._menu_hover_index = None
        self._upgrade_hover_index = None
        self._equip_hover_index = None
        self._question_hover_index = None

    def record_run_score(self):
        """Save the final outcome to the leaderboard once per run."""
        if self.score_logged or self.score <= 0:
            return

        self.score_logged = True
        leaderboard = load_leaderboard()
        leaderboard.append({"name": self.player_name[:12].upper() or "PLAYER", "score": int(self.score)})
        save_leaderboard(leaderboard)
        self.leaderboard = load_leaderboard()

    def update_player_name(self, event):
        """Handle keyboard input for editing the player name on the menu."""
        if event.key == pygame.K_BACKSPACE:
            if self.player_name and self.player_name.upper() != "PLAYER":
                self.player_name = self.player_name[:-1]
            elif self.player_name.upper() == "PLAYER":
                self.player_name = ""
            if not self.player_name.strip():
                self.player_name = "PLAYER"
            return

        if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_TAB):
            return

        if event.unicode and event.unicode.isprintable():
            char = event.unicode
            if char in ("\n", "\r"):
                return

            cleaned = char.strip()
            if not cleaned:
                return

            # If the placeholder is still active, replace it on first real input.
            if self.player_name.upper() == "PLAYER" and self.player_name.strip() == "PLAYER":
                self.player_name = ""

            if len(self.player_name) < 12:
                self.player_name += char

        self.player_name = self.player_name[:12].upper()
        if not self.player_name.strip():
            self.player_name = "PLAYER"

    def enemy_damage(self):
        """Regular enemies hit a bit harder while boss pressure stays unchanged."""
        capped_level = self.sphero.difficulty if self.sphero and self.level == 99 else min(self.level, 12)

        if self.sphero and getattr(self.sphero, "is_boss", False):
            base = 2 + capped_level // 3
            if self.level == 99:
                return max(1, base - 1)
            return max(1, base)

        return max(1, 3 + capped_level // 3)

    def set_menu_mode(self, index):
        self.menu_selection = index % 2

    def open_tracker(self):
        """Leave the simulator for the real Sphero BOLT + drone page."""
        if sys.platform == "emscripten":
            import platform
            platform.window.location.href = TRACKER_URL
        else:
            self.message = "Hardware mode runs in the browser: see README"
            self.message_timer = 4.0

    def start_selected_mode(self):
        if self.menu_selection == 1:
            self.open_tracker()
            return
        self.level = 1
        self.upgrades = []
        self.available_upgrades = []
        self.selected_upgrade = None
        self.final_boss_unlocked = False
        self.final_boss_defeated = False
        self.pending_health_penalty = 0
        self.pending_level_heal = 0
        self.questions_correct = 0
        self.question_mistakes = 0
        self.current_question = None
        self.question_pool = []
        self.selected_answer = None
        self.question_feedback = ""
        self.drone_max_hp = 100
        self.drone_hp = 100
        self.score = 0
        self.score_logged = False
        self.unlocked_weapons = [WEAPONS[0][0]]
        self.equipped_weapon = WEAPONS[0][0]
        self.shield_active = False
        self.ai_scan_timer = 0.0
        self.start_level()

    def start_level(self):
        # Wrong-answer penalties are applied immediately and permanently when a
        # question is missed, so there is no delayed level-start deduction.
        self.pending_health_penalty = 0

        # Carry the player's current health forward, then apply the level-clear
        # bonus once before the next level begins.
        if self.pending_level_heal > 0:
            self.drone_hp = min(self.drone_max_hp, self.drone_hp + self.pending_level_heal)
            self.pending_level_heal = 0

        self.state = "playing"
        self.sphero = Sphero(self.level)
        self.time_left = 120.0
        self.shoot_cooldown = 0
        self.message = f"LEVEL {self.level} - HUNT THE SPHERO"
        self.message_timer = 2.4
        self.selected_upgrade = None
        self.shield_active = "SHIELD" in self.upgrades
        self.ai_scan_timer = 0
        self.scan_cooldown = 0
        self.look_x = 0.0
        self.look_y = 0.0
        self.aim_x = 0.0
        self.aim_y = 0.0

        # Keep the player's remaining health instead of resetting to full every level.

        # Apply weapon-specific cooldown if needed (ensure cooldown not negative)
        # (no-op here, kept for future extensibility)

    def start_final_boss(self):
        self.final_boss_unlocked = True
        self.level = 99
        self.state = "playing"
        self.sphero = Sphero(99)
        self.time_left = 180.0
        self.shoot_cooldown = 0
        self.message = "FINAL BOSS - CORE SPHERO"
        self.message_timer = 2.8
        self.selected_upgrade = None
        self.shield_active = "SHIELD" in self.upgrades
        self.ai_scan_timer = 0
        self.cinematic_timer = 2.8
        self.look_x = 0.0
        self.look_y = 0.0
        self.aim_x = 0.0
        self.aim_y = 0.0
        # Preserve current HP for the final boss rather than resetting to full.

    def start_questions(self):
        self.state = "questions"
        self.questions_correct = 0
        self.question_mistakes = 0
        self.selected_answer = None
        self.question_feedback = ""
        self.question_pool = random.sample(QUESTIONS, len(QUESTIONS))
        self.current_question = 0

    def next_question(self):
        self.selected_answer = None
        self.question_feedback = ""

    def question_answer(self, answer_index):
        if self.selected_answer is not None:
            return

        question = self.question_pool[self.current_question]
        self.selected_answer = answer_index

        if answer_index == question["correct"]:
            self.questions_correct += 1
            self.question_feedback = "CORRECT!"
            if self.questions_correct >= 3:
                self.pending_health_penalty = 0
                self.state = "upgrade"
                self.choose_upgrades()
        else:
            self.question_mistakes += 1
            self.pending_health_penalty = 0
            self.drone_max_hp = max(40, self.drone_max_hp - 10)
            self.drone_hp = min(self.drone_hp, self.drone_max_hp)
            self.question_feedback = "INCORRECT - MAX HP -10 (PERMANENT)"

    def choose_upgrades(self):
        # Show all upgrades not already owned. If many are owned, show a selection
        # of remaining upgrades.
        remaining = [u for u in UPGRADES if u[0] not in self.upgrades]
        random.shuffle(remaining)
        self.available_upgrades = remaining[:5]

        if not self.available_upgrades:
            self.final_boss_unlocked = True
            self.state = "between_levels"
            self.message = "ALL UPGRADES UNLOCKED! FINAL BOSS READY"
            self.message_timer = 2.5

    def select_upgrade(self, index):
        if not (0 <= index < len(self.available_upgrades)):
            return

        name, description = self.available_upgrades[index]
        self.selected_upgrade = name

        if name not in self.upgrades:
            self.upgrades.append(name)

        # Some upgrades unlock weapons
        if name == "DOUBLE SHOT":
            # DOUBLE_SHOT gives a shotgun-like weapon
            if "SHOTGUN" not in self.unlocked_weapons:
                self.unlocked_weapons.append("SHOTGUN")
        if name == "TARGET LOCK":
            # TARGET_LOCK unlocks PIERCING
            if "PIERCING" not in self.unlocked_weapons:
                self.unlocked_weapons.append("PIERCING")
        if name == "RAPID FIRE":
            # RAPID FIRE unlocks BASIC improvements but also SNIPER for variety
            if "SNIPER" not in self.unlocked_weapons:
                self.unlocked_weapons.append("SNIPER")

        if name == "HEALTH +25":
            self.drone_max_hp += 25
            self.drone_hp = self.drone_max_hp

        if len(self.upgrades) >= len(UPGRADES):
            self.final_boss_unlocked = True
            self.state = "between_levels"
            self.message = "ALL UPGRADES ACQUIRED! FINAL BOSS UNLOCKED"
            self.message_timer = 2.5
            return

        self.state = "between_levels"
        self.message = f"UPGRADE EQUIPPED: {name}"
        self.message_timer = 2.0
        # After selecting upgrade, allow player to equip weapon before next level
        self.state = "equip_weapon"

    def fire(self):
        if self.state != "playing":
            return

        if self.shoot_cooldown > 0:
            return

        # Determine weapon stats from equipped weapon
        weapon = next((w for w in WEAPONS if w[0] == self.equipped_weapon), None)
        if weapon is None:
            weapon = WEAPONS[0]

        wname, wstats = weapon

        # Apply upgrades that affect cooldown/aim
        rapid = "RAPID FIRE" in self.upgrades
        base_cd = wstats.get("cooldown", 0.45)
        self.shoot_cooldown = max(0.05, (base_cd * (0.6 if rapid else 1.0)))
        self.shot_flash = 0.08

        # Aim radius: weapon base, modified by TARGET LOCK
        aim_radius = wstats.get("aim_radius", 60)
        if "TARGET LOCK" in self.upgrades:
            aim_radius = max(aim_radius, 115)

        if INPUT_MODE == "touch":
            aim_radius += 25          # a thumb stick is less precise than a mouse

        # The cursor is the actual aiming reticle, so shot checks are based on
        # the mouse position translated into arena/world coordinates.
        if self.sphero.is_boss:
            target_parts = [part for part in self.sphero.parts if part["alive"]]
            part_to_hit = None
            best_distance = None
            for part in target_parts:
                dist = math.hypot(part["x"] - self.aim_x, part["y"] - self.aim_y)
                if dist <= aim_radius and (best_distance is None or dist < best_distance):
                    best_distance = dist
                    part_to_hit = part

            hit = part_to_hit is not None
            if hit:
                hit_part = part_to_hit
        else:
            distance = math.hypot(
                self.sphero.x - self.aim_x,
                self.sphero.y - self.aim_y
            )
            hit = distance <= aim_radius
            hit_part = None

        if hit:
            # Resolve damage based on weapon type
            if wname == "SHOTGUN":
                pellets = wstats.get("pellets", 3)
                hits = 0
                for _ in range(pellets):
                    # shotgun pellets have independent chance to hit based on spread
                    spread_chance = 0.55 + 0.1 * (self.level - 1)
                    if random.random() < spread_chance:
                        hits += 1
                damage = hits * wstats.get("damage", 1)
            else:
                damage = wstats.get("damage", 1)

            # Double-shot upgrade doubles damage if not shotgun (avoid stacking weirdness)
            if "DOUBLE SHOT" in self.upgrades and wname != "SHOTGUN":
                damage *= 2

            if damage <= 0:
                self.message = "PELLETS MISSED"
                self.message_timer = 0.3
                return

            self.sphero.hit(damage, target_part=hit_part)

            # Score modifications
            score_mult = 1
            if wname == "PIERCING":
                score_mult = 1.5

            self.score += int(100 * damage * score_mult)
            self.message = "DIRECT HIT!"
            self.message_timer = 0.45

            if self.sphero.is_dead():
                self.score += self.level * 500
                self.pending_level_heal = 10
                if self.final_boss_unlocked and self.level == 99:
                    self.final_boss_defeated = True
                    self.record_run_score()
                    self.state = "win_screen"
                    self.message = "FINAL BOSS DEFEATED!"
                    self.message_timer = 2.0
                else:
                    self.start_questions()
        else:
            self.message = "MISS"
            self.message_timer = 0.25

    def scan(self):
        if "AI SCAN" in self.upgrades and self.scan_cooldown <= 0:
            self.ai_scan_timer = 2.5
            self.scan_cooldown = SCAN_COOLDOWN

    def update(self, dt):
        if self.paused:
            return

        self.message_timer = max(0, self.message_timer - dt)
        self.shoot_cooldown = max(0, self.shoot_cooldown - dt)
        self.shot_flash = max(0, self.shot_flash - dt)
        self.damage_flash = max(0, self.damage_flash - dt)
        self.ai_scan_timer = max(0, self.ai_scan_timer - dt)
        self.scan_cooldown = max(0, self.scan_cooldown - dt)
        self.cinematic_timer = max(0, self.cinematic_timer - dt)
        self.background_phase += dt

        if self.state == "playing":
            self.time_left -= dt

            # Move simulated first-person camera/aim.
            self.look_x = max(-500, min(500, self.look_x + self.move_x * 230 * dt))
            self.look_y = max(-305, min(305, self.look_y + self.move_y * 230 * dt))

            mouse_x, mouse_y = pygame.mouse.get_pos() if INPUT_MODE == "mouse" else (WIDTH // 2, HEIGHT // 2)
            self.aim_x = self.look_x + (mouse_x - WIDTH // 2) / 0.65
            self.aim_y = self.look_y + (mouse_y - HEIGHT // 2) / 0.55
            self.aim_x = max(-500, min(500, self.aim_x))
            self.aim_y = max(-305, min(305, self.aim_y))

            self.sphero.update(
                dt,
                0,
                0,
                self.aim_x,
                self.aim_y
            )

            for projectile in self.sphero.projectiles[:]:
                px = projectile["x"]
                py = projectile["y"]
                if math.hypot(px - self.aim_x, py - self.aim_y) < 18:
                    damage = self.enemy_damage()
                    if self.shield_active:
                        damage = max(1, damage // 2)
                    self.drone_hp -= damage
                    self.damage_flash = 0.18
                    self.sphero.projectiles.remove(projectile)
                    if self.drone_hp <= 0:
                        self.record_run_score()
                        self.state = "game_over"
                        break

            # The Sphero can "attack" if it gets close to the cursor aim point.
            distance = math.hypot(self.sphero.x - self.aim_x,
                                  self.sphero.y - self.aim_y)

            attack_distance = 65 + self.sphero.difficulty * 4
            if distance < attack_distance and random.random() < dt * (0.45 + self.sphero.difficulty * 0.07):
                damage = self.enemy_damage()
                if self.shield_active:
                    damage = max(1, damage // 2)

                self.drone_hp -= damage
                self.damage_flash = 0.18

                if self.drone_hp <= 0:
                    self.record_run_score()
                    self.state = "game_over"

            if self.time_left <= 0 and self.state == "playing":
                self.time_left = 0
                self.record_run_score()
                self.state = "level_failed"

    def draw_background(self):
        # Subtle sci-fi arena backdrop with calmer motion.
        t = self.background_phase
        horizon = HEIGHT // 2 - 35

        screen.fill((10, 16, 24))
        pygame.draw.rect(screen, (18, 26, 36), (0, 0, WIDTH, horizon))
        pygame.draw.rect(screen, (26, 32, 38), (0, horizon, WIDTH, HEIGHT - horizon))

        glow_band = pygame.Surface((WIDTH, horizon), pygame.SRCALPHA)
        pygame.draw.rect(glow_band, (70, 145, 255, 18), (0, 0, WIDTH, horizon))
        screen.blit(glow_band, (0, 0))

        scan_offset = int((t * 90) % 100)
        for y in range(0, horizon, 18):
            yy = (y + scan_offset) % (horizon + 20)
            pygame.draw.line(screen, (30, 42, 58), (0, yy), (WIDTH, yy), 1)

        centre_x = WIDTH // 2
        floor_y = horizon
        for offset in range(-700, 701, 100):
            pygame.draw.line(
                screen,
                (44, 50, 58),
                (centre_x, floor_y),
                (centre_x + offset, HEIGHT),
                1,
            )

        for y in [horizon + 40, horizon + 100, horizon + 180, horizon + 270]:
            line_surf = pygame.Surface((WIDTH, 1), pygame.SRCALPHA)
            line_surf.fill((30, 38, 45, 110))
            screen.blit(line_surf, (0, y))

        for x_edge, side in ((70, -1), (WIDTH - 70, 1)):
            pygame.draw.line(screen, (92, 100, 110), (x_edge, horizon), (x_edge + side * 25, HEIGHT), 2)

        for i in range(8):
            px = (i * 120 + int(t * 18)) % WIDTH
            py = ((i * 59 + int(t * 28)) % (HEIGHT - 80)) + 20
            pygame.draw.circle(screen, (80, 180, 255) if i % 2 == 0 else (120, 230, 180), (px, py), 2)

    def project_sphero(self):
        # Convert world difference from aim direction to screen position.
        dx = self.sphero.x - self.look_x
        dy = self.sphero.y - self.look_y

        # Scale into a first-person-ish display.
        sx = WIDTH // 2 + int(dx * 0.65)
        sy = HEIGHT // 2 + int(dy * 0.55)

        distance = max(40, math.hypot(dx, dy))
        radius = int(max(10, min(65, 19000 / distance)))

        return sx, sy, radius

    def draw_sphero(self):
        pulse = 1.0 + 0.08 * math.sin(self.background_phase * 8)
        if self.sphero.is_boss:
            intro_scale = 1.0 + max(0, (2.8 - self.cinematic_timer)) * 0.12 if self.level == 99 else 1.0
            for part in self.sphero.parts:
                dx = part["x"] - self.look_x
                dy = part["y"] - self.look_y
                sx = WIDTH // 2 + int(dx * 0.65)
                sy = HEIGHT // 2 + int(dy * 0.55)
                radius = int(max(12, min(34, 19000 / max(40, math.hypot(dx, dy)))) * intro_scale)

                if -150 < sx < WIDTH + 150 and -150 < sy < HEIGHT + 150:
                    aura_r = int(radius * 1.35 * pulse)
                    pygame.draw.circle(screen, (80, 170, 255), (sx, sy), aura_r, 2)
                    if self.ai_scan_timer > 0:
                        pygame.draw.circle(screen, CYAN, (sx, sy), radius + 12, 3)

                    if self.cinematic_timer > 0 and self.level == 99:
                        pygame.draw.circle(screen, (255, 170, 80), (sx, sy), radius + 12, 2)

                    body_colour = RED if self.sphero.flash_timer <= 0 else WHITE
                    pygame.draw.circle(screen, (15, 15, 18), (sx + 3, sy + 4), radius + 2)
                    pygame.draw.circle(screen, body_colour, (sx, sy), radius)
                    pygame.draw.arc(screen, (130, 200, 255), (sx - radius, sy - radius, radius * 2, radius * 2), 0.2, math.pi * 1.3, max(2, radius // 8))

            for projectile in self.sphero.projectiles:
                px = WIDTH // 2 + int((projectile["x"] - self.look_x) * 0.65)
                py = HEIGHT // 2 + int((projectile["y"] - self.look_y) * 0.55)
                if -80 < px < WIDTH + 80 and -80 < py < HEIGHT + 80:
                    kind = projectile.get("kind", "burst")
                    if kind == "homing":
                        colour = PURPLE
                        accent = CYAN
                    elif kind == "storm":
                        colour = CYAN
                        accent = BLUE
                    elif kind == "shards":
                        colour = YELLOW
                        accent = ORANGE
                    elif kind == "pulse":
                        colour = RED
                        accent = WHITE
                    else:
                        colour = ORANGE
                        accent = YELLOW
                    pygame.draw.circle(screen, colour, (px, py), projectile["radius"])
                    pygame.draw.circle(screen, accent, (px, py), max(2, projectile["radius"] // 2))

            draw_text(self.sphero.boss_name, SMALL, WHITE, WIDTH // 2, HEIGHT // 2 - 120, center=True)
            return

        sx, sy, radius = self.project_sphero()

        if -100 < sx < WIDTH + 100 and -100 < sy < HEIGHT + 100:
            if self.ai_scan_timer > 0:
                pygame.draw.circle(screen, CYAN, (sx, sy), radius + 12, 3)

            body_colour = RED if self.sphero.flash_timer <= 0 else WHITE
            aura_r = int(radius * 1.3 * pulse)
            pygame.draw.circle(screen, (80, 170, 255), (sx, sy), aura_r, 2)

            pygame.draw.circle(screen, (15, 15, 18), (sx + 3, sy + 4), radius + 2)
            pygame.draw.circle(screen, body_colour, (sx, sy), radius)

            pygame.draw.arc(
                screen,
                CYAN,
                (sx - radius, sy - radius, radius * 2, radius * 2),
                0.2,
                math.pi * 1.3,
                max(2, radius // 8),
            )

            draw_text("SPHERO BOLT", SMALL, WHITE,
                      sx, sy - radius - 25, center=True)

    def draw_crosshair(self):
        if self.state != "playing" and INPUT_MODE != "mouse":
            return
        if self.state == "playing":
            cx = WIDTH // 2 + int((self.aim_x - self.look_x) * 0.65)
            cy = HEIGHT // 2 + int((self.aim_y - self.look_y) * 0.55)
        else:
            cx, cy = pygame.mouse.get_pos()

        colour = GREEN
        if self.shot_flash > 0:
            colour = YELLOW

        size = 14
        gap = 7

        pygame.draw.line(screen, colour, (cx - size, cy), (cx - gap, cy), 3)
        pygame.draw.line(screen, colour, (cx + gap, cy), (cx + size, cy), 3)
        pygame.draw.line(screen, colour, (cx, cy - size), (cx, cy - gap), 3)
        pygame.draw.line(screen, colour, (cx, cy + gap), (cx, cy + size), 3)
        pygame.draw.circle(screen, colour, (cx, cy), 3)

    def draw_menu_cursor(self):
        if INPUT_MODE != "mouse":
            return
        x, y = pygame.mouse.get_pos()
        if self.state == "questions":
            cursor_colour = GREEN
        elif self.state == "upgrade":
            cursor_colour = CYAN
        else:
            cursor_colour = ORANGE
        outline = (15, 22, 30)

        points = [
            (x, y),
            (x + 20, y + 14),
            (x + 12, y + 14),
            (x + 22, y + 42),
            (x + 11, y + 30),
            (x + 7, y + 58),
            (x + 2, y + 46),
            (x + 4, y + 20),
        ]

        pygame.draw.polygon(screen, outline, points, 0)
        pygame.draw.polygon(screen, cursor_colour, [(px, py) for px, py in points], 0)
        pygame.draw.line(screen, (255, 255, 255), (x + 1, y + 2), (x + 9, y + 10), 2)

    def draw_leaderboard_panel(self, x, y, width, height, title="TOP SCORES"):
        panel = pygame.Rect(x, y, width, height)
        pygame.draw.rect(screen, (16, 20, 28), panel, border_radius=18)
        pygame.draw.rect(screen, CYAN, panel, 2, border_radius=18)

        header = pygame.Rect(panel.x + 14, panel.y + 12, panel.width - 28, 34)
        pygame.draw.rect(screen, (26, 36, 42), header, border_radius=10)
        draw_text(title, FONT, YELLOW, header.x + 12, header.y + 5)

        entries = self.leaderboard if self.leaderboard else [{"name": "NO SCORES", "score": 0}]
        for i, entry in enumerate(entries[:5]):
            row_y = panel.y + 62 + i * 42
            row = pygame.Rect(panel.x + 10, row_y, panel.width - 20, 30)
            pygame.draw.rect(screen, (20, 28, 36), row, border_radius=8)
            draw_text(f"{i + 1}.", SMALL, CYAN, row.x + 10, row.y + 5)
            draw_text(f"{entry['name']}", SMALL, WHITE, row.x + 42, row.y + 5)
            draw_text(f"{entry['score']}", SMALL, GREEN, row.right - 60, row.y + 5)

        if len(entries) < 5:
            for i in range(len(entries), 5):
                row_y = panel.y + 62 + i * 42
                row = pygame.Rect(panel.x + 10, row_y, panel.width - 20, 30)
                pygame.draw.rect(screen, (20, 28, 36), row, border_radius=8)
                draw_text(f"{i + 1}.", SMALL, GREY, row.x + 10, row.y + 5)
                draw_text("---", SMALL, GREY, row.x + 42, row.y + 5)
                draw_text("0", SMALL, GREY, row.right - 60, row.y + 5)

    def draw_hud(self):
        # Top HUD with layered cyber panels.
        top_panel = pygame.Rect(0, 0, WIDTH, 80)
        pygame.draw.rect(screen, (10, 18, 26), top_panel)
        pygame.draw.rect(screen, (32, 175, 255), (0, 78, WIDTH, 2))
        pygame.draw.rect(screen, (255, 120, 80), (0, 80, WIDTH, 1))

        level_label = "FINAL BOSS" if self.level == 99 else f"LEVEL {self.level}"
        draw_text(level_label, FONT, WHITE, 25, 18)

        mins = int(self.time_left) // 60
        secs = int(self.time_left) % 60
        timer_colour = RED if self.time_left <= 20 else WHITE
        draw_text(f"TIME {mins:02d}:{secs:02d}", FONT, timer_colour, 165, 18)

        draw_text(f"SCORE {self.score}", FONT, YELLOW, 350, 18)

        upgrade_text = ", ".join(self.upgrades) if self.upgrades else "NONE"
        draw_text("UPGRADES:", SMALL, WHITE, 590, 10)
        if len(upgrade_text) > 28:
            upgrade_text = f"{len(self.upgrades)} OF {len(UPGRADES)} UNLOCKED"
        draw_text(upgrade_text, SMALL, CYAN, 590, 38)
        draw_text("WEAPON:", SMALL, WHITE, 880, 10)
        draw_text(self.equipped_weapon, SMALL, ORANGE, 880, 38)

        # Bottom HUD.
        panel_y = HEIGHT - 105
        pygame.draw.rect(screen, (8, 14, 22), (0, panel_y, WIDTH, 105))
        pygame.draw.line(screen, (90, 200, 255), (0, panel_y), (WIDTH, panel_y), 2)

        draw_bar(
            25, panel_y + 18, 270, 28,
            self.drone_hp, self.drone_max_hp,
            GREEN if self.drone_hp > self.drone_max_hp * 0.3 else RED,
            "DRONE HP",
        )

        draw_bar(
            320, panel_y + 18, 270, 28,
            self.sphero.hp, self.sphero.max_hp,
            RED, "SPHERO HP",
        )

        if self.sphero.is_boss:
            alive_parts = sum(1 for part in self.sphero.parts if part["alive"])
            draw_text(f"ENEMY: {self.sphero.boss_name}", SMALL, YELLOW, 610, panel_y + 15)
            draw_text(f"PARTS: {alive_parts}/{self.sphero.total_parts}", SMALL, CYAN, 610, panel_y + 35)

        if INPUT_MODE == "pad":
            draw_text("STICKS = MOVE     A / RT = SHOOT     X = SCAN     START = PAUSE", SMALL, WHITE, 25, panel_y + 62)
        elif INPUT_MODE == "mouse":
            draw_text("WASD / ARROWS = MOVE", SMALL, WHITE, 25, panel_y + 62)
            draw_text("SPACE / CLICK = SHOOT   P = PAUSE", SMALL, WHITE, 300, panel_y + 62)

        status = "SHIELD ACTIVE" if self.shield_active else "SHIELD INACTIVE"
        draw_text(status, SMALL, CYAN if self.shield_active else GREY,
                  760, panel_y + 62)

        if "AI SCAN" in self.upgrades:
            if self.ai_scan_timer > 0:
                scan_text = "AI SCAN ACTIVE"
            elif self.scan_cooldown > 0:
                scan_text = f"SCAN IN {math.ceil(self.scan_cooldown)}s"
            else:
                scan_text = {"pad": "X = AI SCAN", "touch": "AI SCAN AUTO"}.get(INPUT_MODE, "Q = AI SCAN")
            draw_text(scan_text, SMALL, CYAN, 850, panel_y + 20)

        if self.sphero is not None:
            if self.sphero.is_boss:
                status = f"BOSS MODE: {self.sphero.attack_style.upper()}"
            else:
                status = f"SPHERO AI: {self.sphero.ai.behaviour}"
            draw_text(status, SMALL, PURPLE, 700, panel_y + 82)

    def draw_message(self):
        if self.message_timer > 0 and self.message:
            draw_text(self.message, BIG, YELLOW,
                      WIDTH // 2, 105, center=True)

    def draw_menu(self):
        screen.fill(BLACK)

        draw_text("DRONE VS SPHERO", TITLE, CYAN, WIDTH // 2, 90, center=True)
        draw_text("CYBERSECURITY TRAINING - BROWSER EDITION", FONT, WHITE, WIDTH // 2, 150, center=True)

        mission_box = pygame.Rect(90, 180, 620, 420)
        pygame.draw.rect(screen, (18, 24, 32), mission_box, border_radius=18)
        pygame.draw.rect(screen, CYAN, mission_box, 2, border_radius=18)

        draw_text("MISSION", BIG, YELLOW, mission_box.centerx, 208, center=True)

        mission = (
            "Use the drone to find and hit the AI-controlled Sphero BOLT. "
            "Destroy it before the 2-minute timer ends. "
            "After each victory, answer 3 cybersecurity questions correctly "
            "to unlock an upgrade for the next level."
        )
        draw_wrapped_text(mission, FONT, WHITE, pygame.Rect(mission_box.x + 28, mission_box.y + 72, mission_box.width - 56, 180), 8)

        opts = [
            ("1. Simulator", "Touch, mouse, keyboard or gamepad"),
            ("2. Real BOLT + Drone", "Track a real Sphero BOLT with your drone"),
        ]

        opt_h = 74
        spacing = 12
        start_y = mission_box.y + 240
        self._menu_option_rects = []

        for i, (title, desc) in enumerate(opts):
            w = mission_box.width - 40
            h = opt_h
            x = mission_box.x + 20
            y = start_y + i * (h + spacing)
            rect = pygame.Rect(x, y, w, h)
            self._menu_option_rects.append((rect, i))

            shadow = pygame.Surface((w + 8, h + 8), pygame.SRCALPHA)
            pygame.draw.rect(shadow, (0, 0, 0, 100), (4, 4, w, h), border_radius=14)
            screen.blit(shadow, (x - 4, y - 4))

            bg = pygame.Surface((w, h))
            top_col = (28, 34, 40)
            bot_col = (22, 26, 30)
            for row in range(h):
                t = row / max(1, h - 1)
                col = (
                    int(top_col[0] * (1 - t) + bot_col[0] * t),
                    int(top_col[1] * (1 - t) + bot_col[1] * t),
                    int(top_col[2] * (1 - t) + bot_col[2] * t),
                )
                pygame.draw.line(bg, col, (0, row), (w, row))

            mouse_over = getattr(self, "_menu_hover_index", None) == i
            if i == self.menu_selection or mouse_over:
                pygame.draw.rect(bg, (38, 56, 40), (0, 0, w, h), border_radius=14)
                screen.blit(bg, (x, y))
                border_col = GREEN if i == self.menu_selection else CYAN
                pygame.draw.rect(screen, border_col, rect, 4, border_radius=14)
            else:
                pygame.draw.rect(bg, (26, 32, 38), (0, 0, w, h), border_radius=14)
                screen.blit(bg, (x, y))
                pygame.draw.rect(screen, (45, 70, 90), rect, 2, border_radius=14)

            icon_r = 22
            icon_cx = rect.x + 46
            icon_cy = rect.y + h // 2
            pygame.draw.circle(screen, (18, 24, 28), (icon_cx + 3, icon_cy + 3), icon_r + 3)
            pygame.draw.circle(screen, CYAN if i == self.menu_selection else GREY, (icon_cx, icon_cy), icon_r)
            draw_text(str(i + 1), SMALL, (8, 12, 18), icon_cx, icon_cy, center=True)

            draw_text(title, FONT, WHITE if (i == self.menu_selection or mouse_over) else (200, 210, 215), rect.x + 92, rect.y + 12)
            draw_text(desc, SMALL, (170, 178, 186), rect.x + 92, rect.y + 42)

        name_box = NAME_RECT
        glow = pygame.Surface((name_box.width + 12, name_box.height + 12), pygame.SRCALPHA)
        pygame.draw.rect(glow, (96, 214, 255, 70), (6, 6, name_box.width, name_box.height), border_radius=20)
        screen.blit(glow, (name_box.x - 6, name_box.y - 6))
        pygame.draw.rect(screen, (20, 28, 36), name_box, border_radius=16)
        pygame.draw.rect(screen, CYAN, name_box, 2, border_radius=16)
        draw_text("PLAYER NAME", SMALL, YELLOW, name_box.x + 12, name_box.y + 10)
        draw_text(self.player_name.upper(), FONT, WHITE, name_box.x + 14, name_box.y + 32)

        self.draw_leaderboard_panel(750, 190, 260, 340)

        instr_y = 620
        draw_text({"touch": "Tap a mode to start", "pad": "D-pad or stick to choose, A to start"}.get(INPUT_MODE, "UP / DOWN to choose, ENTER or click to start"), FONT, GREEN, WIDTH // 2, instr_y, center=True)
        draw_text("Tap the name box to change your name" if INPUT_MODE != "mouse" else "Type a name before starting (BACKSPACE clears it)", SMALL, GREY, WIDTH // 2, instr_y + 30, center=True)
        if self.message_timer > 0 and self.message:
            draw_text(self.message, SMALL, RED, WIDTH // 2, instr_y + 54, center=True)

        self.draw_crosshair()

    def draw_questions(self):
        screen.fill((9, 14, 22))

        draw_text("CYBERSECURITY CHALLENGE", TITLE, CYAN,
                  WIDTH // 2, 65, center=True)
        draw_text(
            f"Correct answers: {self.questions_correct}/3",
            FONT,
            GREEN,
            WIDTH // 2,
            125,
            center=True,
        )

        q = self.question_pool[self.current_question]

        panel = pygame.Rect(100, 165, WIDTH - 200, 410)
        pygame.draw.rect(screen, DARK_GREY, panel, border_radius=15)
        pygame.draw.rect(screen, CYAN, panel, 2, border_radius=15)

        draw_wrapped_text(
            q["question"],
            BIG,
            WHITE,
            pygame.Rect(140, 200, WIDTH - 280, 90),
            8,
        )

        y = 300
        answer_rects = []
        self._question_answer_rects = []

        for i, answer in enumerate(q["answers"]):
            rect = pygame.Rect(145, y, WIDTH - 290, 55)
            answer_rects.append(rect)
            self._question_answer_rects.append((rect, i))

            hovered = getattr(self, "_question_hover_index", None) == i
            colour = (50, 60, 72)
            border = GREY

            if self.selected_answer is not None:
                if i == q["correct"]:
                    colour = (30, 110, 65)
                    border = GREEN
                elif i == self.selected_answer:
                    colour = (130, 45, 45)
                    border = RED
            elif hovered:
                colour = (58, 78, 98)
                border = CYAN

            pygame.draw.rect(screen, colour, rect, border_radius=8)
            pygame.draw.rect(screen, border, rect, 2, border_radius=8)
            draw_text(answer, FONT, WHITE, rect.x + 15, rect.y + 13)

            y += 65

        self.draw_menu_cursor()

        if self.question_feedback:
            feedback_colour = GREEN if self.questions_correct and self.selected_answer == q["correct"] else RED
            draw_text(
                self.question_feedback,
                FONT,
                feedback_colour,
                WIDTH // 2,
                605,
                center=True,
            )

            if self.selected_answer is not None:
                if self.selected_answer == q["correct"]:
                    if self.questions_correct < 3:
                        draw_text(
                            f"{press_word()} for the next question",
                            SMALL,
                            WHITE,
                            WIDTH // 2,
                            640,
                            center=True,
                        )
                else:
                    draw_text(
                        f"{press_word()} to try the question again",
                        SMALL,
                        WHITE,
                        WIDTH // 2,
                        640,
                        center=True,
                    )

        return answer_rects

    def equip_weapon_choice(self, index):
        # Equip by index in WEAPONS if owned
        if not (0 <= index < len(WEAPONS)):
            return
        name = WEAPONS[index][0]
        if name in self.unlocked_weapons:
            self.equipped_weapon = name
            self.message = f"EQUIPPED: {name}"
            self.message_timer = 1.4

    def draw_upgrade(self):
        screen.fill((10, 12, 20))

        penalty_text = "WRONG ANSWERS COST 10 MAX HP PERMANENTLY"

        draw_text("UPGRADE UNLOCKED", TITLE, YELLOW,
                  WIDTH // 2, 70, center=True)
        draw_text(
            "You answered 3 cybersecurity questions correctly.",
            FONT,
            WHITE,
            WIDTH // 2,
            135,
            center=True,
        )
        if penalty_text:
            draw_text(
                penalty_text,
                FONT,
                RED,
                WIDTH // 2,
                175,
                center=True,
            )
        draw_text(
            "Choose ONE upgrade for the next level:",
            FONT,
            CYAN,
            WIDTH // 2,
            210,
            center=True,
        )

        self._upgrade_option_rects = []
        y = 245
        for i, (name, description) in enumerate(self.available_upgrades):
            rect = pygame.Rect(120, y, WIDTH - 240, 68)
            self._upgrade_option_rects.append((rect, i))

            hovered = getattr(self, "_upgrade_hover_index", None) == i
            fill = (55, 66, 84) if hovered else DARK_GREY
            pygame.draw.rect(screen, fill, rect, border_radius=10)
            pygame.draw.rect(screen, CYAN if hovered else (90, 110, 130), rect, 2, border_radius=10)

            draw_text(f"{i + 1}", BIG, YELLOW, rect.x + 25, rect.y + 10)
            draw_text(name, FONT, WHITE, rect.x + 80, rect.y + 8)
            draw_text(description, SMALL, GREY, rect.x + 80, rect.y + 38)

            y += 78

        draw_text("Pick an upgrade: tap, click, keys 1-5, or D-pad + A", FONT, GREEN,
                  WIDTH // 2, 635, center=True)
        self.draw_menu_cursor()

    def draw_equip_screen(self):
        screen.fill((8, 10, 14))
        draw_text("EQUIP WEAPON", TITLE, CYAN, WIDTH // 2, 70, center=True)
        draw_text("Choose a weapon to equip for the next level:", FONT, WHITE, WIDTH // 2, 130, center=True)
        draw_text("LOCKED WEAPONS CANNOT BE USED UNTIL YOU UNLOCK THEM THROUGH UPGRADES.", SMALL, RED, WIDTH // 2, 160, center=True)

        self._equip_option_rects = []
        y = 190
        for i, (name, stats) in enumerate(WEAPONS):
            owned = name in self.unlocked_weapons
            rect = pygame.Rect(140, y, WIDTH - 280, 68)
            self._equip_option_rects.append((rect, i))

            hovered = getattr(self, "_equip_hover_index", None) == i
            fill = (58, 75, 96) if hovered and owned else (DARK_GREY if owned else (35, 35, 40))
            pygame.draw.rect(screen, fill, rect, border_radius=10)
            pygame.draw.rect(screen, CYAN if (owned and hovered) else (CYAN if owned else GREY), rect, 2, border_radius=10)

            draw_text(f"{i + 1}", BIG, YELLOW, rect.x + 25, rect.y + 10)
            draw_text(name, FONT, WHITE if owned else GREY, rect.x + 80, rect.y + 8)
            draw_text(stats.get("desc", ""), SMALL, GREY, rect.x + 80, rect.y + 38)

            if owned:
                if name == self.equipped_weapon:
                    draw_text("EQUIPPED", SMALL, GREEN, rect.right - 120, rect.y + 22)
            else:
                draw_text("LOCKED", SMALL, RED, rect.right - 120, rect.y + 22)

            y += 78

        self._equip_option_rects.append((EQUIP_RECT, len(WEAPONS)))
        draw_button(EQUIP_RECT, "CONTINUE", self._equip_hover_index == len(WEAPONS))
        draw_text("Pick an unlocked weapon, then CONTINUE", SMALL, GREY, WIDTH // 2, 620, center=True)
        self.draw_menu_cursor()

    def draw_between_levels(self):
        screen.fill(BLACK)

        if self.final_boss_unlocked and not self.final_boss_defeated:
            draw_text("FINAL BOSS READY", TITLE, RED,
                      WIDTH // 2, 145, center=True)
            draw_text("All upgrades acquired. The Core Sphero has awakened.", BIG, WHITE,
                      WIDTH // 2, 230, center=True)
            draw_button(EQUIP_RECT, "EQUIP WEAPON")
            draw_text(f"{press_word()} to face the final boss.", FONT, CYAN,
                      WIDTH // 2, 330, center=True)
            draw_text("Fight with your fully upgraded defence suite.", SMALL, GREY,
                      WIDTH // 2, 380, center=True)
            return

        if self.level >= 8:
            draw_text("MISSION COMPLETE", TITLE, GREEN,
                      WIDTH // 2, 145, center=True)
            draw_text("You defeated the Sphero BOLT.", BIG, WHITE,
                      WIDTH // 2, 230, center=True)
            draw_text(f"Final score: {self.score}", FONT, YELLOW,
                      WIDTH // 2, 290, center=True)
            draw_text(f"{press_word()} to return to the menu.", FONT, CYAN,
                      WIDTH // 2, 390, center=True)
            return

        draw_text(f"LEVEL {self.level} COMPLETE!", TITLE, GREEN,
                  WIDTH // 2, 130, center=True)

        if self.selected_upgrade:
            draw_text(
                f"Upgrade: {self.selected_upgrade}",
                BIG,
                CYAN,
                WIDTH // 2,
                220,
                center=True,
            )

        draw_text(
            f"Next: LEVEL {self.level + 1}",
            FONT,
            WHITE,
            WIDTH // 2,
            300,
            center=True,
        )
        draw_text("The next boss may be a dual orb, triad, quad core or barrage boss",
                  FONT, GREY, WIDTH // 2, 340, center=True)
        draw_text("with extra health and screen hazards.",
                  FONT, GREY, WIDTH // 2, 370, center=True)
        draw_text(
            f"{press_word()} to start the next level.",
            FONT,
            GREEN,
            WIDTH // 2,
            440,
            center=True,
        )

        draw_button(EQUIP_RECT, "EQUIP WEAPON")

    def draw_win_screen(self):
        screen.fill((8, 18, 16))
        draw_text("YOU WIN!", TITLE, GREEN,
                  WIDTH // 2, 150, center=True)
        draw_text("The Core Sphero has been defeated.", BIG, WHITE,
                  WIDTH // 2, 235, center=True)
        draw_text(f"Final score: {self.score}", FONT, YELLOW,
                  WIDTH // 2, 300, center=True)
        draw_text("All cybersecurity upgrades were secured.", FONT, CYAN,
                  WIDTH // 2, 355, center=True)
        draw_text(f"{press_word()} to return to the menu.", FONT, GREEN,
                  WIDTH // 2, 430, center=True)
        self.draw_leaderboard_panel(230, 470, 640, 170, "LEADERBOARD")

    def draw_failed(self):
        screen.fill((25, 8, 10))
        draw_text("TIME UP", TITLE, RED,
                  WIDTH // 2, 145, center=True)
        draw_text(
            f"You did not destroy the Sphero on Level {self.level}.",
            BIG,
            WHITE,
            WIDTH // 2,
            230,
            center=True,
        )
        draw_text(
            f"{press_word()} to return to the menu.",
            FONT,
            YELLOW,
            WIDTH // 2,
            335,
            center=True,
        )
        self.draw_leaderboard_panel(230, 430, 640, 170, "LEADERBOARD")

    def draw_game_over(self):
        screen.fill((25, 8, 10))
        draw_text("DRONE DESTROYED", TITLE, RED,
                  WIDTH // 2, 145, center=True)
        draw_text(
            f"Level {self.level} failed.",
            BIG,
            WHITE,
            WIDTH // 2,
            230,
            center=True,
        )
        draw_text(
            f"{press_word()} to return to the menu.",
            FONT,
            YELLOW,
            WIDTH // 2,
            335,
            center=True,
        )
        self.draw_leaderboard_panel(230, 430, 640, 170, "LEADERBOARD")

    def draw(self, controls=None):
        if self.state == "menu":
            self.draw_menu()

        elif self.state == "playing":
            self.draw_background()
            if self.cinematic_timer > 0 and self.sphero and self.sphero.is_boss:
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                alpha = int(120 * (self.cinematic_timer / 2.8))
                overlay.fill((255, 120, 40, alpha))
                screen.blit(overlay, (0, 0))
            self.draw_sphero()
            self.draw_crosshair()
            self.draw_hud()
            self.draw_message()

            if self.damage_flash > 0:
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((255, 0, 0, 55))
                screen.blit(overlay, (0, 0))

            if self.paused:
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 170))
                screen.blit(overlay, (0, 0))
                draw_text("PAUSED", TITLE, CYAN, WIDTH // 2, 280, center=True)
                draw_button(RESUME_RECT, "RESUME (P / A)", True)
                draw_button(MENU_RECT, "MAIN MENU (M / B)")

        elif self.state == "questions":
            self.draw_questions()

        elif self.state == "upgrade":
            self.draw_upgrade()

        elif self.state == "between_levels":
            self.draw_between_levels()
        elif self.state == "equip_weapon":
            self.draw_equip_screen()

        elif self.state == "level_failed":
            self.draw_failed()

        elif self.state == "game_over":
            self.draw_game_over()

        elif self.state == "win_screen":
            self.draw_win_screen()

        if controls:
            controls.draw_overlay()
        pygame.display.flip()

# ------------------------------------------------------------
# Input handling and browser main loop (Pygbag / WebAssembly)
# ------------------------------------------------------------

def confirm(game):
    """ENTER / controller A / tap: move on from the current screen."""
    if game.state == "menu":
        game.start_selected_mode()
    elif game.state == "questions":
        if game.selected_answer is None:
            return
        q = game.question_pool[game.current_question]
        if game.selected_answer == q["correct"]:
            if game.questions_correct < 3:
                game.current_question += 1
                game.next_question()
        else:
            game.next_question()
    elif game.state == "between_levels":
        if game.final_boss_unlocked and not game.final_boss_defeated:
            game.start_final_boss()
        else:
            game.level += 1
            game.start_level()
    elif game.state == "equip_weapon":
        game.state = "between_levels"
    elif game.state in ("level_failed", "game_over", "win_screen"):
        game.reset()


def back(game):
    """ESC never closes the game: in a browser that just freezes the page."""
    if game.state == "playing":
        game.paused = not game.paused
    elif game.state == "equip_weapon":
        game.state = "between_levels"
    elif game.state in ("level_failed", "game_over", "win_screen"):
        game.reset()


def quit_run(game):
    game.record_run_score()
    game.reset()


def prompt_name(game):
    """Phones have no keyboard inside a canvas, so use the browser's text box."""
    if sys.platform != "emscripten":
        return
    try:
        import platform
        name = platform.window.prompt("Player name (12 letters max)", game.player_name)
        if name is not None and str(name) not in ("null", "undefined"):
            game.player_name = str(name).strip()[:12].upper() or "PLAYER"
    except Exception:
        pass


def handle_key(game, event):
    if event.key == pygame.K_ESCAPE:
        back(game)
    elif game.state == "menu":
        if event.key in (pygame.K_UP, pygame.K_DOWN):
            game.set_menu_mode(game.menu_selection + 1)
        elif event.key == pygame.K_RETURN:
            game.start_selected_mode()
        elif event.key in (pygame.K_1, pygame.K_2):
            game.set_menu_mode(event.key - pygame.K_1)
        elif event.key == pygame.K_BACKSPACE or (event.unicode and event.unicode.isprintable()):
            game.update_player_name(event)
    elif game.state == "playing":
        if event.key == pygame.K_p:
            game.paused = not game.paused
        elif game.paused:
            if event.key == pygame.K_m:
                quit_run(game)
        elif event.key == pygame.K_SPACE:
            game.fire()
        elif event.key == pygame.K_q:
            game.scan()
    elif event.key == pygame.K_RETURN:
        confirm(game)
    elif game.state == "questions":
        if pygame.K_1 <= event.key <= pygame.K_4:
            game.question_answer(event.key - pygame.K_1)
    elif game.state == "upgrade":
        if pygame.K_1 <= event.key <= pygame.K_5:
            game.select_upgrade(event.key - pygame.K_1)
    elif game.state == "between_levels":
        if event.key == pygame.K_TAB:
            game.state = "equip_weapon"
    elif game.state == "equip_weapon":
        if pygame.K_1 <= event.key <= pygame.K_4:
            choose(game, event.key - pygame.K_1)


# Screens made of clickable rows: state -> (rect list, hover attribute)
CLICKABLE = {
    "menu": ("_menu_option_rects", "_menu_hover_index"),
    "questions": ("_question_answer_rects", "_question_hover_index"),
    "upgrade": ("_upgrade_option_rects", "_upgrade_hover_index"),
    "equip_weapon": ("_equip_option_rects", "_equip_hover_index"),
}


def option_at(game, pos):
    if game.state not in CLICKABLE:
        return None
    for rect, index in getattr(game, CLICKABLE[game.state][0], []):
        if rect.collidepoint(pos):
            return index
    return None


def choose(game, index):
    if game.state == "menu":
        game.set_menu_mode(index)
        game.start_selected_mode()
    elif game.state == "questions":
        game.question_answer(index)
    elif game.state == "upgrade":
        game.select_upgrade(index)
    elif game.state == "equip_weapon":
        if index >= len(WEAPONS):
            game.state = "between_levels"
        elif WEAPONS[index][0] in game.unlocked_weapons:
            game.equip_weapon_choice(index)
        else:
            game.message = "WEAPON LOCKED"
            game.message_timer = 1.1


def handle_click(game, pos):
    """A mouse click or tap anywhere except the in-game touch controls."""
    if game.state == "playing":
        if game.paused:
            if RESUME_RECT.collidepoint(pos):
                game.paused = False
            elif MENU_RECT.collidepoint(pos):
                quit_run(game)
        else:
            game.fire()
    elif game.state == "menu" and NAME_RECT.collidepoint(pos):
        prompt_name(game)
    elif game.state == "questions" and game.selected_answer is not None:
        confirm(game)
    elif game.state == "between_levels":
        if EQUIP_RECT.collidepoint(pos):
            game.state = "equip_weapon"
        else:
            confirm(game)
    elif game.state in ("level_failed", "game_over", "win_screen"):
        confirm(game)
    else:
        index = option_at(game, pos)
        if index is not None:
            choose(game, index)


class Controls:
    """Turns mouse, keyboard, touch and gamepad events into game actions."""
    LOCK = 0.35     # pause after a screen change, so a fast tap cannot answer by accident

    def __init__(self, game):
        self.game = game
        self.pads = {}
        self.cursor = 0
        self.lock = 0.0
        self.last_state = game.state
        self.stick_finger = None
        self.stick = (0.0, 0.0)
        self.fire_fingers = set()
        self.last_touch = -10.0
        self.clock = 0.0
        self.stick_was = 0

    def use(self, mode):
        global INPUT_MODE
        INPUT_MODE = mode

    def release(self):
        self.stick_finger = None
        self.stick = (0.0, 0.0)
        self.fire_fingers.clear()

    def screen_changed(self):
        if self.game.state != self.last_state:
            self.last_state = self.game.state
            self.lock = self.LOCK
            self.cursor = 0
            self.release()
            for _, hover in CLICKABLE.values():
                setattr(self.game, hover, None)

    def move_stick(self, pos):
        dx = (pos[0] - STICK_CENTRE[0]) / (STICK_RADIUS * 0.75)
        dy = (pos[1] - STICK_CENTRE[1]) / (STICK_RADIUS * 0.75)
        length = math.hypot(dx, dy)
        if length > 1:
            dx, dy = dx / length, dy / length
        self.stick = (dx, dy) if length > 0.15 else (0.0, 0.0)

    def finger_down(self, finger, pos):
        game = self.game
        self.use("touch")
        self.last_touch = self.clock
        if self.lock > 0:
            return
        if game.state != "playing" or game.paused:
            handle_click(game, pos)
        elif math.dist(pos, PAUSE_CENTRE) <= PAUSE_RADIUS * 1.6:
            game.paused = True
            self.release()
        elif math.dist(pos, FIRE_CENTRE) <= FIRE_RADIUS * 1.35:
            self.fire_fingers.add(finger)
            game.fire()
        elif math.dist(pos, STICK_CENTRE) <= STICK_RADIUS * 1.7:
            self.stick_finger = finger
            self.move_stick(pos)

    def pad_button(self, button):
        game = self.game
        self.use("pad")
        if game.state == "playing":
            if button == 9:
                game.paused = not game.paused
            elif game.paused:
                if button == 0:
                    game.paused = False
                elif button == 1:
                    quit_run(game)
            elif button in (0, 5, 7):
                game.fire()
            elif button == 2:
                game.scan()
            return
        if self.lock > 0:
            return
        if button in (12, 14):
            self.navigate(-1)
        elif button in (13, 15):
            self.navigate(1)
        elif game.state == "menu":
            if button in (0, 9):
                game.start_selected_mode()
        elif game.state == "questions" and game.selected_answer is not None:
            if button in (0, 9):
                confirm(game)
                self.cursor = 0      # start each question on the first answer
        elif game.state in CLICKABLE:
            if button == 0:
                choose(game, self.cursor)
            elif button in (1, 9) and game.state == "equip_weapon":
                game.state = "between_levels"
        elif button in (0, 9):
            confirm(game)
        elif button == 3 and game.state == "between_levels":
            game.state = "equip_weapon"

    def navigate(self, step):
        game = self.game
        if game.state == "menu":
            game.set_menu_mode(game.menu_selection + step)
        elif game.state in CLICKABLE:
            rows = len(getattr(game, CLICKABLE[game.state][0], []))
            if rows:
                self.cursor = (self.cursor + step) % rows

    def process(self, event):
        game = self.game
        if event.type == pygame.KEYDOWN:
            self.use("mouse")
            handle_key(game, event)
        elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
            # Touches also arrive as fake mouse events: ignore those.
            if getattr(event, "touch", False) or self.clock - self.last_touch < 0.8:
                return
            self.use("mouse")
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and (self.lock <= 0 or game.state == "playing"):
                    handle_click(game, event.pos)
            elif game.state == "playing":
                if not game.paused:
                    game.look_x = max(-500, min(500, game.look_x + event.rel[0] * 1.4))
                    game.look_y = max(-305, min(305, game.look_y + event.rel[1] * 1.1))
            elif game.state in CLICKABLE:
                setattr(game, CLICKABLE[game.state][1], option_at(game, event.pos))
        elif event.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            pos = (event.x * WIDTH, event.y * HEIGHT)
            self.last_touch = self.clock
            if event.type == pygame.FINGERDOWN:
                self.finger_down(event.finger_id, pos)
            elif event.type == pygame.FINGERMOTION:
                if event.finger_id == self.stick_finger:
                    self.move_stick(pos)
            else:
                self.fire_fingers.discard(event.finger_id)
                if event.finger_id == self.stick_finger:
                    self.stick_finger, self.stick = None, (0.0, 0.0)
        elif event.type == pygame.JOYDEVICEADDED:
            pad = pygame.joystick.Joystick(event.device_index)
            self.pads[pad.get_instance_id()] = pad
        elif event.type == pygame.JOYDEVICEREMOVED:
            if self.pads.pop(event.instance_id, None) and game.state == "playing":
                game.paused = True
        elif event.type == pygame.JOYBUTTONDOWN:
            self.pad_button(event.button)
        elif event.type == pygame.JOYHATMOTION:
            x, y = event.value
            if x or y:
                self.use("pad")
                self.navigate(-1 if (y > 0 or x < 0) else 1)
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.release()
            if game.state == "playing":
                game.paused = True
        self.screen_changed()

    def axis(self, pad, number):
        if number >= pad.get_numaxes():
            return 0.0
        value = pad.get_axis(number)
        return value if abs(value) > PAD_DEADZONE else 0.0

    def step(self, dt):
        """Held inputs, applied once per frame."""
        game = self.game
        self.clock += dt
        self.lock = max(0.0, self.lock - dt)

        pad_x = pad_y = 0.0
        pad_fire = False
        for pad in self.pads.values():
            pad_x += self.axis(pad, 0) + self.axis(pad, 2)
            pad_y += self.axis(pad, 1) + self.axis(pad, 3)
            pad_fire = pad_fire or any(b < pad.get_numbuttons() and pad.get_button(b) for b in (0, 5, 7))
        if pad_x or pad_y:
            self.use("pad")

        if game.state == "playing" and not game.paused:
            keys = pygame.key.get_pressed()
            move_x = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
            move_y = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
            game.move_x = max(-1, min(1, move_x + pad_x + self.stick[0]))
            game.move_y = max(-1, min(1, move_y + pad_y + self.stick[1]))
            if self.fire_fingers or (pad_fire and INPUT_MODE == "pad"):
                game.fire()       # holding fires as fast as the weapon allows
            if INPUT_MODE == "touch":
                game.scan()
        else:
            # A stick flick moves the highlight in menus.
            direction = 1 if pad_y > 0.6 else -1 if pad_y < -0.6 else 0
            if direction and direction != self.stick_was and game.state != "playing":
                self.navigate(direction)
            self.stick_was = direction

        if INPUT_MODE == "pad" and game.state in CLICKABLE and game.state != "menu":
            setattr(game, CLICKABLE[game.state][1], self.cursor)

        game.update(dt)
        self.screen_changed()

    def draw_overlay(self):
        if INPUT_MODE == "touch" and self.game.state == "playing" and not self.game.paused:
            draw_touch_controls(self.stick, bool(self.fire_fingers))


async def main():
    game = Game()
    controls = Controls(game)
    if sys.platform == "emscripten":
        try:
            import platform
            if int(platform.window.navigator.maxTouchPoints) > 0:
                controls.use("touch")
        except Exception:
            pass
    running = True

    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                controls.process(event)
        controls.step(dt)
        game.draw(controls)
        await asyncio.sleep(0)  # Yield so the browser can render and handle input.


asyncio.run(main())
