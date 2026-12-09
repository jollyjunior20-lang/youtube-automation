# YouTube upload automation

Uploads videos from Google Drive to YouTube on a schedule, driven by a Google
Sheet, via a GitHub Actions cron job.

## How it works

1. You drop a video file in a Google Drive folder and add a row to the
   schedule spreadsheet (file ID, title, description, tags, publish time,
   status = `pending`).
2. A GitHub Actions workflow runs hourly, finds `pending` rows, downloads the
   video from Drive, and uploads it to YouTube with `privacyStatus: private`
   and `publishAt` set to your chosen time. YouTube automatically makes it
   public at that moment — the Action does not need to run again at that
   exact time.
3. The script writes `uploaded` + the YouTube video ID (or `error` + message)
   back into the sheet.

## Spreadsheet setup

Create a Google Sheet with a tab named `Schedule` (or set `SHEET_NAME`).
Row 1 is a header; data starts at row 2, columns A–I in this order:

| A | B | C | D | E | F | G | H | I |
|---|---|---|---|---|---|---|---|---|
| drive_file_id | title | description | tags | publish_at | privacy | status | youtube_video_id | error_message |

- `drive_file_id`: the file ID from the video's Drive share link.
- `tags`: comma-separated.
- `publish_at`: `YYYY-MM-DD HH:MM`, interpreted in the `TIMEZONE` env var.
- `privacy`: currently informational only (script always schedules as
  private → public at `publish_at`).
- `status`: set to `pending` for the script to pick it up. It will become
  `uploaded` or `error`.

## One-time Google Cloud setup

1. Create a Google Cloud project (or reuse one).
2. Enable these APIs: **YouTube Data API v3**, **Google Drive API**,
   **Google Sheets API**.
3. Configure the OAuth consent screen (External is fine; your own Google
   account doesn't need app verification as long as you keep it in
   "Testing" mode and add your own account as a test user).
4. Create an **OAuth client ID** of type **Desktop app**. Download the JSON
   as `scripts/client_secret.json` (this file is for local use only — do
   **not** commit it).
5. Share the Drive folder and the Sheet with the same Google account you'll
   authenticate as (or just use your own account's Drive/Sheet directly).

## Getting a refresh token (run locally, once)

```bash
pip install -r requirements.txt
python scripts/auth_setup.py
```

This opens a browser for you to sign in and consent, then prints:

```
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REFRESH_TOKEN=...
```

## GitHub repository secrets

In your GitHub repo settings → Secrets and variables → Actions, add:

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`
- `SPREADSHEET_ID` (the long ID in the sheet's URL)

Adjust `TIMEZONE` and the cron schedule directly in
`.github/workflows/upload_videos.yml` if needed.

## Notes / limits

- YouTube Data API default quota is 10,000 units/day; each upload costs
  ~1,600 units, so roughly 6 uploads/day by default. Request a quota
  increase from Google if you need more.
- The workflow is safe to run frequently (e.g. hourly) — it only acts on
  rows still marked `pending`, so re-runs don't double-upload.
