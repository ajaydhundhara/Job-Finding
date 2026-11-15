"""Validated records, local persistence, and explainable matching."""
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

STATUSES = ("discovered", "shortlisted", "prepared", "applied", "responded", "interview", "offer", "rejected", "withdrawn")
PROFILE = {
    "name": "", "target_roles": [], "locations": [], "skills": [],
    "exclude_keywords": [], "remote_only": False, "resume_path": "",
    "work_authorization": "", "salary_expectations": "", "notes": "",
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def validate_profile(profile):
    if not isinstance(profile, dict):
        raise ValueError("Profile must be a JSON object")
    result = {**PROFILE, **profile}
    for key in ("target_roles", "locations", "skills", "exclude_keywords"):
        if not isinstance(result[key], list) or any(not isinstance(v, str) or not v.strip() for v in result[key]):
            raise ValueError(f"{key} must be a list of nonempty strings")
    for key in ("name", "resume_path", "work_authorization", "salary_expectations", "notes"):
        if not isinstance(result[key], str):
            raise ValueError(f"{key} must be a string")
    if not isinstance(result["remote_only"], bool):
        raise ValueError("remote_only must be true or false")
    return result


def canonical_url(value):
    if not isinstance(value, str):
        raise ValueError("Job URL must be text")
    parts = urlsplit(value.strip())
    if parts.scheme not in ("https", "http") or not parts.hostname or parts.username or parts.password:
        raise ValueError("Job URL must be an HTTP(S) URL without credentials")
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("gclid", "fbclid")]
    # Gmail conversation fragments identify distinct historical hiring processes.
    fragment = parts.fragment if parts.hostname == "mail.google.com" and re.fullmatch(r"(?:all|inbox|sent)/thread-f:\d+", parts.fragment) else ""
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), urlencode(sorted(query)), fragment))


def job_identity(url):
    """Compare LinkedIn posting IDs without changing saved URLs or merging history."""
    parts = urlsplit(canonical_url(url))
    if parts.hostname == "linkedin.com" or (parts.hostname or "").endswith(".linkedin.com"):
        match = re.fullmatch(r"/jobs/view/(?:.*-)?(\d+)/?", parts.path)
        if match:
            return "linkedin:" + match[1]
    return canonical_url(url)


def validate_job(job):
    if not isinstance(job, dict):
        raise ValueError("Each job must be a JSON object")
    result = {}
    for key in ("title", "company", "url"):
        if not isinstance(job.get(key), str) or not job[key].strip():
            raise ValueError(f"Job requires nonempty {key}")
        result[key] = job[key].strip()
    result["url"] = canonical_url(result["url"])
    for key in ("location", "description", "source", "source_id", "published_at", "updated_at"):
        value = job.get(key, "")
        if not isinstance(value, str):
            raise ValueError(f"Job {key} must be text")
        result[key] = value
    remote = job.get("remote")
    if remote is not None and not isinstance(remote, bool):
        raise ValueError("Job remote must be true, false, or null")
    result["remote"] = remote
    return result


def contains(text, phrase):
    # Boundaries prevent matching Java with JavaScript, or AI with 'paid'.
    return bool(re.search(r"(?<!\w)" + re.escape(phrase.casefold()) + r"(?!\w)", text.casefold()))


def rank(job, profile):
    text = " ".join(job[k] for k in ("title", "company", "location", "description"))
    roles = [x for x in profile["target_roles"] if contains(job["title"], x)]
    skills = [x for x in profile["skills"] if contains(text, x)]
    locations = [x for x in profile["locations"] if contains(job["location"], x)]
    excluded = [x for x in profile["exclude_keywords"] if contains(text, x)]
    blockers = []
    if profile["target_roles"] and not roles:
        blockers.append("No target role phrase in title")
    if profile["locations"] and not locations:
        blockers.append("Location does not match; remote does not imply worldwide eligibility")
    if profile["remote_only"] and not job["remote"]:
        blockers.append("Remote work is not confirmed")
    if excluded:
        blockers.append("Excluded keywords: " + ", ".join(excluded))
    points = (50 if roles else 0) + (20 if locations else 0)
    points += round(30 * len(skills) / len(profile["skills"])) if profile["skills"] else 0
    return {"score": points, "matched_roles": roles, "matched_skills": skills,
            "missing_keywords": [x for x in profile["skills"] if x not in skills],
            "blockers": blockers}


