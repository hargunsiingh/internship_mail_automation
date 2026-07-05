from __future__ import annotations

import argparse
import csv
import json
import os
import random
import smtplib
import ssl
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable
from urllib.parse import urlencode
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
STATE_PATH = DATA_DIR / "sent_log.csv"
PROFILE_PATH = DATA_DIR / "profile.json"
COMPANIES_PATH = DATA_DIR / "companies.csv"


@dataclass
class Settings:
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    from_name: str
    from_email: str
    telegram_bot_token: str
    telegram_chat_id: str
    resume_path: Path
    github_url: str
    linkedin_url: str
    max_emails_per_run: int
    run_duration_minutes: int
    min_delay_seconds: int
    max_delay_seconds: int
    min_match_score: int
    dry_run: bool


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env")
    return Settings(
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_username=os.getenv("SMTP_USERNAME", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        from_name=os.getenv("FROM_NAME", "Hargun Singh"),
        from_email=os.getenv("FROM_EMAIL", os.getenv("SMTP_USERNAME", "")),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        resume_path=Path(os.getenv("RESUME_PATH", r"C:\Users\Hargun\Documents\Hargun-resume-final.pdf")),
        github_url=os.getenv("GITHUB_URL", ""),
        linkedin_url=os.getenv("LINKEDIN_URL", ""),
        max_emails_per_run=int(os.getenv("MAX_EMAILS_PER_RUN", "6")),
        run_duration_minutes=int(os.getenv("RUN_DURATION_MINUTES", "60")),
        min_delay_seconds=int(os.getenv("MIN_DELAY_SECONDS", "240")),
        max_delay_seconds=int(os.getenv("MAX_DELAY_SECONDS", "600")),
        min_match_score=int(os.getenv("MIN_MATCH_SCORE", "45")),
        dry_run=env_bool("DRY_RUN", False),
    )


def load_profile() -> dict:
    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    settings = load_settings()
    if settings.github_url:
        profile["github_url"] = settings.github_url
    if settings.linkedin_url:
        profile["linkedin_url"] = settings.linkedin_url
    profile["resume_url"] = profile.get("resume_url", "")
    return profile


def load_companies() -> list[dict]:
    with COMPANIES_PATH.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def sent_keys() -> set[tuple[str, str]]:
    if not STATE_PATH.exists():
        return set()
    with STATE_PATH.open("r", encoding="utf-8", newline="") as handle:
        return {(row["company"].lower(), row["email"].lower()) for row in csv.DictReader(handle)}


def append_sent(row: dict, score: int, dry_run: bool) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    exists = STATE_PATH.exists()
    with STATE_PATH.open("a", encoding="utf-8", newline="") as handle:
        fields = ["sent_at", "company", "email", "role", "score", "dry_run"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow(
            {
                "sent_at": datetime.now().isoformat(timespec="seconds"),
                "company": row["company"],
                "email": row["email"],
                "role": row.get("role", ""),
                "score": score,
                "dry_run": str(dry_run).lower(),
            }
        )


def score_company(row: dict, profile: dict) -> tuple[int, list[str]]:
    haystack = " ".join(str(row.get(key, "")) for key in ["company", "role", "website", "notes", "keywords"]).lower()
    matched = []
    score = 0
    for keyword in profile["target_keywords"]:
        normalized_keyword = keyword.lower()
        keyword_tokens = [token for token in normalized_keyword.replace("/", " ").replace("-", " ").split() if len(token) > 1]
        if normalized_keyword in haystack or all(token in haystack for token in keyword_tokens):
            matched.append(keyword)
            score += 12
        elif any(token in haystack for token in keyword_tokens if token not in {"intern", "engineer"}):
            score += 5
    for strength in profile["strengths"]:
        tokens = {token for token in strength.lower().replace("/", " ").replace("-", " ").split() if len(token) > 2}
        if any(token in haystack for token in tokens):
            score += 4
    for avoid in profile["avoid_keywords"]:
        if avoid.lower() in haystack:
            score -= 30
    return max(score, 0), matched[:5]


def top_relevance_line(matches: list[str]) -> str:
    if not matches:
        return "your work looks aligned with my AI/ML, backend, and applied systems background"
    readable = ", ".join(matches[:3])
    return f"your work around {readable} is closely aligned with my background"


def build_email(row: dict, profile: dict, settings: Settings, matches: list[str]) -> EmailMessage:
    company = row["company"].strip()
    role = row.get("role", "Internship").strip() or "Internship"
    subject = f"Internship Application - Hargun Singh"
    relevance = top_relevance_line(matches)
    notes = row.get("notes", "").strip()
    first_paragraph = f"""Hello,

I hope you are doing well.

I am Hargun Singh, a third-year B.Tech student specializing in Internet of Things at the University School of Automation & Robotics (USAR), GGSIPU. I am writing to express my interest in any internship opportunities available within your organization."""

    fit_paragraph = (
        f"I have noticed {company}'s focus on {notes.rstrip('.')}, and {relevance}."
        if notes
        else f"I have noticed that {relevance}."
    )

    body = f"""{first_paragraph}

I have hands-on experience in Python development, backend development with FastAPI, AI/ML, automation, and database management. Through academic and personal projects, I have built AI-powered applications, automation workflows, and software solutions, which have strengthened my problem-solving and software engineering skills. I have also had the opportunity to work on projects recognized at the national level, further enhancing my ability to work in collaborative and fast-paced environments.

{fit_paragraph} I would be grateful to be considered for the {role} role or any suitable internship opportunity where I can contribute to your team.

Some relevant work from my profile:
- AI-based DDoS detection and mitigation research through DRDO/SIH 2024
- Real-time driver drowsiness detection using Python and OpenCV
- IoT and embedded projects using ESP32, Raspberry Pi, Firebase, Flask, and sensor data pipelines
- Open source backend optimization work with NexumDB

I have attached my resume for your review and would be grateful if you could consider my application for any suitable internship opportunities.

Regards,
Hargun Singh
B.Tech (Internet of Things), USAR - GGSIPU
Email: {profile["email"]}
Phone: {profile["phone"]}
LinkedIn: {profile["linkedin_url"]}
GitHub: {profile["github_url"]}
Resume: {profile["resume_url"]}
"""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.from_name} <{settings.from_email}>"
    msg["To"] = row["email"].strip()
    msg.set_content(body)

    resume_bytes = settings.resume_path.read_bytes()
    msg.add_attachment(
        resume_bytes,
        maintype="application",
        subtype="pdf",
        filename=settings.resume_path.name,
    )
    return msg


def send_email(message: EmailMessage, settings: Settings) -> None:
    context = ssl.create_default_context()
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
        server.starttls(context=context)
        server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(message)


def notify_telegram(text: str, settings: Settings) -> None:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return
    params = urlencode({"chat_id": settings.telegram_chat_id, "text": text})
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage?{params}"
    with urlopen(url, timeout=20) as response:
        response.read()


def candidate_rows(rows: Iterable[dict], profile: dict, settings: Settings) -> list[tuple[dict, int, list[str]]]:
    already_sent = sent_keys()
    candidates = []
    for row in rows:
        if not row.get("company") or not row.get("email"):
            continue
        key = (row["company"].lower(), row["email"].lower())
        if key in already_sent:
            continue
        score, matches = score_company(row, profile)
        if score >= settings.min_match_score:
            candidates.append((row, score, matches))
    candidates.sort(key=lambda item: item[1], reverse=True)
    return candidates


def validate(settings: Settings) -> None:
    if not settings.resume_path.exists():
        raise FileNotFoundError(f"Resume not found: {settings.resume_path}")
    if not settings.dry_run:
        missing = [
            name
            for name, value in {
                "SMTP_USERNAME": settings.smtp_username,
                "SMTP_PASSWORD": settings.smtp_password,
                "FROM_EMAIL": settings.from_email,
            }.items()
            if not value
        ]
        if missing:
            raise ValueError(f"Missing required email settings: {', '.join(missing)}")


def run(args: argparse.Namespace) -> int:
    settings = load_settings()
    if args.dry_run:
        settings.dry_run = True
    if args.max_emails is not None:
        settings.max_emails_per_run = args.max_emails
    validate(settings)

    LOG_DIR.mkdir(exist_ok=True)
    profile = load_profile()
    rows = load_companies()
    candidates = candidate_rows(rows, profile, settings)
    deadline = datetime.now() + timedelta(minutes=settings.run_duration_minutes)
    sent_count = 0

    for row, score, matches in candidates[: settings.max_emails_per_run]:
        if datetime.now() >= deadline:
            break
        message = build_email(row, profile, settings, matches)
        if settings.dry_run:
            print(f"[DRY RUN] Would send to {row['company']} <{row['email']}> score={score}")
        else:
            send_email(message, settings)
            notify_telegram(
                f"Sent internship email to {row['company']} for {row.get('role', 'Internship')} (match score {score}).",
                settings,
            )
            print(f"Sent to {row['company']} <{row['email']}> score={score}")
        if not settings.dry_run:
            append_sent(row, score, settings.dry_run)
        sent_count += 1

        if not settings.dry_run and sent_count < settings.max_emails_per_run and datetime.now() < deadline:
            delay = random.randint(settings.min_delay_seconds, settings.max_delay_seconds)
            remaining = max(0, int((deadline - datetime.now()).total_seconds()))
            time.sleep(min(delay, remaining))

    if sent_count == 0:
        print("No eligible unsent companies matched the profile threshold.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Send tailored internship outreach emails safely.")
    parser.add_argument("--dry-run", action="store_true", help="Preview selected recipients without sending email.")
    parser.add_argument("--max-emails", type=int, default=None, help="Override MAX_EMAILS_PER_RUN.")
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
