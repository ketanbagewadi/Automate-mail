import csv
import json
import re
from pathlib import Path


def load_settings(path):
    s = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not s["subject"].strip() or "[" in s["subject"]:
        raise ValueError("Set your real subject in config/settings.json")
    if not 0 <= s["min_delay_seconds"] <= s["max_delay_seconds"]:
        raise ValueError("Check the delay values in config/settings.json")
    return s


def load_emails(input_dir):
    """Read hr_emails.csv, or hr_emails.txt if there is no CSV."""
    csv_path = Path(input_dir) / "hr_emails.csv"
    txt_path = Path(input_dir) / "hr_emails.txt"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig", newline="") as f:
            rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
        if not rows:
            return []
        header = [c.strip().lower() for c in rows[0]]
        col = next((i for i, h in enumerate(header) if "mail" in h and "@" not in h), None)
        if col is not None:
            rows = rows[1:]
        col = col or 0
        return [r[col].strip() for r in rows if len(r) > col and r[col].strip()]
    if txt_path.exists():
        text = txt_path.read_text(encoding="utf-8-sig")
        return [x.strip() for x in re.split(r"[,;\n]", text) if x.strip()]
    raise FileNotFoundError("Add input/hr_emails.csv or input/hr_emails.txt")


def load_body(path):
    body = Path(path).read_text(encoding="utf-8-sig")
    if not body.strip() or "Replace this text" in body:
        raise ValueError("Write your own email in input/email_body.txt")
    return body


def load_resume(path):
    path = Path(path)
    data = path.read_bytes()
    if not data.startswith(b"%PDF"):
        raise ValueError(f"{path.name} is not a valid PDF")
    if len(data) > 15 * 1024 * 1024:
        raise ValueError("Resume is larger than 15 MB")
    return path.name, data
