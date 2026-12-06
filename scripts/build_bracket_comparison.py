"""Generate the 2026 CFP vs. fresh-start model bracket comparison graphic."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)

OFFICIAL_BYE = ["1  Georgia", "2  Utah", "3  Notre Dame", "4  Wake Forest"]
MODEL_BYE = ["1  Utah", "2  Georgia", "3  Wake Forest", "4  Notre Dame"]
OFFICIAL_GAMES = [
    ("5 Texas", "12 Boise State", "4 Wake Forest"),
    ("6 Tennessee", "11 Iowa", "3 Notre Dame"),
    ("7 Miami", "10 Texas Tech", "2 Utah"),
    ("8 BYU", "9 Indiana", "1 Georgia"),
]
MODEL_GAMES = [
    ("5 Texas Tech", "12 UTSA", "4 Notre Dame"),
    ("6 New Mexico", "11 Georgia Southern", "3 Wake Forest"),
    ("7 Tennessee", "10 Indiana", "2 Georgia"),
    ("8 Miami", "9 Iowa", "1 Utah"),
]

BG = "#F3F6FA"
INK = "#152536"
MUTED = "#536779"
OFFICIAL = "#173D68"
MODEL = "#117C80"
WHITE = "#FFFFFF"
LINE = "#D5DFE8"

fig = plt.figure(figsize=(16, 11), dpi=180, facecolor=BG)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 100)
ax.set_ylim(0, 100)
ax.axis("off")


def box(x, y, w, h, face, edge=None, radius=1.2, lw=1):
    patch = FancyBboxPatch((x, y), w, h,
                           boxstyle=f"round,pad=0.2,rounding_size={radius}",
                           facecolor=face, edgecolor=edge or face, linewidth=lw)
    ax.add_patch(patch)
    return patch


def draw_panel(x, accent, heading, subheading, byes, games):
    width, bottom, height = 46, 16, 69
    box(x, bottom, width, height, WHITE, LINE, radius=1.8, lw=1.1)
    box(x, bottom + height - 9.5, width, 9.5, accent, accent, radius=1.8)
    # Square off lower edge of the colored heading while preserving rounded top corners.
    ax.add_patch(plt.Rectangle((x, bottom + height - 9.5), width, 2.0,
                               facecolor=accent, edgecolor=accent, linewidth=0))
    ax.text(x + 2.1, 80.7, heading, color=WHITE, fontsize=16, weight="bold", va="center")
    ax.text(x + 2.1, 77.9, subheading, color="#E7F0F8", fontsize=9.4, va="center")

    ax.text(x + 2, 73.5, "FIRST-ROUND BYES", color=accent, fontsize=9.0, weight="bold", va="center")
    for idx, team in enumerate(byes):
        row, col = divmod(idx, 2)
        bx = x + 2 + col * 21.3
        by = 68.0 - row * 7.0
        box(bx, by, 19.5, 5.7, "#F4F7FA", LINE, radius=0.8, lw=0.7)
        seed, name = team.split("  ", 1)
        ax.text(bx + 1.1, by + 2.85, f"#{seed}", color=accent, fontsize=10, weight="bold", va="center")
        ax.text(bx + 4.1, by + 2.85, name, color=INK, fontsize=9.4, weight="semibold", va="center")

    ax.text(x + 2, 52.4, "FIRST ROUND  ·  HIGHER SEED HOSTS", color=accent,
            fontsize=9.0, weight="bold", va="center")
    for i, (high, low, qf) in enumerate(games):
        by = 45.8 - i * 8.0
        box(x + 2, by, 42, 6.7, WHITE, LINE, radius=0.8, lw=0.75)
        ax.text(x + 3.2, by + 4.25, high, color=INK, fontsize=10.1,
                weight="bold", va="center")
        ax.text(x + 23.0, by + 4.25, "vs.", color=MUTED, fontsize=8.6,
                weight="medium", va="center", ha="center")
        ax.text(x + 25.2, by + 4.25, low, color=INK, fontsize=10.1,
                weight="bold", va="center")
        ax.text(x + 3.2, by + 1.55, f"Winner advances to face No. {qf.split()[0]} {qf.split(' ', 1)[1]}",
                color=MUTED, fontsize=8.2, va="center")


draw_panel(3, OFFICIAL, "OFFICIAL CFP", "Committee selections  ·  final 2026 bracket", OFFICIAL_BYE, OFFICIAL_GAMES)
draw_panel(51, MODEL, "FRESH-START MODEL", "Current-season results only  ·  no winner picks", MODEL_BYE, MODEL_GAMES)

ax.text(3, 95.4, "2026 CFP BRACKET COMPARISON", color=INK, fontsize=22, weight="bold", va="center")
ax.text(3, 91.7, "Official committee bracket vs. our schedule-aware Elo model", color=MUTED, fontsize=12.5, va="center")

box(3, 7.0, 94, 6.2, "#E8EEF4", "#E8EEF4", radius=1.2)
ax.text(5, 10.1, "9 OF 12 TEAMS OVERLAP", color=INK, fontsize=11.2, weight="bold", va="center")
ax.text(30.5, 10.1, "CFP only: Texas · BYU · Boise State", color=OFFICIAL, fontsize=9.8, weight="semibold", va="center")
ax.text(65.1, 10.1, "Model only: New Mexico · Georgia Southern · UTSA", color=MODEL, fontsize=9.2, weight="semibold", va="center")

ax.text(3, 3.5,
        "Model cutoff: Dec. 6, 2026, noon ET  ·  1500 Elo start for every FBS team  ·  Scores and seeds are descriptive, not game predictions",
        color=MUTED, fontsize=8.0, va="center")
ax.text(97, 3.5, "Sources: CFP / ESPN · SportsDataverse", color=MUTED, fontsize=8.0, ha="right", va="center")

fig.savefig(OUT / "2026-cfp-vs-model.png", dpi=180, facecolor=BG)
fig.savefig(OUT / "2026-cfp-vs-model.svg", facecolor=BG)
print(OUT / "2026-cfp-vs-model.png")
print(OUT / "2026-cfp-vs-model.svg")
