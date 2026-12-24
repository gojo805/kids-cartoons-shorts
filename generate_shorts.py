import json, os, re, subprocess, textwrap, wave, urllib.request, urllib.error
from pathlib import Path
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont

OUT = Path("output")
OUT.mkdir(exist_ok=True)
API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
LANG = os.environ.get("SHORTS_LANGUAGE", "Hindi")
THEME = os.environ.get("CHANNEL_THEME", "ABC, numbers, colours, animals, good habits and simple science for ages 3–8")
VOICE = os.environ.get("TTS_VOICE", "hi")
W, H = 1080, 1920

def ask_gemini():
    prompt = f"""
Create exactly TWO distinct, original, child-safe educational YouTube Shorts for ages 3–8.
Language: {LANG}. Channel themes: {THEME}.
Each should be 30–45 seconds when read aloud, simple and cheerful, with no copyrighted characters,
brand names, scary content, unsafe instructions, medical claims, or requests for personal data.
Return ONLY valid JSON with this exact structure:
{{
 "videos": [
  {{
   "title": "short title",
   "description": "one or two sentence description",
   "voiceover": "complete narration in Hindi, about 65-90 words",
   "scenes": [
    {{"caption":"very short on-screen Hindi caption","visual":"one simple scene description"}}
   ],
   "tags": ["Hindi kids learning", " ... "]
  }}
 ]
}}
Each video must have 5 or 6 scenes. Keep captions short (max 6 words). Make the two topics different.
Avoid claiming that children should buy, click, subscribe, or share. Include a gentle learning recap.
"""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.8}
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type":"application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            data = json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini API error {e.code}: {e.read().decode()[:1000]}") from e
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    result = json.loads(text)
    videos = result.get("videos", [])
    if len(videos) != 2:
        raise ValueError("Gemini did not return exactly two videos.")
    for v in videos:
        if not isinstance(v.get("scenes"), list) or len(v["scenes"]) < 5:
            raise ValueError("A video has fewer than five scenes.")
        if len(v.get("voiceover", "")) < 80:
            raise ValueError("A voiceover is unexpectedly short.")
    return videos

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def wrap_text(draw, text, fnt, max_width):
    words = str(text).split()
    lines, line = [], ""
    for word in words:
        trial = (line + " " + word).strip()
        if draw.textbbox((0,0), trial, font=fnt)[2] <= max_width:
            line = trial
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines[:3]

def draw_character(draw, cx, cy, idx):
    # Original simple cartoon animal face, assembled from vector shapes.
    palette = [(255,190,90),(130,205,255),(180,220,150),(245,160,190),(190,170,245),(255,220,110)]
    c = palette[idx % len(palette)]
    # ears / fins
    draw.ellipse((cx-150,cy-190,cx-55,cy+20), fill=c, outline="#26334A", width=10)
    draw.ellipse((cx+55,cy-190,cx+150,cy+20), fill=c, outline="#26334A", width=10)
    draw.ellipse((cx-190,cy-120,cx+190,cy+250), fill=c, outline="#26334A", width=12)
    draw.ellipse((cx-95,cy+10,cx-45,cy+70), fill="#26334A")
    draw.ellipse((cx+45,cy+10,cx+95,cy+70), fill="#26334A")
    draw.arc((cx-75,cy+65,cx+75,cy+175), 10, 170, fill="#26334A", width=12)
    draw.ellipse((cx-145,cy+90,cx-95,cy+125), fill="#F28C8C")
    draw.ellipse((cx+95,cy+90,cx+145,cy+125), fill="#F28C8C")

def render_scene(caption, visual, idx, total, title, path):
    bg = ["#DDF4FF","#FFF0D8","#E6F7E5","#FCE4F0","#EAE5FF","#FFF6C9"][idx % 6]
    im = Image.new("RGB", (W,H), bg)
    d = ImageDraw.Draw(im)
    # sky decorations and ground
    d.ellipse((70,100,260,290), fill="#FFFFFF")
    d.ellipse((790,170,1010,390), fill="#FFFFFF")
    d.rectangle((0,1450,W,H), fill="#BDE7B4")
    d.ellipse((180,1230,900,1790), fill="#9DD68F")
    # star / bubbles
    for x,y,r in [(150,500,24),(900,620,32),(850,1050,18),(220,1080,16)]:
        d.ellipse((x-r,y-r,x+r,y+r), fill="#FFFFFF")
    draw_character(d, W//2, 850, idx)
    # header strip
    d.rounded_rectangle((65,55,1015,245), radius=48, fill="#FFFFFF", outline="#26334A", width=7)
    header = font(48, True)
    for j,line in enumerate(wrap_text(d, title, header, 850)):
        d.text((W//2,100+j*62), line, font=header, fill="#26334A", anchor="mm")
    # caption panel
    d.rounded_rectangle((65,1510,1015,1835), radius=48, fill="#FFFFFF", outline="#26334A", width=7)
    f = font(58, True)
    lines = wrap_text(d, caption or visual, f, 820)
    start_y = 1600 if len(lines) == 1 else 1570
    for j,line in enumerate(lines):
        d.text((W//2,start_y+j*78), line, font=f, fill="#26334A", anchor="mm")
    # scene count marker
    d.text((W-90, H-55), f"{idx+1}/{total}", font=font(28,True), fill="#26334A", anchor="mm")
    im.save(path, quality=95)

def create_video(video, index):
    slug = f"short_{index+1}"
    work = OUT / slug
    work.mkdir(exist_ok=True)
    audio = work / "voice.wav"
    subprocess.run(["espeak-ng", "-v", VOICE, "-s", "145", "-w", str(audio), video["voiceover"]], check=True)
    with wave.open(str(audio), "rb") as wf:
        duration = wf.getnframes() / float(wf.getframerate())
    scenes = video["scenes"][:6]
    concat = work / "frames.txt"
    with concat.open("w", encoding="utf-8") as f:
        for i, scene in enumerate(scenes):
            img = work / f"scene_{i:02d}.png"
            render_scene(scene.get("caption",""), scene.get("visual",""), i, len(scenes), video["title"], img)
            f.write(f"file '{img.resolve()}'\n")
            f.write(f"duration {duration/len(scenes):.3f}\n")
        # concat demuxer needs final file repeated for the last duration
        f.write(f"file '{(work / f'scene_{len(scenes)-1:02d}.png').resolve()}'\n")
    mp4 = OUT / f"{slug}.mp4"
    subprocess.run([
        "ffmpeg","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(concat),
        "-i",str(audio),"-t",f"{duration:.3f}","-vf","scale=1080:1920,fps=30",
        "-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","128k","-movflags","+faststart",str(mp4)
    ], check=True)
    metadata = {
        "title": video["title"][:95],
        "description": video.get("description","") + "\n\nOriginal educational cartoon. Adult review recommended.",
        "tags": video.get("tags",[])[:15],
        "categoryId": "27",
        "madeForKids": True,
        "voiceover": video["voiceover"]
    }
    (OUT / f"{slug}.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Created {mp4}")

def main():
    videos = ask_gemini()
    for i, video in enumerate(videos):
        create_video(video, i)
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "count": len(videos),
        "files": ["short_1.mp4","short_2.mp4"],
        "note": "Review both MP4s before approval. Upload workflow requires explicit APPROVE."
    }
    (OUT / "README-review.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Two Shorts generated successfully.")

if __name__ == "__main__":
    main()
