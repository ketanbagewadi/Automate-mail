import base64
import os
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from .retry_manager import SendError

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


class GmailSender:
    def __init__(self, config_dir):
        config_dir = Path(config_dir)
        token = config_dir / "token.json"
        creds = None
        if token.exists():
            creds = Credentials.from_authorized_user_file(token, SCOPES)
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError:
                creds = None
        if not creds or not creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file(
                config_dir / "credentials.json", SCOPES
            )
            creds = flow.run_local_server(port=0)
        token.write_text(creds.to_json())
        os.chmod(token, 0o600)
        self.service = build("gmail", "v1", credentials=creds)

    def send(self, message):
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        try:
            result = self.service.users().messages().send(
                userId="me", body={"raw": raw}
            ).execute()
            return result["id"]
        except HttpError as e:
            code = e.resp.status
            text = f"HTTP {code}: {e.reason}"
            details = (e.content or b"").decode(errors="ignore")
            if code == 429 or (code == 403 and "ratelimitexceeded" in details.lower()):
                raise SendError("temporary", text)
            if code in (401, 403):
                raise SendError("stop", text)
            if 400 <= code < 500:
                raise SendError("permanent", text)
            raise SendError("unknown", text)
        except Exception as e:
            # Timeout or network drop: Gmail may or may not have the email.
            raise SendError("unknown", type(e).__name__)
