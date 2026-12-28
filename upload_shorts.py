import json
import os
import sys
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


# ==============================
# SECURITY CHECK
# ==============================

if os.environ.get("APPROVAL") != "APPROVE":
    raise SystemExit(
        "Approval missing. Upload cancelled."
    )

required = [
    "YOUTUBE_CLIENT_ID",
    "YOUTUBE_CLIENT_SECRET",
    "YOUTUBE_REFRESH_TOKEN"
]

missing = [
    key for key in required
    if not os.environ.get(key)
]

if missing:
    raise SystemExit(
        "Missing GitHub secrets: " + ", ".join(missing)
    )


# ==============================
# CONFIGURATION
# ==============================

OUT = Path("downloaded-drafts")

privacy = os.environ.get(
    "YOUTUBE_PRIVACY_STATUS",
    "private"
)

if privacy not in ("private", "unlisted", "public"):
    raise SystemExit("Invalid YouTube privacy setting.")


# ==============================
# CHECK BOTH VIDEOS FIRST
# ==============================

videos = [
    OUT / "short_1.mp4",
    OUT / "short_2.mp4"
]

metadata_files = [
    OUT / "short_1.json",
    OUT / "short_2.json"
]

if not OUT.exists():
    raise SystemExit("Draft folder not found.")

metadata_list = []

for mp4, meta_path in zip(videos, metadata_files):

    if not mp4.is_file():
        raise SystemExit(f"Missing video: {mp4}")

    if mp4.stat().st_size < 1000:
        raise SystemExit(f"Video file is too small: {mp4}")

    if not meta_path.is_file():
        raise SystemExit(f"Missing metadata: {meta_path}")

    try:
        meta = json.loads(
            meta_path.read_text(encoding="utf-8")
        )
    except Exception as error:
        raise SystemExit(
            f"Invalid metadata {meta_path}: {error}"
        )

    if not isinstance(meta.get("title"), str) or not meta["title"].strip():
        raise SystemExit(f"Invalid title in {meta_path}")

    if not isinstance(meta.get("tags", []), list):
        raise SystemExit(f"Invalid tags in {meta_path}")

    if not isinstance(meta.get("description", ""), str):
        raise SystemExit(f"Invalid description in {meta_path}")

    metadata_list.append(meta)

print("Both videos and metadata passed pre-upload checks.")


# ==============================
# YOUTUBE AUTHENTICATION
# ==============================

creds = Credentials(
    token=None,
    refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YOUTUBE_CLIENT_ID"],
    client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    scopes=[
        "https://www.googleapis.com/auth/youtube.upload"
    ]
)

youtube = build(
    "youtube",
    "v3",
    credentials=creds,
    cache_discovery=False
)


# ==============================
# UPLOAD VIDEOS
# ==============================

uploaded = []

for index, (mp4, meta) in enumerate(
    zip(videos, metadata_list),
    start=1
):

    print(f"Uploading video {index}/2: {mp4.name}")

    body = {
        "snippet": {
            "title": meta["title"][:100],
            "description": meta.get("description", ""),
            "tags": meta.get("tags", [])[:15],
            "categoryId": str(meta.get("categoryId", "27"))
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": bool(
                meta.get("madeForKids", True)
            )
        }
    }

    media = MediaFileUpload(
        str(mp4),
        mimetype="video/mp4",
        chunksize=8 * 1024 * 1024,
        resumable=True
    )

    try:
        response = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        ).execute(num_retries=3)

    except Exception as error:
        print(f"Upload failed for {mp4.name}: {error}")
        print("Check YouTube Studio before retrying.")
        sys.exit(1)

    video_id = response.get("id")

    if not video_id:
        raise RuntimeError(
            f"YouTube returned no video ID for {mp4.name}"
        )

    uploaded.append(video_id)

    print(
        f"Uploaded successfully: "
        f"https://youtu.be/{video_id}"
    )


# ==============================
# FINAL RESULT
# ==============================

print("\nUPLOAD PROCESS COMPLETED")

print(f"Successfully uploaded: {len(uploaded)} videos")

for video_id in uploaded:
    print(f"https://youtu.be/{video_id}")

print(f"Privacy status: {privacy}")
print("Review videos in YouTube Studio.")
