
import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont

# ==========================================
# CONFIGURATION
# ==========================================

USER = "aditi-2223"

BG = "#0D0D12"
PANEL = "#17151B"
PINK = "#D9A9C0"
LIGHT = "#F0C9DD"
MUTED = "#B8AEB7"
WHITE = "#EAE5EA"
DARK_PINK = "#A97991"

OUTPUT = "profile/snake-activity.gif"

WIDTH = 1100
HEIGHT = 260

CELL = 13
GAP = 5
GRID_X = 100
GRID_Y = 85

FRAMES = 72
FRAME_DURATION = 90

# ==========================================
# GITHUB API
# ==========================================

TOKEN = os.environ.get("GITHUB_TOKEN")

if not TOKEN:
    raise RuntimeError("GITHUB_TOKEN environment variable is missing.")


def get_contributions():

    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=364)

    query = f"""
    {{
      user(login: "{USER}") {{
        contributionsCollection(
          from: "{start.isoformat()}T00:00:00Z"
          to: "{today.isoformat()}T23:59:59Z"
        ) {{
          contributionCalendar {{
            totalContributions
            weeks {{
              contributionDays {{
                contributionCount
                date
              }}
            }}
          }}
        }}
      }}
    }}
    """

    payload = json.dumps({"query": query}).encode()

    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json"
        }
    )

    with urllib.request.urlopen(request) as response:
        result = json.loads(response.read())

    if "errors" in result:
        raise RuntimeError(result["errors"])

    user = result.get("data", {}).get("user")

    if not user:
        raise RuntimeError("Could not retrieve GitHub contribution data.")

    calendar = user["contributionsCollection"]["contributionCalendar"]

    return calendar


# ==========================================
# CONTRIBUTION DATA
# ==========================================

calendar = get_contributions()

weeks = calendar["weeks"]
total = calendar["totalContributions"]

columns = len(weeks)
rows = 7

# Create a complete 7-day matrix for every week.
# Missing days are filled with zero.
# Weekday positions are aligned correctly:
# Sunday = 0, Monday = 1, ..., Saturday = 6.

contributions = [
    [0] * rows
    for _ in weeks
]

for col, week in enumerate(weeks):

    for day in week["contributionDays"]:

        date = datetime.strptime(
            day["date"], "%Y-%m-%d"
        )

        row = (date.weekday() + 1) % 7

        contributions[col][row] = day["contributionCount"]


maximum = max(
    (count for week in contributions for count in week),
    default=1
)

maximum = max(maximum, 1)

# ==========================================
# CONTRIBUTION COLOURS
# ==========================================

LEVELS = [
    "#211C24",
    "#493342",
    "#795269",
    "#AD7C96",
    "#D9A9C0"
]


def contribution_colour(count):

    if count == 0:
        return LEVELS[0]

    ratio = count / maximum

    if ratio <= 0.25:
        return LEVELS[1]

    if ratio <= 0.50:
        return LEVELS[2]

    if ratio <= 0.75:
        return LEVELS[3]

    return LEVELS[4]


# ==========================================
# SNAKE MOVEMENT PATH
# ==========================================

# Snake moves through the calendar in a
# continuous back-and-forth pattern.

path = []

for row in range(rows):

    week_indices = (
        range(columns)
        if row % 2 == 0
        else range(columns - 1, -1, -1)
    )

    for col in week_indices:
        path.append((col, row))


# Identify contribution cells as food.

food_positions = {
    (col, row)
    for col in range(columns)
    for row in range(rows)
    if contributions[col][row] > 0
}


# ==========================================
# IMAGE SETTINGS
# ==========================================

os.makedirs("profile", exist_ok=True)

try:
    FONT = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13
    )
    SMALL_FONT = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10
    )
    TITLE_FONT = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17
    )
except OSError:
    FONT = ImageFont.load_default()
    SMALL_FONT = ImageFont.load_default()
    TITLE_FONT = ImageFont.load_default()


def cell_position(col, row):

    x = GRID_X + col * (CELL + GAP)
    y = GRID_Y + row * (CELL + GAP)

    return x, y


def draw_rounded_cell(draw, x, y, colour, radius=3):

    draw.rounded_rectangle(
        [x, y, x + CELL, y + CELL],
        radius=radius,
        fill=colour
    )


