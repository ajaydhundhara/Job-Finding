"""Dated application evidence, follow-up summaries and repeat-application checks."""
import re
from datetime import date, timedelta

from .core import job_identity, now

KINDS = ("applied", "reply", "interview_scheduled", "interview_attended", "followup", "offer", "rejected", "withdrawn",
         "application_batch_reviewed", "assessment_invited", "assessment_completed", "assessment_inferred", "interview_inferred", "process_note")
TERMINAL = ("offer", "rejected", "withdrawn")


def checked_day(value, allow_future=False):
    try:
        result = date.fromisoformat(value)
    except (ValueError, TypeError) as exc:
        raise ValueError("Use a date in YYYY-MM-DD format") from exc
    if not allow_future and result > date.today():
        raise ValueError("A completed event cannot be in the future")
    return result.isoformat()


def company_key(company):
    return " ".join(re.findall(r"\w+", company.casefold()))


def activity(store):
    with store.connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM activity ORDER BY occurred_on,id")]


def record(store, job_id, kind, occurred_on, note, channel="", stage="", reference="", follow_up_on=None):
    if kind not in KINDS:
        raise ValueError("Unknown application event")
    if not occurred_on and kind in ("applied", "followup"):
        raise ValueError("An application or sent follow-up requires its actual date")
    # An empty stored date explicitly means unknown; recorded_at is never an invented event date.
    occurred_on = checked_day(occurred_on, allow_future=kind in ("interview_scheduled", "assessment_invited")) if occurred_on else ""
    if not note.strip():
        raise ValueError("Record the user's confirmation or other evidence with --note")
    if follow_up_on:
        checked_day(follow_up_on, allow_future=True)
    job = store.get(job_id)
    if kind == "followup" and not job["applied_at"]:
        raise ValueError("Record the application before recording a follow-up")
    status = {"assessment_invited": "responded", "assessment_completed": "responded",
              "assessment_inferred": "responded", "interview_inferred": "responded", "process_note": "responded",
              "reply": "responded", "interview_scheduled": "interview", "interview_attended": "interview"}.get(kind, kind)
    if kind in ("followup", "application_batch_reviewed"):
        status = job["status"]
    # A late entry must not reopen an already closed process or demote an interview.
    if kind not in ("followup", "application_batch_reviewed", *TERMINAL):
        order = {"discovered": 0, "shortlisted": 0, "prepared": 0, "applied": 1, "responded": 2, "interview": 3,
                 "offer": 4, "rejected": 4, "withdrawn": 4}
        if order[job["status"]] > order[status]:
            status = job["status"]
    applied = job["applied_at"]
    if kind == "applied":
        applied = min(applied, occurred_on) if applied else occurred_on
    next_followup = follow_up_on if kind == "followup" else follow_up_on or job["follow_up_on"]
    if status in TERMINAL:
        next_followup = None
    timestamp = now()
    with store.connect() as db:
        db.execute("INSERT INTO activity(job_id,recorded_at,occurred_on,kind,note,channel,stage,reference) VALUES(?,?,?,?,?,?,?,?)",
                   (job_id, timestamp, occurred_on, kind, note, channel, stage, reference))
        db.execute("UPDATE jobs SET status=?,applied_at=?,note=?,follow_up_on=? WHERE id=?",
                   (status, applied, note, next_followup, job_id))
        db.execute("INSERT INTO events(job_id,at,status,note) VALUES(?,?,?,?)", (job_id, timestamp, status, note))
    return {"job": store.get(job_id), "event": {"kind": kind, "occurred_on": occurred_on, "note": note},
            "recorded_only": True}


