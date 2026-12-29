
import json
import os
import re
import subprocess
import wave
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageFont

# ==============================
# CONFIGURATION
# ==============================

OUT = Path("output")
OUT.mkdir(exist_ok=True)

API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.8-flash"
LANG = os.environ.get("SHORTS_LANGUAGE", "Hindi")
THEME = os.environ.get(
    "CHANNEL_THEME",
    "ABC, numbers, colours, animals, good habits and simple science for ages 3-8"
)

VOICE = os.environ.get("TTS_VOICE", "hi")

W, H = 1080, 1920

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing!")

# ==============================
# GEMINI SCRIPT GENERATION
# ==============================

def ask_gemini():

    prompt = f"""
Create exactly TWO original educational YouTube Shorts.

Audience: Children aged 3-8.
Language: {LANG}
Themes: {THEME}

Rules:
- Each story should take 30-45 seconds to narrate.
- Use simple, cheerful Hindi.
- Each voiceover should contain approximately 65-90 words.
- Make both stories about different topics.
- Use completely original characters.
- No copyrighted characters or brands.
- No scary content or unsafe instructions.
- No medical claims.
- No requests for personal information.
- No requests to buy, click, subscribe or share.
- Include a gentle learning recap.

Return ONLY valid JSON:

{{
  "videos": [
    {{
      "title": "Hindi title",
      "description": "Short description",
      "voiceover": "Complete Hindi narration",
      "scenes": [
        {{
          "caption": "Short Hindi caption",
          "visual": "Describe a specific illustration"
        }}
      ],
      "tags": ["Hindi kids learning", "education"]
    }}
  ]
}}

Each video must contain exactly 5 or 6 scenes.
Captions should have maximum 6 words.
Make visual descriptions different for every scene.
"""

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{MODEL}:generateContent?key={API_KEY}"
    )

    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.8
        }
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
import time

    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                data = json.loads(response.read().decode("utf-8"))
            break

        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")

            if error.code in (429, 500, 502, 503, 504) and attempt < 3:
                wait = attempt * 20
                print(f"Gemini busy. Retrying in {wait} seconds...")
                time.sleep(wait)
                continue

            raise RuntimeError(
                f"Gemini API error {error.code}: {details[:1500]}"
            )

        except Exception as error:
            if attempt < 3:
                wait = attempt * 30
                print(f"Gemini connection slow. Retrying in {wait} seconds...")
                time.sleep(wait)
                continue

            raise RuntimeError(f"Gemini connection failed: {error}")

    candidates = data.get("candidates", [])


    if not candidates:
        raise RuntimeError(
            "Gemini returned no candidates: "
            + json.dumps(data)[:1000]
        )

    parts = candidates[0].get("content", {}).get("parts", [])

    if not parts or "text" not in parts[0]:
        raise RuntimeError("Gemini returned an empty response.")

    raw = parts[0]["text"].strip()

    raw = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw,
        flags=re.IGNORECASE
    )

    try:
        result = json.loads(raw)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Invalid Gemini JSON: {error}")

    videos = result.get("videos", [])

    if len(videos) != 2:
        raise ValueError("Gemini must generate exactly two videos.")

    for index, video in enumerate(videos):

        for field in ("title", "voiceover", "scenes"):
            if not video.get(field):
                raise ValueError(
                    f"Video {index + 1} is missing {field}."
                )

        if len(video["scenes"]) not in (5, 6):
            raise ValueError(
                f"Video {index + 1} must have 5 or 6 scenes."
            )

        if len(video["voiceover"].split()) < 25:
            raise ValueError(
                f"Video {index + 1} narration is too short."
            )

        for scene in video["scenes"]:
            if not scene.get("caption") or not scene.get("visual"):
                raise ValueError("A scene is missing its caption or visual.")

        video["tags"] = video.get("tags", [])[:15]

    return videos


# ==============================
# FONT SYSTEM
# ==============================

def get_font(size, bold=False):

    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",

        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]

    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


# ==============================
# TEXT WRAPPING
# ==============================

