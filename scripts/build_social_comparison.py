"""Create a portrait, social-ready 2026 CFP vs. model bracket comparison."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "2026-cfp-vs-model-social.png"

BG = "#F3F6FA"
INK = "#152536"
MUTED = "#536779"
OFFICIAL = "#173D68"
MODEL = "#117C80"
WHITE = "#FFFFFF"
LINE = "#D5DFE8"

OFFICIAL_BYE = ["#1 Georgia", "#2 Utah", "#3 Notre Dame", "#4 Wake Forest"]
MODEL_BYE = ["#1 Utah", "#2 Georgia", "#3 Wake Forest", "#4 Notre Dame"]
OFFICIAL_GAMES = [
    ("#5 Texas", "#12 Boise State", "#4 Wake Forest"),
    ("#6 Tennessee", "#11 Iowa", "#3 Notre Dame"),
    ("#7 Miami", "#10 Texas Tech", "#2 Utah"),
    ("#8 BYU", "#9 Indiana", "#1 Georgia"),
]
MODEL_GAMES = [
    ("#5 Texas Tech", "#12 UTSA", "#4 Notre Dame"),
    ("#6 New Mexico", "#11 Georgia Southern", "#3 Wake Forest"),
    ("#7 Tennessee", "#10 Indiana", "#2 Georgia"),
    ("#8 Miami", "#9 Iowa", "#1 Utah"),
]

fig = plt.figure(figsize=(8, 10), dpi=135, facecolor=BG)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 100)
ax.set_ylim(0, 125)
ax.axis("off")


def box(x, y, w, h, face, edge=None, radius=1.25, lw=0.9):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.18,rounding_size={radius}",
        facecolor=face, edgecolor=edge or face, linewidth=lw,
    )
    ax.add_patch(patch)
    return patch


def panel(bottom, accent, heading, subtitle, byes, games):
    x, width, height = 4, 92, 36.2
    top = bottom + height
    box(x, bottom, width, height, WHITE, LINE, radius=1.5, lw=1.0)
    box(x, top - 6.6, width, 6.6, accent, accent, radius=1.5)
    ax.add_patch(plt.Rectangle((x, top - 6.6), width, 1.2,
                               facecolor=accent, edgecolor=accent, linewidth=0))
    ax.text(x + 2.2, top - 2.15, heading, color=WHITE, fontsize=14.5,
            weight="bold", va="center")
    ax.text(x + 2.2, top - 4.65, subtitle, color="#E7F0F8",
            fontsize=8.2, va="center")

    ax.text(x + 2, top - 8.9, "BYES", color=accent, fontsize=7.7,
            weight="bold", va="center")
    chip_y, chip_h, gap = top - 14.5, 4.5, 0.8
    chip_w = (width - 4 - 3 * gap) / 4
    for idx, label in enumerate(byes):
        bx = x + 2 + idx * (chip_w + gap)
        box(bx, chip_y, chip_w, chip_h, "#F4F7FA", LINE, radius=0.7, lw=0.6)
        ax.text(bx + chip_w / 2, chip_y + chip_h / 2, label,
                color=INK, fontsize=7.2, weight="semibold", ha="center", va="center")

    ax.text(x + 2, top - 16.7, "FIRST ROUND  ·  HIGHER SEED HOSTS",
            color=accent, fontsize=7.5, weight="bold", va="center")
    tile_w, tile_h, col_gap = 43.55, 5.55, 0.9
    rows = [top - 23.7, top - 30.0]
    for i, (high, low, qf) in enumerate(games):
        row, col = divmod(i, 2)
        bx = x + 2 + col * (tile_w + col_gap)
        by = rows[row]
        box(bx, by, tile_w, tile_h, WHITE, LINE, radius=0.75, lw=0.65)
        ax.text(bx + 1.2, by + 3.65, f"{high}  vs.  {low}", color=INK,
                fontsize=7.45, weight="bold", va="center")
        ax.text(bx + 1.2, by + 1.35, f"Winner faces {qf}", color=MUTED,
                fontsize=6.7, va="center")


# Header
box(0, 100, 100, 25, INK, INK, radius=0)
ax.text(5, 117.5, "2026 CFP FIELD", color=WHITE, fontsize=23,
        weight="bold", va="center")
ax.text(5.2, 111.2, "Committee bracket vs. fresh-start model",
        color="#CAD6E1", fontsize=12.0, va="center")
box(5, 103.0, 43.5, 4.0, "#263F55", "#263F55", radius=0.7)
ax.text(7, 105.0, "SAME 12-TEAM FORMAT  ·  NO WINNER PICKS",
        color="#DDE8F0", fontsize=6.5, weight="bold", va="center")

panel(62.5, OFFICIAL, "OFFICIAL CFP", "Committee selections  ·  final 2026 bracket",
      OFFICIAL_BYE, OFFICIAL_GAMES)
panel(21.5, MODEL, "FRESH-START MODEL", "2026 results only  ·  every FBS team starts at 1500 Elo",
      MODEL_BYE, MODEL_GAMES)

# Field differences
box(4, 8.2, 92, 10.5, "#E8EEF4", "#E8EEF4", radius=1.1)
ax.text(7, 15.4, "9 OF 12 TEAMS OVERLAP", color=INK, fontsize=11.5,
        weight="bold", va="center")
ax.text(7, 11.4, "CFP only: Texas  ·  BYU  ·  Boise State",
        color=OFFICIAL, fontsize=8.0, weight="semibold", va="center")
ax.text(7, 8.9, "Model only: New Mexico  ·  Georgia Southern  ·  UTSA",
        color=MODEL, fontsize=7.75, weight="semibold", va="center")

ax.text(5, 5.25,
        "MODEL: 2026 game results, venue and score margin; no prior-year team ratings or school reputation.",
        color=MUTED, fontsize=6.1, va="center")
ax.text(5, 3.1,
        "Ratings and seeds are descriptive, not winner predictions. Cutoff: Dec. 6, 2026, noon ET.  Sources: CFP · SportsDataverse",
        color=MUTED, fontsize=5.6, va="center")

fig.savefig(OUT, dpi=135, facecolor=BG)
print(OUT)
