import json, os, sys
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

if os.environ.get("APPROVAL") != "APPROVE":
    raise SystemExit("Approval missing. Set APPROVAL exactly to APPROVE.")

required = ["YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"]
missing = [k for k in required if not os.environ.get(k)]
if missing:
    raise SystemExit("Missing GitHub secrets: " + ", ".join(missing))

creds = Credentials(
    token=None,
    refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YOUTUBE_CLIENT_ID"],
    client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube.upload"]
)
youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
out = Path("downloaded-drafts")
videos = sorted(out.glob("short_*.mp4"))
if len(videos) != 2:
    raise SystemExit(f"Expected exactly 2 MP4 drafts, found {len(videos)}. Nothing uploaded.")

privacy = os.environ.get("YOUTUBE_PRIVACY_STATUS", "private")
if privacy not in ("private", "unlisted", "public"):
    raise SystemExit("YOUTUBE_PRIVACY_STATUS must be private, unlisted, or public.")

for mp4 in videos:
    meta_path = mp4.with_suffix(".json")
    if not meta_path.exists():
        raise SystemExit(f"Missing metadata file: {meta_path}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    body = {
        "snippet": {
            "title": meta["title"][:100],
            "description": meta.get("description",""),
            "tags": meta.get("tags",[])[:15],
            "categoryId": meta.get("categoryId","27")
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": bool(meta.get("madeForKids", True))
        }
    }
    media = MediaFileUpload(str(mp4), mimetype="video/mp4", resumable=True)
    response = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    print(f"Uploaded {mp4.name}: https://youtu.be/{response.get('id')}")
