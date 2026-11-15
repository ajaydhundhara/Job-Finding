---
name: job-followup
description: Review due job applications and prepare or send explicitly authorized, context-aware follow-ups.
---

# Follow up on applications

Run `./jobs followup due --days 7` from the Job-Finding repository, adapting the interval to the saved SOP or user instruction. Explicit follow-up dates override the default. Use the configured `JOBS_HOME` if set.

Inspect each due record with `./jobs inspect ID`. If authorized email access is available, check the relevant application conversation for a reply, rejection, interview, or recent follow-up before drafting. Otherwise state that inbox status is unverified. Update the local status when the evidence supports it; do not send a stale reminder.

Use `./jobs followup draft ID` as a starting point, then tailor it to the actual conversation. Verify the recipient from a real posting or correspondence; never guess their email. Draft generation does not send anything.

Send only when the user has explicitly authorized the recipient and follow-up. Use a connected email tool or browser and observe its permission rules. After confirmed sending, record the message reference and next follow-up date using `./jobs tracker record ID followup --on YYYY-MM-DD --note DETAILS --reference REFERENCE`, optionally setting `--follow-up-on YYYY-MM-DD`. The default reminder interval restarts from this actual sent date. Drafting alone must not advance the date.

Create a schedule only if requested. Use available automation tooling, preserve the user's cadence, and notify on meaningful changes. The CLI's due command is a one-shot query, not a background scheduler.

Record replies, interview invitations, actual attendance and outcomes with dated `tracker record` events. Replies and closed processes stop application reminders. No response recorded means no reply is saved locally, not that an inbox was verified. Refresh `./jobs tracker report --output .job-finding/Application_Tracker.html` (or the selected JOBS_HOME equivalent) after tracking updates.

For user-confirmed historical interviews and rejections with unknown dates, record `interview_attended` and `rejected` events without `--on`; preserve an explicit date-unknown evidence note. Do not substitute today or demand an application date. These processes count in all-history interview/rejection totals and repeat warnings, but stay outside dated application conversion rates.
