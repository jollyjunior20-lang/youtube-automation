"""
One-time local setup: run this on your own machine (not in CI) to obtain a
refresh token for the Google account that owns the YouTube channel, the Drive
folder, and the spreadsheet.

Usage:
    1. In Google Cloud Console, create an OAuth 2.0 Client ID of type
       "Desktop app". Download its client_secret.json into this scripts/
       folder (or pass --client-secret <path>).
    2. Run: python scripts/auth_setup.py
    3. A browser window opens for you to sign in and consent.
    4. The script prints CLIENT_ID, CLIENT_SECRET, and REFRESH_TOKEN.
       Save these as GitHub Actions repository secrets:
         GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN
"""
import argparse

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-secret", default="scripts/client_secret.json")
    args = parser.parse_args()

    flow = InstalledAppFlow.from_client_secrets_file(args.client_secret, SCOPES)
    creds = flow.run_local_server(port=0)

    print("\nSave these as GitHub Actions secrets:\n")
    print(f"GOOGLE_CLIENT_ID={creds.client_id}")
    print(f"GOOGLE_CLIENT_SECRET={creds.client_secret}")
    print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token}")


if __name__ == "__main__":
    main()
