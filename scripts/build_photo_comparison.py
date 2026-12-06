"""Compose the social photo poster from the generated stadium image and bracket data."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
BACKGROUND = ASSETS / "2026-stadium-background.jpg"
OUT = ASSETS / "2026-cfp-photo-comparison.png"
W, H = 1080, 1350

NAVY = (9, 19, 32, 255)
WHITE = (255, 255, 255, 255)
MUTED = (218, 228, 237, 255)
GOLD = (255, 194, 70, 255)
BLUE = (30, 79, 132, 250)
TEAL = (13, 132, 132, 250)
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
REG = str(FONT_DIR / "DejaVuSans.ttf")
BOLD = str(FONT_DIR / "DejaVuSans-Bold.ttf")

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


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else REG, size=size)


def card(draw, xy, radius=24, fill=NAVY, outline=(255, 255, 255, 50), width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def panel(canvas, x, title, subtitle, accent, byes, games):
    y, w, h = 305, 475, 535
    # Soft shadow on a separate layer keeps the panel legible while preserving the photo.
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((x + 3, y + 8, x + w + 3, y + h + 8), radius=24,
                         fill=(0, 0, 0, 110))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(12)))
    draw = ImageDraw.Draw(canvas)
    card(draw, (x, y, x + w, y + h))
    draw.rounded_rectangle((x, y, x + w, y + 68), radius=24, fill=accent)
    draw.rectangle((x, y + 44, x + w, y + 68), fill=accent)
    draw.text((x + 22, y + 9), title, font=font(27, True), fill=WHITE)
    draw.text((x + 23, y + 43), subtitle, font=font(13), fill=(236, 244, 250, 255))

    draw.text((x + 22, y + 91), "FIRST-ROUND BYES", font=font(15, True), fill=GOLD)
    chip_w, chip_h, gap_x, gap_y = 207, 38, 13, 8
    for i, team in enumerate(byes):
        row, col = divmod(i, 2)
        cx = x + 20 + col * (chip_w + gap_x)
        cy = y + 116 + row * (chip_h + gap_y)
        draw.rounded_rectangle((cx, cy, cx + chip_w, cy + chip_h), radius=11,
                               fill=(32, 49, 67, 255), outline=(94, 119, 143, 255), width=1)
        draw.text((cx + 12, cy + chip_h / 2), team, font=font(17, True), fill=WHITE, anchor="lm")

    draw.text((x + 22, y + 214), "FIRST ROUND  ·  HIGHER SEED HOSTS",
              font=font(14, True), fill=GOLD)
    row_h, row_gap = 58, 8
    for i, (high, low, qf) in enumerate(games):
        ry = y + 242 + i * (row_h + row_gap)
        draw.rounded_rectangle((x + 18, ry, x + w - 18, ry + row_h), radius=12,
                               fill=(24, 38, 54, 255), outline=(79, 102, 125, 255), width=1)
        matchup = f"{high}  vs.  {low}"
        draw.text((x + 31, ry + 19), matchup, font=font(16, True), fill=WHITE, anchor="lm")
        draw.text((x + 31, ry + 43), f"Winner advances to face {qf}",
                  font=font(13), fill=MUTED, anchor="lm")


def main():
    bg = Image.open(BACKGROUND).convert("RGB")
    scale = max(W / bg.width, H / bg.height)
    bg = bg.resize((round(bg.width * scale), round(bg.height * scale)), Image.Resampling.LANCZOS)
    left = (bg.width - W) // 2
    top = (bg.height - H) // 2
    canvas = bg.crop((left, top, left + W, top + H)).convert("RGBA")

    # Darken and gently vignette the photograph for strong text contrast.
    overlay = Image.new("RGBA", (W, H), (4, 10, 19, 68))
    canvas.alpha_composite(overlay)
    grad = Image.new("RGBA", (W, 310), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for yy in range(310):
        alpha = int(176 * (1 - yy / 310) ** 1.15)
        gd.line((0, yy, W, yy), fill=(3, 9, 17, alpha))
    canvas.alpha_composite(grad, (0, 0))

    draw = ImageDraw.Draw(canvas)
    # Label and headline
    draw.rounded_rectangle((58, 49, 425, 91), radius=18, fill=(255, 194, 70, 245))
    draw.text((78, 70), "2026 CFP BRACKET COMPARISON", font=font(16, True),
              fill=(21, 31, 43, 255), anchor="lm")
    draw.text((58, 111), "WHO MADE THE CUT?", font=font(56, True), fill=WHITE,
              stroke_width=1, stroke_fill=(0, 0, 0, 100))
    draw.text((62, 188), "CFP committee vs. a fresh-start, schedule-aware model",
              font=font(23), fill=(235, 242, 248, 255))

    panel(canvas, 50, "OFFICIAL CFP", "COMMITTEE SELECTIONS", BLUE, OFFICIAL_BYE, OFFICIAL_GAMES)
    panel(canvas, 555, "OUR DATA MODEL", "2026 RESULTS ONLY  ·  NO PRIOR-YEAR RATINGS", TEAL,
          MODEL_BYE, MODEL_GAMES)

    draw = ImageDraw.Draw(canvas)
    # Main takeaway panel
    card(draw, (50, 867, 1030, 1083), radius=22, fill=(5, 15, 27, 224), outline=(255, 255, 255, 80))
    draw.text((78, 902), "9 OF 12 TEAMS OVERLAP", font=font(31, True), fill=WHITE)
    draw.rounded_rectangle((720, 883, 1000, 932), radius=19, fill=(255, 194, 70, 248))
    draw.text((860, 907), "TEXAS TECH  #10 → #5", font=font(16, True),
              fill=(21, 31, 43, 255), anchor="mm")
    draw.text((78, 956), "CFP ONLY:  Texas  ·  BYU  ·  Boise State", font=font(17, True), fill=(153, 199, 246, 255))
    draw.text((78, 991), "MODEL ONLY:  New Mexico  ·  Georgia Southern  ·  UTSA", font=font(17, True), fill=(114, 224, 212, 255))
    draw.text((78, 1045), "Which 12 would you take?", font=font(23, True), fill=GOLD)

    # Bottom method and sourcing strip
    draw.rounded_rectangle((50, 1191, 1030, 1310), radius=18,
                           fill=(5, 15, 27, 215), outline=(255, 255, 255, 45), width=1)
    draw.text((76, 1224), "FRESH START: all FBS teams begin at 1500 Elo. Ratings use 2026 game results, venue, and score margin.",
              font=font(14), fill=WHITE)
    draw.text((76, 1255), "Bracket only; no winners predicted. Cutoff: Dec. 6, 2026, noon ET.",
              font=font(14), fill=MUTED)
    draw.text((76, 1285), "Illustrative AI-generated stadium image · Sources: CFP bracket, SportsDataverse results",
              font=font(13), fill=MUTED)

    canvas.convert("RGB").save(OUT, quality=94, optimize=True)
    print(OUT)


if __name__ == "__main__":
    main()
