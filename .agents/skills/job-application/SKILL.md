---
name: job-application
description: Tailor truthful application materials and assist with an explicitly requested job application using the local tracker.
---

# Prepare and manage an application

From the Job-Finding repository, run `./jobs inspect ID` and `./jobs context`. Check the live employer page for availability and eligibility. Read the selected `JOBS_HOME` SOP when present.

Run `./jobs prepare ID` to create a packet with the source resume, job text, profile, matching evidence, and drafting instructions. If a packet exists, read it and preserve user edits. This command prepares inputs; it does not produce an AI-tailored resume by itself.

Preserve the user's source format. For LaTeX inputs, inspect the master `.tex` project and its compiler choice. The CLI copies only one file; copy the needed `.cls`, `.sty`, included sections, fonts, and assets into a job-specific project with relative paths intact. Preserve the original template and master content. Write a tailored `.tex`, compile using the existing engine when available, and inspect the resulting PDF for clipping, broken links, text extraction, and page count. If compilation is unavailable, deliver the source with a clear unverified-PDF status. Do not convert a requested LaTeX resume to Markdown. See `docs/profile-and-latex.md` in the repository for the local setup.

For Markdown inputs, write `resume-tailored.md`. Also prepare `cover-letter.md` (or the requested format) and `questions.md` inside the packet. Reorder and clarify supported experience while preserving dates, employers, credentials, and metrics. Do not invent answers to eligibility or demographic questions. Use document tooling only when a requested output format requires it.

After reviewing the actual drafts, mark `prepared` using `./jobs tracker set ID prepared --note DETAILS`. Keep submission separate from preparation. Use available browser or connected tools only when submission to that employer is explicitly authorized; follow their action-specific rules. User action may be needed for sign-in or verification.

Mark `applied` only after a visible confirmation or the user's report of successful submission. Use `./jobs tracker record ID applied --on YYYY-MM-DD --note DETAILS --channel CHANNEL`, with an optional `--reference` and `--follow-up-on`. Do not infer submission from an opened link or a prepared draft. Clarify unknown or approximate dates before entering a dated application. Uncertain submission outcomes require checking existing evidence before retrying.

Read `application_warnings` in inspect before recommending or submitting another application. Preserve prior interview and rejection history; check company aliases and recruiter cooldowns. Record user-reported replies and interview rounds with `tracker record` kinds `reply`, `interview_scheduled`, `interview_attended`, `offer`, `rejected`, or `withdrawn`, using the actual date and optional `--stage`. An invitation is not attendance. Late application entries must preserve later outcomes. After any tracking update, refresh `./jobs tracker report --output .job-finding/Application_Tracker.html` (or the selected JOBS_HOME equivalent). Use `tracker summary` for date-wise applications and conversion rates; leave unconfirmed history unconfirmed.

For user-confirmed historical interviews and rejections with unknown dates, record `interview_attended` and `rejected` events without `--on`; preserve an explicit date-unknown evidence note. Do not substitute today or demand an application date. These processes count in all-history interview/rejection totals and repeat warnings, but stay outside dated application conversion rates.

When importing email history, preserve the original research and its search limits in JOBS_HOME. Distinguish `assessment_completed`, `assessment_inferred`, `assessment_invited` and `interview_inferred` from `interview_attended`. Use `process_note` for uncertain outcomes, cancellations or expired links. Never turn an inferred company/requisition match into a confirmed rejection or company attendance record. Gmail history is evidence, not a verified open vacancy; use source `gmail_history` for separate history records and first check verified posting IDs for duplicates.

Consult the private `JOBS_HOME/applied-jobs/` register before recommending roles. Default `search` and `plan` suppress previously handled postings; use `--include-previous` only for deliberate review. For user-reported batch processing with unidentified closed/prior-application exceptions, record `application_batch_reviewed` for every handled posting, preserving the original status and known application dates. The event date is the batch report date, not a submission date. Save exact feedback and per-role exclusions in the private Applied Jobs register, distinguish unresolved outcomes, and refresh the application dashboard. Do not count all batch roles as newly applied or assign closed roles arbitrarily.
