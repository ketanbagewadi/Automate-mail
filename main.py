import argparse
import logging
import random
import sys
import time
from pathlib import Path

from modules import duplicate_checker, email_builder, email_validator, input_handler, report_generator
from modules.delivery_tracker import Tracker
from modules.retry_manager import SendError, send_with_retry

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="HR Email Agent")
    parser.add_argument("--test", metavar="YOUR_EMAIL", help="send one test email to yourself")
    parser.add_argument("--reset", metavar="EMAIL", help="allow a failed/unknown address again")
    args = parser.parse_args()

    (ROOT / "logs").mkdir(exist_ok=True)
    (ROOT / "output").mkdir(exist_ok=True)
    logging.basicConfig(
        filename=ROOT / "logs" / "app.log", level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    tracker = Tracker(ROOT / "output" / "history.db")

    if args.reset:
        email = args.reset.strip().lower()
        row = tracker.get(email)
        if not row or row["status"] == "accepted":
            print("Nothing to reset (accepted emails are never resent).")
        else:
            tracker.save(email, "pending", 0)
            print(f"{email} can be sent again.")
        return

    settings = input_handler.load_settings(ROOT / "config" / "settings.json")
    body = input_handler.load_body(ROOT / "input" / "email_body.txt")
    name, data = input_handler.load_resume(ROOT / "input" / "resume.pdf")

    if args.test:
        targets = [args.test]
    else:
        emails, invalid = email_validator.validate(input_handler.load_emails(ROOT / "input"))
        eligible, skipped = duplicate_checker.split(emails, tracker)
        room = max(0, settings["daily_limit"] - tracker.sent_last_24h())
        targets = eligible[:room]
        print(f"Valid: {len(emails)} | Invalid: {len(invalid)} | "
              f"Skipped: {len(skipped)} | Sending now: {len(targets)} | "
              f"Left for later: {len(eligible) - len(targets)}")
        for entry in invalid:
            print(f"  invalid: {entry}")
        for email, status in skipped:
            print(f"  skipped ({status}): {email}")

    if not targets:
        print("Nothing to send.")
        report_generator.write(tracker.all(), ROOT / "output" / "report.csv")
        return

    print("\n----- PREVIEW -----")
    print("To:", *targets, sep="\n  ")
    print(f"Subject: {settings['subject']}\nAttachment: {name}\n\n{body}")
    print("-------------------")
    if input("Type SEND to continue: ").strip() != "SEND":
        print("Cancelled. Nothing was sent.")
        return

    from modules.gmail_sender import GmailSender
    sender = GmailSender(ROOT / "config")

    def build(to):
        return email_builder.build(to, settings["subject"], body, name, data)

    if args.test:
        try:
            sender.send(build(args.test))
            print("Test accepted by Gmail. Check your inbox.")
        except SendError as e:
            print("Test not confirmed:", e)
        return

    try:
        for i, email in enumerate(targets):
            status = send_with_retry(
                sender, build(email), tracker, email,
                settings["max_attempts"], settings["retry_base_seconds"],
            )
            if status == "stop":
                print("Stopped: quota or login problem. See logs/app.log")
                break
            print(f"[{i + 1}/{len(targets)}] {email}: {status}")
            if i < len(targets) - 1:
                time.sleep(random.uniform(settings["min_delay_seconds"], settings["max_delay_seconds"]))
    except KeyboardInterrupt:
        print("\nStopped by you.")
    finally:
        report_generator.write(tracker.all(), ROOT / "output" / "report.csv")

    counts = {}
    for row in tracker.all():
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print("All-time summary:", counts)
    print("Report: output/report.csv")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"Error: {e}")