def records(store, as_of=None, days=7):
    today = date.fromisoformat(as_of or date.today().isoformat())
    groups = {}
    for job in store.jobs():
        groups.setdefault(job_identity(job["url"]), []).append(job)
    events = activity(store)
    with store.connect() as db:
        legacy = [dict(r) for r in db.execute("SELECT job_id,status,at FROM events")]
    result = []
    for identity, jobs in groups.items():
        ids = {j["id"] for j in jobs}
        ev = [e for e in events if e["job_id"] in ids]
        old = [e for e in legacy if e["job_id"] in ids]
        applications = [j["applied_at"] for j in jobs if j["applied_at"] and j["applied_at"] <= today.isoformat()]
        applications += [e["occurred_on"] for e in ev if e["kind"] == "applied" and e["occurred_on"] <= today.isoformat()]
        dated = [e for e in ev if e["occurred_on"] <= today.isoformat()]
        # Scheduled interviews establish an invitation now; attended requires an actual dated event.
        invited = any(e["kind"] in ("interview", "interview_scheduled", "interview_attended") for e in ev)
        invited = invited or any(e["status"] == "interview" for e in old) or any(j["status"] == "interview" for j in jobs)
        replied = invited or any(e["kind"] in ("reply", "offer", "rejected") for e in dated)
        replied = replied or any(e["status"] in ("responded", "interview", "offer", "rejected") for e in old)
        replied = replied or any(j["status"] in ("responded", "interview", "offer", "rejected") for j in jobs)
        attended = [e for e in dated if e["kind"] == "interview_attended"]
        priority = {"discovered": 0, "shortlisted": 1, "prepared": 2, "applied": 3, "responded": 4,
                    "interview": 5, "withdrawn": 6, "rejected": 7, "offer": 8}
        representative = max(jobs, key=lambda j: (priority[j["status"]], j["id"]))
        applied_on = min(applications) if applications else None
        last_contact = max([e["occurred_on"] for e in dated if e["kind"] in ("applied", "followup")] + ([applied_on] if applied_on else []), default=None)
        explicit = [j["follow_up_on"] for j in jobs if j["follow_up_on"]]
        due = min(explicit) if explicit else (date.fromisoformat(last_contact) + timedelta(days=days)).isoformat() if last_contact else None
        batch_reviewed = any(e["kind"] == "application_batch_reviewed" for e in ev)
        waiting = bool(applied_on and not replied and representative["status"] not in TERMINAL)
        result.append({**representative, "identity": identity, "linked_ids": sorted(ids),
                       "applied_at": applied_on, "application_batch_reviewed": batch_reviewed, "reply_recorded": bool(replied), "interview_recorded": bool(invited),
                       "interview_attended": bool(attended),
                       "interview_completion_inferred": any(e["kind"] == "interview_inferred" for e in dated),
                       "assessment_completed": any(e["kind"] == "assessment_completed" for e in dated),
                       "assessment_completion_inferred": any(e["kind"] == "assessment_inferred" for e in dated), "waiting_days": (today-date.fromisoformat(applied_on)).days if waiting else None,
                       "response_state": "reply recorded" if replied else "no response recorded" if applied_on else "batch handled; individual application/closed outcome unconfirmed" if batch_reviewed else "application not recorded",
                       "followup_due_on": due if waiting else None, "followup_due": bool(waiting and due and due <= today.isoformat()),
                       "timeline": ev})
    return result


def warning_index(rows):
    companies = {}
    for row in rows:
        if row["interview_recorded"]:
            companies.setdefault(company_key(row["company"]), []).append(row)
    return {"identity": {r["identity"]: r for r in rows}, "interview_company": companies}


def warnings(job, rows):
    index = warning_index(rows) if isinstance(rows, list) else rows
    same = index["identity"].get(job_identity(job["url"]))
    result = []
    if same and (same["application_batch_reviewed"] or same["applied_at"] or same["interview_recorded"] or same["status"] in ("responded", *TERMINAL)):
        result.append({"reason": "previous_application_or_process", "ids": same["linked_ids"], "batch_reviewed": same["application_batch_reviewed"], "status": same["status"], "applied_on": same["applied_at"]})
    previous = index["interview_company"].get(company_key(job["company"]), [])
    if previous:
        result.append({"reason": "previous_interview_at_company", "ids": [r["id"] for r in previous],
                       "attendance_confirmed": any(r["interview_attended"] for r in previous),
                       "detail": "Prior interview process or invitation exists. Verify attendance, outcome and any recruiter cooldown before reapplying; this is not a permanent company ban."})
    return result


def summary(store, as_of=None, days=7, since=None, until=None):
    rows = records(store, as_of, days)
    applications = [r for r in rows if r["applied_at"] and (not since or r["applied_at"] >= since) and (not until or r["applied_at"] <= until)]
    interviews = sum(r["interview_recorded"] for r in applications)
    dates = {}
    for r in applications:
        dates[r["applied_at"]] = dates.get(r["applied_at"], 0) + 1
    return {"as_of": as_of or date.today().isoformat(), "applications": len(applications), "replies": sum(r["reply_recorded"] for r in applications),
            "interview_conversions": interviews, "interviews_attended": sum(r["interview_attended"] for r in applications),
            "batch_reviewed_roles_all_history": sum(r["application_batch_reviewed"] for r in rows),
            "interview_processes_all_history": sum(r["interview_recorded"] for r in rows),
            "attended_processes_all_history": sum(r["interview_attended"] for r in rows),
            "inferred_interview_processes_all_history": sum(r["interview_completion_inferred"] for r in rows),
            "completed_assessment_processes_all_history": sum(r["assessment_completed"] for r in rows),
            "inferred_assessment_processes_all_history": sum(r["assessment_completion_inferred"] for r in rows),
            "rejections_all_history": sum(r["status"] == "rejected" for r in rows),
            "interview_conversion_percent": round(100*interviews/len(applications), 1) if applications else None,
            "no_response_recorded": sum(r["response_state"] == "no response recorded" and r["status"] not in TERMINAL for r in applications),
            "followups_due": sum(r["followup_due"] for r in applications),
            "by_application_date": dict(sorted(dates.items())),
            "processes_missing_application_date": [r["id"] for r in rows if not r["applied_at"] and (r["reply_recorded"] or r["interview_recorded"])],
            "definition": "Conversion counts unique job postings with a recorded interview invitation or attendance, including later rejections. No response recorded is not inbox verification. Date filters select application cohorts; outcomes reflect records available now."}
