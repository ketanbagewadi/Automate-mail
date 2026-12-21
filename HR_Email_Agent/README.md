# HR Email Agent

## Get Gmail API access (free)
1. Open https://console.cloud.google.com and create a new project.
2. APIs & Services > Library > search "Gmail API" > Enable.
3. Open "Google Auth platform" > Get Started. Enter app name and your email, choose External.
4. Audience > Test users > add your own Gmail address.
5. Clients > Create Client > Desktop app > Create.
6. Download the JSON, rename it to credentials.json, put it in config/.

This is an OAuth client file, not an API key. Never share it or token.json.
In Testing mode, you sign in again every 7 days.

## Setup
    pip install -r requirements.txt

1. Add emails to input/hr_emails.csv (column "email"), or delete it and use hr_emails.txt.
2. Write your message in input/email_body.txt.
3. Add your resume as input/resume.pdf.
4. Set the subject in config/settings.json.

## Run
    python main.py --test you@gmail.com   # test on yourself first
    python main.py                        # real send, type SEND to approve

## Statuses (output/report.csv)
- accepted: Gmail took it (not proof of delivery)
- failed: permanent error
- unknown: check your Gmail Sent folder; if it is not there: python main.py --reset EMAIL
- pending: will be tried next run

Bounces appear in your Gmail inbox; the app does not track them.
Run only one copy at a time. Tests: python -m unittest
