"""
Scans the schedule spreadsheet for rows with status "pending", uploads the
matching video from Google Drive to YouTube with a scheduled publish time,
and writes the result back to the sheet.

Required environment variables (set as GitHub Actions secrets):
    GOOGLE_CLIENT_ID
    GOOGLE_CLIENT_SECRET
    GOOGLE_REFRESH_TOKEN
    SPREADSHEET_ID
    SHEET_NAME            (optional, default "Schedule")
    TIMEZONE              (optional, IANA name, default "UTC")
"""
import io
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]

SHEET_NAME = os.environ.get("SHEET_NAME", "Schedule")
TIMEZONE = os.environ.get("TIMEZONE", "UTC")

# Column order in the sheet (row 1 is the header).
COLUMNS = [
    "drive_file_id",
    "title",
    "description",
    "tags",
    "publish_at",
    "privacy",
    "status",
    "youtube_video_id",
    "error_message",
]


def get_credentials():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return creds


def to_rfc3339(publish_at: str) -> str:
    """Convert a 'YYYY-MM-DD HH:MM' sheet value (in TIMEZONE) to RFC3339 UTC."""
    naive = datetime.strptime(publish_at.strip(), "%Y-%m-%d %H:%M")
    local = naive.replace(tzinfo=ZoneInfo(TIMEZONE))
    utc = local.astimezone(ZoneInfo("UTC"))
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def download_drive_file(drive, file_id: str) -> io.BytesIO:
    request = drive.files().get_media(fileId=file_id)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    buf.seek(0)
    return buf


def upload_to_youtube(youtube, video_buf: io.BytesIO, row: dict) -> str:
    body = {
        "snippet": {
            "title": row["title"],
            "description": row.get("description", ""),
            "tags": [t.strip() for t in row.get("tags", "").split(",") if t.strip()],
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": to_rfc3339(row["publish_at"]),
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaIoBaseUpload(video_buf, mimetype="video/*", chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response["id"]


def main():
    creds = get_credentials()
    drive = build("drive", "v3", credentials=creds)
    youtube = build("youtube", "v3", credentials=creds)
    sheets = build("sheets", "v4", credentials=creds)

    spreadsheet_id = os.environ["SPREADSHEET_ID"]
    range_name = f"{SHEET_NAME}!A2:I"

    result = (
        sheets.spreadsheets()
        .values()
        .get(spreadsheetId=spreadsheet_id, range=range_name)
        .execute()
    )
    rows = result.get("values", [])

    updates = []
    for i, raw in enumerate(rows):
        raw = raw + [""] * (len(COLUMNS) - len(raw))  # pad short rows
        row = dict(zip(COLUMNS, raw))
        if row["status"].strip().lower() != "pending":
            continue

        sheet_row_number = i + 2  # account for header row
        print(f"Processing row {sheet_row_number}: {row['title']}")

        try:
            video_buf = download_drive_file(drive, row["drive_file_id"])
            video_id = upload_to_youtube(youtube, video_buf, row)
            updates.append(
                {
                    "range": f"{SHEET_NAME}!G{sheet_row_number}:H{sheet_row_number}",
                    "values": [["uploaded", video_id]],
                }
            )
            print(f"  -> uploaded as https://youtu.be/{video_id}")
        except Exception as exc:  # noqa: BLE001
            updates.append(
                {
                    "range": f"{SHEET_NAME}!G{sheet_row_number}:I{sheet_row_number}",
                    "values": [["error", "", str(exc)]],
                }
            )
            print(f"  -> ERROR: {exc}", file=sys.stderr)

    if updates:
        sheets.spreadsheets().values().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={"valueInputOption": "RAW", "data": updates},
        ).execute()
    else:
        print("No pending rows found.")


if __name__ == "__main__":
    main()
