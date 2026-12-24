# Kids Cartoon Shorts Automation (Hindi)

Android-friendly, ₹0 starter project. It creates two original Hindi learning-cartoon Shorts each day, stores them as reviewable GitHub artifacts, and uploads **only after a manual approval run**.

## What it does

- Daily schedule: 09:00 and 17:00 India time are the intended review slots. The workflow runs once at 09:00 IST and creates **two drafts together**.
- Gemini API writes two short Hindi learning scripts (free-tier quota applies).
- Pillow draws simple original vector-cartoon scenes; eSpeak NG creates Hindi narration; FFmpeg renders vertical MP4s.
- Draft MP4s and metadata are saved as a GitHub Actions artifact.
- You manually review the videos on Android. A separate workflow uploads them only when you enter `APPROVE`.
- Uploads are set to **private** by default and marked **Made for Kids**. You can change visibility in YouTube Studio after checking them.

> This is an automated starter, not a promise of unlimited free AI generation. The cartoon artwork is generated locally from original vector shapes (not AI image generation). eSpeak Hindi voice is synthetic/robotic. GitHub Actions, Gemini free-tier, and YouTube API quotas/availability can change.

## 1) Create GitHub account and repository on Android

1. Open https://github.com and create a free account.
2. Create a **Public** repository named `kids-cartoon-shorts` (public repositories are easiest for GitHub's free hosted Actions allowance). Do not add a README when creating it.
3. Download this ZIP, extract it, and upload all its files to the repository's default branch (`main`). You can use GitHub's mobile website and **Add file → Upload files**. Keep the `.github/workflows` folder structure.
4. In the repository, open **Settings → Actions → General** and allow GitHub Actions if it is disabled.
5. Open **Actions** once and enable workflows if prompted.

## 2) Add Gemini API key (free tier subject to limits)

1. Open https://aistudio.google.com/app/apikey and create an API key.
2. In your GitHub repo open **Settings → Secrets and variables → Actions → New repository secret**.
3. Add:
   - `GEMINI_API_KEY` = your API key
4. Optional repository variables under **Settings → Secrets and variables → Actions → Variables**:
   - `GEMINI_MODEL` = `gemini-3.8-flash`
   - `SHORTS_LANGUAGE` = `Hindi`
   - `CHANNEL_THEME` = `ABC, numbers, colours, animals, good habits and simple science for ages 3–8`

Never paste API keys into code or public files.

## 3) Set up YouTube upload credentials (one-time)

You need a Google Cloud project and YouTube Data API v3 enabled.

1. Open https://console.cloud.google.com/ and create/select a project.
2. In **APIs & Services → Library**, enable **YouTube Data API v3**.
3. Configure the OAuth consent screen (External; add your Google account as a test user if the app is in Testing).
4. Create an OAuth Client ID. Use **Web application** and add this exact Authorized redirect URI:
   `https://developers.google.com/oauthplayground`
5. Open https://developers.google.com/oauthplayground
6. Click the gear icon → enable **Use your own OAuth credentials**. Enter the OAuth Client ID and Client Secret.
7. In Step 1, enter this scope:
   `https://www.googleapis.com/auth/youtube.upload`
   Authorize with the Google account that owns the target YouTube channel.
8. In Step 2, click **Exchange authorization code for tokens**.
9. Copy the **Refresh token**. Do not share it with anyone.
10. Add these GitHub repository secrets:
    - `YOUTUBE_CLIENT_ID` = OAuth Client ID
    - `YOUTUBE_CLIENT_SECRET` = OAuth Client Secret
    - `YOUTUBE_REFRESH_TOKEN` = Refresh token

If Google blocks the OAuth Playground redirect or your consent screen is not configured, finish the Google Cloud OAuth setup first. Never put these values in the repository.

## 4) Generate two drafts

- The scheduled workflow runs at 03:30 UTC (09:00 IST) each day.
- To test immediately: open **Actions → Generate daily Shorts → Run workflow**.
- Wait for the run to finish. Open the run → **Artifacts** → download `shorts-drafts-...zip`.
- On Android, extract the ZIP and watch both MP4 files. Read their `metadata.json` files too.

GitHub scheduled jobs can be delayed; they are not exact-time guarantees. Scheduled workflows run from the repository's default branch.

## 5) Approve and upload

1. Open **Actions → Upload approved Shorts → Run workflow**.
2. In `source_run_id`, enter the numeric run ID of the successful **Generate daily Shorts** run (visible in its URL, e.g. `/actions/runs/123456789`).
3. In `approval`, type exactly `APPROVE`.
4. Click **Run workflow**.

The upload workflow downloads the artifact from that source run, checks for two MP4s, and uploads them to your channel as **private** videos marked **Made for Kids**. You can then review and publish/schedule them in YouTube Studio.

**Safety gate:** typing anything other than `APPROVE` stops the upload. The workflow does not auto-publish drafts.

## 6) Important notes

- For a different daily schedule, edit the cron line in `.github/workflows/generate.yml`. GitHub cron uses UTC.
- Set `YOUTUBE_PRIVACY_STATUS` as a repository variable to `unlisted` or `public` only if you intentionally want that behavior after approval. Default is `private`.
- The code creates original generic cartoon characters and simple learning scenes. Check every draft for accuracy, age suitability, spelling, pronunciation, and repetition before approval.
- Set the audience accurately. This project marks the videos as Made for Kids because it is designed for children. Review YouTube's current child-safety and monetization policies.
- Free tiers have rate limits and can change. If Gemini quota is exhausted, the generation run fails and no upload happens.
- Keep your API keys and refresh token private. Revoke them in Google Cloud if exposed.

## Troubleshooting

- **Gemini 404/model error:** set `GEMINI_MODEL` to a currently supported model available to your AI Studio account (the starter default is `gemini-3.8-flash`).
- **Hindi voice missing:** the workflow installs `espeak-ng`; check the run log for the Hindi voice list. Change `TTS_VOICE` variable only to a voice installed in the runner.
- **No artifact:** open the generation run log; a failed generation does not create drafts.
- **Upload error 403:** check YouTube Data API enablement, OAuth scope, consent-screen test-user status, and that the refresh token belongs to the channel you want.
- **Quota/verification restrictions:** some API projects may have upload restrictions. The workflow will show the API error; do not bypass YouTube restrictions.

## Files

- `scripts/generate_shorts.py` — script generation, vector cartoon rendering, Hindi narration, MP4 rendering.
- `scripts/upload_shorts.py` — YouTube upload after manual approval.
- `.github/workflows/generate.yml` — daily draft generation.
- `.github/workflows/publish.yml` — approval-gated upload.