class Store:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()

    def init(self):
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        for filename, data in (("profile.json", PROFILE), ("sources.json", [])):
            if not (self.root / filename).exists():
                write_json(self.root / filename, data)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY, url TEXT NOT NULL UNIQUE,
                    data TEXT NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'discovered', note TEXT NOT NULL DEFAULT '',
                    applied_at TEXT, follow_up_on TEXT
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL,
                    at TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL
                );
            """)

    def require(self):
        if not (self.root / "jobs.sqlite3").exists():
            raise ValueError("Workspace is not initialized. Run jobs init first.")

    def connect(self):
        db = sqlite3.connect(self.root / "jobs.sqlite3")
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS activity (
            id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id),
            recorded_at TEXT NOT NULL, occurred_on TEXT NOT NULL, kind TEXT NOT NULL,
            note TEXT NOT NULL, channel TEXT NOT NULL DEFAULT '',
            stage TEXT NOT NULL DEFAULT '', reference TEXT NOT NULL DEFAULT '')""")
        return db

    def profile(self):
        return validate_profile(read_json(self.root / "profile.json"))

    def upsert(self, jobs):
        # Validate the complete import before starting a transaction.
        records = [validate_job(job) for job in jobs]
        inserted = 0
        with self.connect() as db:
            identities = {}
            for row in db.execute("SELECT id,url FROM jobs ORDER BY id"):
                identities.setdefault(job_identity(row["url"]), row["id"])
            for job in records:
                old_id = identities.get(job_identity(job["url"]))
                timestamp = now()
                if old_id:
                    db.execute("UPDATE jobs SET data=?, last_seen=? WHERE id=?",
                               (json.dumps(job), timestamp, old_id))
                else:
                    db.execute("INSERT INTO jobs(url,data,first_seen,last_seen) VALUES(?,?,?,?)",
                               (job["url"], json.dumps(job), timestamp, timestamp))
                    inserted += 1
                    identities[job_identity(job["url"])] = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        return {"received": len(records), "inserted": inserted, "updated": len(records) - inserted}

    def jobs(self):
        with self.connect() as db:
            rows = db.execute("SELECT * FROM jobs ORDER BY id").fetchall()
        return [{**json.loads(row["data"]), **{k: row[k] for k in row.keys() if k != "data"}} for row in rows]

    def get(self, job_id):
        for job in self.jobs():
            if job["id"] == job_id:
                return job
        raise ValueError(f"Unknown job ID: {job_id}")

    def status(self, job_id, status, note="", follow_up_on=None, applied_at=None):
        from .tracking import checked_day
        job = self.get(job_id)
        if status not in STATUSES:
            raise ValueError("Unknown status")
        if status == "applied" and not job["applied_at"] and not note.strip():
            raise ValueError("Record submission evidence with --note when marking applied")
        if applied_at:
            checked_day(applied_at)
        if follow_up_on:
            checked_day(follow_up_on, allow_future=True)
        applied_at = applied_at or job["applied_at"]
        if status == "applied" and not applied_at:
            applied_at = now()[:10]
        if status in ("rejected", "withdrawn", "offer"):
            follow_up_on = None
        elif follow_up_on is None:
            follow_up_on = job["follow_up_on"]
        with self.connect() as db:
            db.execute("UPDATE jobs SET status=?,note=?,follow_up_on=?,applied_at=? WHERE id=?",
                       (status, note, follow_up_on, applied_at, job_id))
            db.execute("INSERT INTO events(job_id,at,status,note) VALUES(?,?,?,?)", (job_id, now(), status, note))
            if status in ("applied", "responded", "interview", "offer", "rejected", "withdrawn"):
                kind = "reply" if status == "responded" else status
                occurred = applied_at if status == "applied" else now()[:10]
                db.execute("INSERT INTO activity(job_id,recorded_at,occurred_on,kind,note) VALUES(?,?,?,?,?)",
                           (job_id, now(), occurred, kind, note))
        return self.get(job_id)

    def history(self, job_id):
        self.get(job_id)
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT at,status,note FROM events WHERE job_id=? ORDER BY id", (job_id,))]