# ==========================================
# DRAW ONE ANIMATION FRAME
# ==========================================

def make_frame(frame_number):

    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)

    # Main card
    draw.rounded_rectangle(
        [10, 10, WIDTH - 10, HEIGHT - 10],
        radius=13,
        fill=PANEL,
        outline="#302630",
        width=1
    )

    # Heading
    draw.text(
        (32, 27),
        "A YEAR OF LITTLE WINS",
        font=TITLE_FONT,
        fill=PINK
    )

    draw.text(
        (32, 52),
        "My GitHub contribution journey",
        font=SMALL_FONT,
        fill=MUTED
    )

    # Contribution calendar
    for col in range(columns):

        for row in range(rows):

            x, y = cell_position(col, row)

            count = contributions[col][row]

            draw_rounded_cell(
                draw,
                x,
                y,
                contribution_colour(count)
            )

    # Weekday labels
    weekday_labels = ["Sun", "", "Tue", "", "Thu", "", "Sat"]

    for row, label in enumerate(weekday_labels):

        if label:
            draw.text(
                (GRID_X - 35, GRID_Y + row * (CELL + GAP)),
                label,
                font=SMALL_FONT,
                fill=MUTED
            )

    # Month labels
    previous_month = None

    for col, week in enumerate(weeks):

        if not week["contributionDays"]:
            continue

        first_day = week["contributionDays"][0]

        date = datetime.strptime(
            first_day["date"], "%Y-%m-%d"
        )

        if date.month != previous_month:

            draw.text(
                (GRID_X + col * (CELL + GAP), 68),
                date.strftime("%b"),
                font=SMALL_FONT,
                fill=MUTED
            )

            previous_month = date.month

    # Snake animation
    progress = frame_number * 2

    head_index = progress % len(path)

    # Body grows gradually, with a soft limit.
    body_length = min(9 + frame_number // 8, 22)

    snake_positions = []

    for segment in range(body_length):

        index = (head_index - segment) % len(path)
        snake_positions.append(path[index])

    # Draw snake body first.
    for segment, (col, row) in reversed(
        list(enumerate(snake_positions))
    ):

        x, y = cell_position(col, row)

        shade = max(0.55, 1 - segment * 0.035)

        colour = (
            int(217 * shade),
            int(169 * shade),
            int(192 * shade)
        )

        draw.rounded_rectangle(
            [x - 1, y - 1, x + CELL + 1, y + CELL + 1],
            radius=4,
            fill=colour
        )

    # Draw snake head
    head_col, head_row = snake_positions[0]
    hx, hy = cell_position(head_col, head_row)

    draw.rounded_rectangle(
        [hx - 2, hy - 2, hx + CELL + 2, hy + CELL + 2],
        radius=5,
        fill=LIGHT
    )

    # Tiny eyes
    draw.ellipse(
        [hx + 3, hy + 4, hx + 5, hy + 6],
        fill=BG
    )

    draw.ellipse(
        [hx + 9, hy + 4, hx + 11, hy + 6],
        fill=BG
    )

    # Small contribution summary
    draw.text(
        (32, 205),
        f"{total:,} contributions in the last year",
        font=FONT,
        fill=WHITE
    )

    draw.text(
        (WIDTH - 245, 205),
        "Less noise. More progress. ",
        font=SMALL_FONT,
        fill=MUTED
    )

    # Contribution intensity legend
    legend_x = WIDTH - 105

    for i, colour in enumerate(LEVELS):

        draw.rounded_rectangle(
            [
                legend_x + i * 17,
                230,
                legend_x + i * 17 + 12,
                242
            ],
            radius=3,
            fill=colour
        )

    draw.text(
        (32, 230),
        "A little progress adds up.",
        font=SMALL_FONT,
        fill=MUTED
    )

    return image


# ==========================================
# GENERATE ANIMATION
# ==========================================

if not path:
    raise RuntimeError("No contribution calendar data available.")

frames = [
    make_frame(i)
    for i in range(FRAMES)
]

frames[0].save(
    OUTPUT,
    save_all=True,
    append_images=frames[1:],
    duration=FRAME_DURATION,
    loop=0,
    optimize=True,
    disposal=2
)

print("Successfully generated contribution snake!")
print(f"Total contributions: {total}")
print(f"Output: {OUTPUT}")
