# Job Mailer

Sends your resume to a list of HR/company emails through the Gmail API.
No AI, no database, one individual mail per recipient (no CC/BCC).

## Folder structure
```
job-mailer/
├── main.py            # the whole app
├── emails.csv         # one column: mail
├── resume.pdf         # YOU add this
├── template.txt       # line 1 = subject, rest = body
├── credentials.json   # YOU download from Google Cloud
├── token.json         # auto-created after first login
├── sent_log.txt       # auto-created log (prevents duplicates)
├── requirements.txt
└── README.md
```

## 1. Google Cloud + Gmail API setup
1. Go to https://console.cloud.google.com and sign in with the Gmail you will send from.
2. Create a project: top bar -> **New Project** -> name it `job-mailer`.
3. Enable the API: **APIs & Services -> Library** -> search **Gmail API** -> **Enable**.
4. **APIs & Services -> OAuth consent screen** (may appear as "Google Auth Platform"):
   - User type: **External**. Fill app name and your email.
   - Leave the app in **Testing** mode.
   - Under **Test users** (or "Audience"), **add your own Gmail address**.
5. Add scope (Data Access / Scopes): `https://www.googleapis.com/auth/gmail.send`.
6. **APIs & Services -> Credentials -> Create Credentials -> OAuth client ID**
   - Application type: **Desktop app**. Create.
   - Click **Download JSON**, rename it to `credentials.json`, put it in the project folder.

## 2. Install (Linux)
```bash
cd job-mailer
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 3. Prepare your files
- Copy your resume to `resume.pdf` in this folder.
- Edit `template.txt` (line 1 subject, body below).
- Put recipients in `emails.csv` (header `mail`, one address per row).

## 4. Run
```bash
python main.py --dry-run     # check everything, sends nothing
python main.py               # real run
```
First real run opens a browser for Google login. Click Allow (you may see
"Google hasn't verified this app" -> Advanced -> Continue; it is your own app).
This creates `token.json`.

Options:
```bash
python main.py --daily-limit 30 --min-delay 40 --max-delay 90
```
Defaults: 40 mails/day, 30-90 seconds random gap.

**Headless server?** The login needs a browser. Run once on your laptop,
then copy `token.json` to the server.

**Token expires every 7 days** while the app is in Testing mode. The script
just asks you to log in again. This is normal.

## 5. How it works
1. Reads `emails.csv`, removes duplicates, rejects badly formatted addresses.
2. Reads subject/body from `template.txt` and checks `resume.pdf`.
3. Reads `sent_log.txt` and skips addresses already accepted before.
4. Applies the daily limit (counted from the log, so reruns are safe).
5. Logs in with OAuth (send-only permission).
6. Sends one mail per recipient with the resume attached, waiting a random delay between mails.
7. Prints status for each address and a final summary.
   If Gmail reports a quota/rate limit, the run stops safely.

## Status meanings
- `ACCEPTED BY GMAIL` - Gmail took the mail for sending. **Not proof of delivery.**
  Check your inbox for "Mail Delivery Subsystem" bounce messages later.
- `FAILED` - invalid address or Gmail/API error (reason shown).
- `SKIPPED` - already sent earlier, daily limit hit, or run stopped early.

## Security
- Never share or upload `credentials.json` and `token.json`.
- To revoke access: https://myaccount.google.com/permissions
