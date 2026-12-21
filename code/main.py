#!/usr/bin/env python3
"""Simple bulk job-application mailer using the Gmail API (no AI, no database)."""

import argparse
import base64
import csv
import random
import re
import sys
import time
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

BASE = Path(__file__).resolve().parent
CSV_FILE = BASE / "emails.csv"
RESUME_FILE = BASE / "resume.pdf"
TEMPLATE_FILE = BASE / "template.txt"
LOG_FILE = BASE / "sent_log.txt"
CREDENTIALS_FILE = BASE / "credentials.json"
TOKEN_FILE = BASE / "token.json"

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]  # send only, cannot read inbox
MAX_ATTACHMENT_MB = 20
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")


# ---------- input helpers ----------
def load_recipients():
    """Return (valid_emails, invalid_entries). Duplicates are removed."""
    if not CSV_FILE.exists():
        sys.exit(f"ERROR: {CSV_FILE.name} not found.")
    valid, invalid, seen = [], [], set()
    with open(CSV_FILE, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "mail" not in [h.strip().lower() for h in reader.fieldnames]:
            sys.exit("ERROR: emails.csv must have one column named 'mail'.")
        key = next(h for h in reader.fieldnames if h.strip().lower() == "mail")
        for row in reader:
            addr = (row.get(key) or "").strip()
            if not addr:
                continue
            low = addr.lower()
            if low in seen:
                continue
            seen.add(low)
            (valid if EMAIL_RE.match(addr) else invalid).append(addr)
    return valid, invalid


def load_template():
    """Line 1 = subject, then body (blank line after subject is optional)."""
    if not TEMPLATE_FILE.exists():
        sys.exit(f"ERROR: {TEMPLATE_FILE.name} not found.")
    text = TEMPLATE_FILE.read_text(encoding="utf-8").strip("\n")
    lines = text.splitlines()
    if len(lines) < 2:
        sys.exit("ERROR: template.txt needs a subject on line 1 and a body below it.")
    subject = re.sub(r"^subject:\s*", "", lines[0].strip(), flags=re.I)
    body = "\n".join(lines[1:]).strip("\n")
    if not subject or not body:
        sys.exit("ERROR: template.txt subject or body is empty.")
    return subject, body


def load_resume():
    if not RESUME_FILE.exists():
        sys.exit(f"ERROR: {RESUME_FILE.name} not found. Put your resume in the project folder.")
    data = RESUME_FILE.read_bytes()
    if not data.startswith(b"%PDF"):
        sys.exit("ERROR: resume.pdf does not look like a valid PDF.")
    if len(data) > MAX_ATTACHMENT_MB * 1024 * 1024:
        sys.exit(f"ERROR: resume.pdf is larger than {MAX_ATTACHMENT_MB} MB.")
    return data


# ---------- log helpers (plain text, no database) ----------
def read_log():
    """Return (set of already accepted emails, number accepted today)."""
    accepted, today_count = set(), 0
    today = datetime.now().strftime("%Y-%m-%d")
    if LOG_FILE.exists():
        for line in LOG_FILE.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) >= 3 and parts[2] == "ACCEPTED":
                accepted.add(parts[1].lower())
                if parts[0].startswith(today):
                    today_count += 1
    return accepted, today_count


def write_log(email, status):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')}\t{email}\t{status}\n")


# ---------- Gmail ----------
def get_service():
    """Authenticate with OAuth 2.0 and return a Gmail API service."""
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    if not CREDENTIALS_FILE.exists():
        sys.exit("ERROR: credentials.json not found. Follow the setup steps in README.md.")

    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if creds and not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError:
                creds = None  # token expired/revoked -> log in again
        else:
            creds = None
    if not creds:
        flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
        creds = flow.run_local_server(port=0)
    TOKEN_FILE.write_text(creds.to_json())
    try:
        TOKEN_FILE.chmod(0o600)
    except OSError:
        pass
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def build_message(to_addr, subject, body, resume_bytes):
    msg = EmailMessage()
    msg["To"] = to_addr  # one recipient per mail: no CC / BCC
    msg["Subject"] = subject
    msg.set_content(body)
    msg.add_attachment(resume_bytes, maintype="application", subtype="pdf",
                       filename=RESUME_FILE.name)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return {"raw": raw}


