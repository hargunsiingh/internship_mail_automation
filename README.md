# Internship Mail Automation

Conservative daily outreach automation for internship applications that:

- matches companies/roles against Hargun Singh's AI/ML, computer vision, IoT, edge AI, backend, and anomaly-detection profile
- sends tailored professional emails with resume attachment, GitHub, and LinkedIn in the signature
- sends a Telegram notification after each successful email
- avoids bulk-mail behavior with low hourly limits, random delays, duplicate protection, and dry-run support

## 1. Configure

Copy `.env.example` to `.env` and fill in values:

```powershell
Copy-Item .env.example .env
```

For Gmail, use an App Password, not your normal password:
https://support.google.com/accounts/answer/185833

Edit:

- `data/companies.csv` with the companies/startups and recruiter emails you want to contact
- `data/profile.json` if your GitHub/LinkedIn URLs need changing

## 2. Test without sending

```powershell
python .\src\internship_mailer.py --dry-run --max-emails 3
```

## 3. Send manually

```powershell
python .\src\internship_mailer.py --max-emails 3
```

## 4. Install Windows scheduled tasks

After `.env` is ready:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_scheduled_tasks.ps1
```

This creates four daily tasks:

- 09:00
- 12:00
- 18:00
- 21:00

Each run lasts up to one hour and sends at most the configured hourly cap.

## Deliverability Notes

Keep volume low. Cold email accounts are safer when you send a small number of genuinely personalized emails, avoid repeated content, include real contact details, and do not scrape or blast large lists.