def wrap_text(draw, text, font, max_width):

    words = str(text).split()

    lines = []
    current = ""

    for word in words:

        test = (current + " " + word).strip()

        width = draw.textbbox(
            (0, 0),
            test,
            font=font
        )[2]

        if width <= max_width:
            current = test

        else:
            if current:
                lines.append(current)

            current = word

    if current:
        lines.append(current)

    return lines[:3]


def draw_centered_text(draw, text, y, font, fill="#26334A"):

    lines = wrap_text(draw, text, font, 850)

    for i, line in enumerate(lines):

        draw.text(
            (W // 2, y + i * 72),
            line,
            font=font,
            fill=fill,
            anchor="mm"
        )


# ==============================
# CARTOON CHARACTER
# ==============================

def draw_character(draw, cx, cy, idx):

    colors = [
        "#FFBE5A",
        "#82CDFF",
        "#B4DC96",
        "#F5A0BE",
        "#BEAAF5",
        "#FFDC70"
    ]

    color = colors[idx % len(colors)]

    # Ears
    draw.ellipse(
        (cx - 150, cy - 190, cx - 55, cy + 20),
        fill=color,
        outline="#26334A",
        width=10
    )

    draw.ellipse(
        (cx + 55, cy - 190, cx + 150, cy + 20),
        fill=color,
        outline="#26334A",
        width=10
    )

    # Face
    draw.ellipse(
        (cx - 190, cy - 120, cx + 190, cy + 250),
        fill=color,
        outline="#26334A",
        width=12
    )

    # Eyes
    draw.ellipse(
        (cx - 95, cy + 10, cx - 45, cy + 70),
        fill="#26334A"
    )

    draw.ellipse(
        (cx + 45, cy + 10, cx + 95, cy + 70),
        fill="#26334A"
    )

    # Smile
    draw.arc(
        (cx - 75, cy + 65, cx + 75, cy + 175),
        10,
        170,
        fill="#26334A",
        width=12
    )

    # Cheeks
    draw.ellipse(
        (cx - 145, cy + 90, cx - 95, cy + 125),
        fill="#F28C8C"
    )

    draw.ellipse(
        (cx + 95, cy + 90, cx + 145, cy + 125),
        fill="#F28C8C"
    )


# ==============================
# SCENE ILLUSTRATIONS
# ==============================

def draw_object(draw, visual, caption, idx):

    text = (str(visual) + " " + str(caption)).lower()

    # Different visual categories based on scene descriptions.

    if any(x in text for x in [
        "sun", "सूरज", "सूर्य", "दिन"
    ]):

        draw.ellipse(
            (400, 440, 680, 720),
            fill="#FFD84D",
            outline="#26334A",
            width=9
        )

        for angle in range(0, 360, 45):
            import math

            rad = math.radians(angle)

            x1 = 540 + 165 * math.cos(rad)
            y1 = 580 + 165 * math.sin(rad)

            x2 = 540 + 220 * math.cos(rad)
            y2 = 580 + 220 * math.sin(rad)

            draw.line(
                (x1, y1, x2, y2),
                fill="#F0A52C",
                width=12
            )

    elif any(x in text for x in [
        "moon", "चाँद", "चांद", "रात"
    ]):

        draw.ellipse(
            (400, 430, 700, 730),
            fill="#FFEBA0",
            outline="#26334A",
            width=8
        )

        draw.ellipse(
            (500, 390, 740, 690),
            fill="#FFF0D8"
        )

        for x, y in [(330, 440), (760, 500), (750, 750)]:
            draw.ellipse(
                (x, y, x + 30, y + 30),
                fill="#FFFFFF"
            )

    elif any(x in text for x in [
        "tree", "पेड़", "पेड़", "पौधा", "plant"
    ]):

        draw.rectangle(
            (490, 650, 590, 1100),
            fill="#9B633A",
            outline="#26334A",
            width=8
        )

        for x, y, r in [
            (540, 520, 180),
            (400, 620, 130),
            (680, 620, 130)
        ]:

            draw.ellipse(
                (x-r, y-r, x+r, y+r),
                fill="#65C878",
                outline="#26334A",
                width=8
            )

    elif any(x in text for x in [
        "flower", "फूल", "फूलों"
    ]):

        cx, cy = 540, 620

        for angle in range(0, 360, 60):

            import math

            rad = math.radians(angle)

            x = cx + 95 * math.cos(rad)
            y = cy + 95 * math.sin(rad)

            draw.ellipse(
                (x-65, y-65, x+65, y+65),
                fill="#FF91B5",
                outline="#26334A",
                width=6
            )

        draw.ellipse(
            (cx-65, cy-65, cx+65, cy+65),
            fill="#FFD84D",
            outline="#26334A",
            width=7
        )

        draw.line(
            (540, 700, 540, 1020),
            fill="#319B57",
            width=20
        )

    elif any(x in text for x in [
        "water", "पानी", "जल", "rain", "बारिश"
    ]):

        for i in range(4):

            y = 470 + i * 105

            draw.arc(
                (300, y, 780, y + 130),
                0,
                180,
                fill="#3399FF",
                width=24
            )

    elif any(x in text for x in [
        "number", "गिनती", "अंक", "one", "two", "three"
    ]):

        for i, number in enumerate(["1", "2", "3"]):

            x = 340 + i * 200

            draw.rounded_rectangle(
                (x, 490, x + 150, 690),
                radius=35,
                fill=["#FFB65C", "#80C8FF", "#A8D98D"][i],
                outline="#26334A",
                width=8
            )

            draw.text(
                (x + 75, 590),
                number,
                font=get_font(100, True),
                fill="#26334A",
                anchor="mm"
            )

    elif any(x in text for x in [
        "rainbow", "इंद्रधनुष", "colour", "color", "रंग"
    ]):

        colors = [
            "#F44336",
            "#FF9800",
            "#FFEB3B",
            "#4CAF50",
            "#2196F3",
            "#9C27B0"
        ]

        for i, color in enumerate(colors):

            draw.arc(
                (220+i*15, 400+i*15, 860-i*15, 1100-i*15),
                180,
                360,
                fill=color,
                width=35
            )

    elif any(x in text for x in [
        "apple", "सेब", "fruit", "फल"
    ]):

        draw.ellipse(
            (390, 470, 690, 800),
            fill="#F04F52",
            outline="#26334A",
            width=9
        )

        draw.line(
            (540, 470, 550, 390),
            fill="#6B472C",
            width=20
        )

        draw.ellipse(
            (540, 390, 680, 450),
            fill="#61B86D"
        )

    else:

        # Different colourful shapes for other topics.
        colors = [
            "#FFB65C",
            "#80C8FF",
            "#A8D98D",
            "#F5A0BE"
        ]

        for i in range(4):

            x = 300 + (i % 2) * 260
            y = 480 + (i // 2) * 240

            draw.rounded_rectangle(
                (x, y, x + 180, y + 170),
                radius=40,
                fill=colors[(i + idx) % len(colors)],
                outline="#26334A",
                width=8
            )


# ==============================
# RENDER ONE SCENE
# ==============================

def render_scene(scene, idx, total, title, path):

    backgrounds = [
        "#DDF4FF",
        "#FFF0D8",
        "#E6F7E5",
        "#FCE4F0",
        "#EAE5FF",
        "#FFF6C9"
    ]

    bg = backgrounds[idx % len(backgrounds)]

    im = Image.new("RGB", (W, H), bg)

    draw = ImageDraw.Draw(im)

    # Clouds
    draw.ellipse((70, 100, 260, 290), fill="#FFFFFF")
    draw.ellipse((790, 170, 1010, 390), fill="#FFFFFF")

    # Ground
    draw.rectangle(
        (0, 1450, W, H),
        fill="#BDE7B4"
    )

    draw.ellipse(
        (180, 1230, 900, 1790),
        fill="#9DD68F"
    )

    # Decorations
    for x, y, r in [
        (150, 500, 24),
        (900, 620, 32),
        (850, 1050, 18),
        (220, 1080, 16)
    ]:

        draw.ellipse(
            (x-r, y-r, x+r, y+r),
            fill="#FFFFFF"
        )

    # Scene-specific illustration
    draw_object(
        draw,
        scene.get("visual", ""),
        scene.get("caption", ""),
        idx
    )

    # Original cartoon character
    draw_character(
        draw,
        W // 2,
        1030,
        idx
    )

    # Title panel
    draw.rounded_rectangle(
        (65, 55, 1015, 245),
        radius=48,
        fill="#FFFFFF",
        outline="#26334A",
        width=7
    )

    draw_centered_text(
        draw,
        title,
        145,
        get_font(48, True)
    )

    # Caption panel
    draw.rounded_rectangle(
        (65, 1510, 1015, 1835),
        radius=48,
        fill="#FFFFFF",
        outline="#26334A",
        width=7
    )

    draw_centered_text(
        draw,
        scene.get("caption", ""),
        1650,
        get_font(58, True)
    )

    # Scene number
    draw.text(
        (W-90, H-55),
        f"{idx+1}/{total}",
        font=get_font(28, True),
        fill="#26334A",
        anchor="mm"
    )

    im.save(path, quality=95)


# ==============================
# CREATE VIDEO
# ==============================

def create_video(video, index):

    slug = f"short_{index+1}"

    work = OUT / slug
    work.mkdir(exist_ok=True)    
    audio = work / "voice.mp3"

    # Natural Hindi female voice - Microsoft Edge TTS
    subprocess.run(
        [
            "edge-tts",
            "--voice", "hi-IN-SwaraNeural",
            "--rate", "+0%",
            "--text", video["voiceover"],
            "--write-media", str(audio)
        ],
        check=True
    )

    if not audio.exists() or audio.stat().st_size == 0:
        raise RuntimeError("Hindi female voice generation failed.")

    duration_text = subprocess.check_output(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio)
        ],
        text=True
    ).strip()

    duration = float(duration_text)

    if duration < 5:
        raise RuntimeError("Voiceover duration is too short.")

    scenes = video["scenes"]

    scene_duration = duration / len(scenes)

    concat = work / "frames.txt"

    with concat.open("w", encoding="utf-8") as file:

        for i, scene in enumerate(scenes):

            img = work / f"scene_{i:02d}.png"

            render_scene(
                scene,
                i,
                len(scenes),
                video["title"],
                img
            )

            # FFmpeg concat format
            file.write(f"file '{img.resolve()}'\n")
            file.write(f"duration {scene_duration:.3f}\n")

        # Repeat final frame
        final_img = work / f"scene_{len(scenes)-1:02d}.png"

        file.write(f"file '{final_img.resolve()}'\n")

    mp4 = OUT / f"{slug}.mp4"

    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel", "error",
            "-y",

            "-f", "concat",
            "-safe", "0",
            "-i", str(concat),

            "-i", str(audio),

            "-t", f"{duration:.3f}",

            "-vf", "scale=1080:1920,fps=30",

            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",

            "-c:a", "aac",
            "-b:a", "128k",

            "-movflags", "+faststart",

            str(mp4)
        ],
        check=True
    )

    if not mp4.exists() or mp4.stat().st_size == 0:
        raise RuntimeError("MP4 rendering failed.")

    # YouTube metadata
    metadata = {
        "title": video["title"][:95],

        "description": (
            video.get("description", "")
            + "\n\nOriginal educational cartoon. "
            "Adult review recommended."
        ),

        "tags": video.get("tags", [])[:15],

        "categoryId": "27",

        "madeForKids": True,

        "voiceover": video["voiceover"]
    }

    meta_path = OUT / f"{slug}.json"

    meta_path.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(f"Successfully created: {mp4}")


# ==============================
# MAIN PROGRAM
# ==============================

def main():

    print("Starting Hindi Kids Shorts generation...")

    videos = ask_gemini()

    for index, video in enumerate(videos):

        print(
            f"Generating video {index+1} of {len(videos)}: "
            f"{video['title']}"
        )

        create_video(video, index)

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),

        "count": len(videos),

        "files": [
            "short_1.mp4",
            "short_2.mp4"
        ],

        "note": (
            "Review both MP4 videos before approval. "
            "Upload requires explicit APPROVE."
        )
    }

    (OUT / "README-review.json").write_text(
        json.dumps(
            summary,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("SUCCESS: Both Hindi Shorts generated!")


if __name__ == "__main__":
    main()