def send_one(service, to_addr, subject, body, resume_bytes):
    """Return (ok, message, stop_run). stop_run=True when Gmail limits us."""
    from googleapiclient.errors import HttpError

    payload = build_message(to_addr, subject, body, resume_bytes)
    for attempt in range(3):
        try:
            service.users().messages().send(userId="me", body=payload).execute()
            return True, "", False
        except HttpError as e:
            code = e.resp.status
            reason = str(e)
            limited = code == 429 or (code == 403 and "rate" in reason.lower()) \
                or "quota" in reason.lower()
            if limited:
                return False, f"Gmail limit reached (HTTP {code})", True
            if code in (500, 502, 503, 504) and attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            if code in (401, 403):
                return False, f"Auth/permission error (HTTP {code})", True
            return False, f"HTTP {code}", False
        except Exception as e:  # network errors etc.
            if attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            return False, f"{type(e).__name__}: {e}", False
    return False, "Unknown error", False


# ---------- main ----------
def main():
    p = argparse.ArgumentParser(description="Send job-application emails with your resume via Gmail API.")
    p.add_argument("--dry-run", action="store_true", help="Check everything but do not send or log.")
    p.add_argument("--daily-limit", type=int, default=40, help="Max mails accepted per day (default 40).")
    p.add_argument("--min-delay", type=int, default=30, help="Min seconds between mails (default 30).")
    p.add_argument("--max-delay", type=int, default=90, help="Max seconds between mails (default 90).")
    args = p.parse_args()
    if args.min_delay > args.max_delay:
        sys.exit("ERROR: --min-delay cannot be greater than --max-delay.")

    valid, invalid = load_recipients()
    subject, body = load_template()
    resume = load_resume()
    already, today_count = read_log()

    total = len(valid) + len(invalid)
    results = []  # (email, status_text)
    accepted = failed = skipped = 0

    for bad in invalid:
        results.append((bad, "FAILED - INVALID EMAIL ADDRESS"))
        failed += 1

    todo = []
    for addr in valid:
        if addr.lower() in already:
            results.append((addr, "SKIPPED - already accepted earlier (see sent_log.txt)"))
            skipped += 1
        else:
            todo.append(addr)

    remaining = max(0, args.daily_limit - today_count)
    to_send, over_limit = todo[:remaining], todo[remaining:]
    for addr in over_limit:
        results.append((addr, "SKIPPED - daily limit reached, run again tomorrow"))
        skipped += 1

    print(f"Recipients: {total} | to send now: {len(to_send)} | daily limit: {args.daily_limit} "
          f"(already today: {today_count})")
    print(f"Subject: {subject}\n")

    if args.dry_run:
        for addr in to_send:
            print(f"{addr} - DRY RUN (would send)")
        for addr, status in results:
            print(f"{addr} - {status}")
        print("\nDry run only. Nothing was sent.")
        return

    service = get_service() if to_send else None
    stopped = False
    for i, addr in enumerate(to_send):
        ok, err, stop = send_one(service, addr, subject, body, resume)
        if ok:
            status = "ACCEPTED BY GMAIL"
            accepted += 1
            write_log(addr, "ACCEPTED")
        else:
            status = f"FAILED - {err}"
            failed += 1
            write_log(addr, f"FAILED: {err}")
        results.append((addr, status))
        print(f"{addr} - {status}")
        if stop:
            stopped = True
            for rest in to_send[i + 1:]:
                results.append((rest, "SKIPPED - run stopped early"))
                skipped += 1
            print("\nStopping early because of a Gmail limit or permission problem.")
            break
        if i < len(to_send) - 1:
            time.sleep(random.randint(args.min_delay, args.max_delay))

    print("\n===== FULL STATUS =====")
    for addr, status in results:
        print(f"{addr} - {status}")

    print("\n===== SUMMARY =====")
    print(f"Total email addresses      : {total}")
    print(f"Accepted by Gmail          : {accepted}")
    print(f"Failed                     : {failed}")
    print(f"Skipped (not attempted)    : {skipped}")
    print("\nNOTE: 'ACCEPTED BY GMAIL' only means Gmail took the mail for sending.")
    print("It does NOT confirm delivery to the recipient's inbox. Bounce messages")
    print("(from 'Mail Delivery Subsystem') may arrive in your Gmail inbox later.")
    if stopped:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted. Progress is saved in sent_log.txt.")
        sys.exit(130)
