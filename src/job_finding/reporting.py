"""Private, standalone application progress report. No external scripts or requests."""
import html
from pathlib import Path
from urllib.parse import urlsplit

from .tracking import records, summary


def application_report(store, output, as_of, days=7, since=None, until=None):
    stats = summary(store, as_of, days, since, until)
    rows = records(store, as_of, days)
    applications = [r for r in rows if r['applied_at'] or r['reply_recorded'] or r['interview_recorded'] or r['application_batch_reviewed']]
    applications = [r for r in applications if (not since or (r['applied_at'] and r['applied_at'] >= since))
                    and (not until or (r['applied_at'] and r['applied_at'] <= until))]
    applications.sort(key=lambda r: (r['applied_at'] or '', r['id']), reverse=True)
    esc = html.escape
    body = []
    for r in applications:
        entries = []
        for e in r['timeline']:
            links = ' '.join(f"<a href='{esc(url, quote=True)}'>Source thread</a>" for url in e['reference'].splitlines()
                             if urlsplit(url).scheme in ('http', 'https'))
            entries.append(f"<li>{esc(e['occurred_on'] or 'Date unconfirmed')} · {esc(e['kind'])} · {esc(e['stage'])} · {esc(e['channel'])}<br>{esc(e['note'])}<br>{links}</li>")
        timeline = ''.join(entries) or '<li>Historical status recorded; detailed event dates are unconfirmed.</li>'

        flags = ' · '.join(label for field, label in (('application_batch_reviewed', 'Batch handled — excluded from new shortlists'), ('interview_completion_inferred', 'Interview completion inferred'), ('assessment_completed', 'Assessment completed'), ('assessment_completion_inferred', 'Assessment completion inferred')) if r[field])
        details = f"<p>{esc(flags)}</p><details><summary>History</summary><ul>{timeline}</ul></details>"
        body.append(f"<tr><td>{r['id']}</td><td>{esc(r['applied_at'] or 'Unconfirmed')}</td><td><b>{esc(r['company'])}</b><br><a href='{esc(r['url'], quote=True)}'>{esc(r['title'])}</a></td>"
                    f"<td>{esc('Handled · outcome unconfirmed' if r['application_batch_reviewed'] and r['status'] in ('discovered', 'shortlisted', 'prepared') else r['status'])}<br>{esc(r['response_state'])}</td><td>{'Yes' if r['interview_recorded'] else '—'} / {'Yes' if r['interview_attended'] else '—'}</td>"
                    f"<td>{esc(r['followup_due_on'] or '—')}{' · due' if r['followup_due'] else ''}</td><td>{details}</td></tr>")
    if not body:
        body.append('<tr><td colspan="7">No confirmed applications have been recorded yet. Tell this chat the company, role/link, actual application date and submission confirmation to start the dated record.</td></tr>')
    counts = ''.join(f'<div class="metric"><strong>{value}</strong><span>{esc(label)}</span></div>' for label, value in (
        ('Dated applications', stats['applications']), ('Handled batch roles', stats['batch_reviewed_roles_all_history']), ('Replies recorded', stats['replies']), ('Converted to interviews', stats['interview_conversions']),
        ('Interviews · all history', stats['interview_processes_all_history']), ('Attended · all history', stats['attended_processes_all_history']),
        ('Assessments completed · all history', stats['completed_assessment_processes_all_history']),
        ('Interviews inferred · all history', stats['inferred_interview_processes_all_history']),
        ('Assessments inferred · all history', stats['inferred_assessment_processes_all_history']),
        ('Rejected · all history', stats['rejections_all_history']), ('No response recorded', stats['no_response_recorded']), ('Follow-ups due', stats['followups_due'])))
    cohort = ''.join(f'<li>{esc(day)}: {count} application(s)</li>' for day, count in stats['by_application_date'].items()) or '<li>No dated applications yet.</li>'
    missing = ', '.join(str(i) for i in stats['processes_missing_application_date']) or 'None'
    conversion = str(stats['interview_conversion_percent'])+'%' if stats['interview_conversion_percent'] is not None else 'Not available yet'
    document = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Application tracker</title>
<style>*{{box-sizing:border-box}}body{{font:15px/1.6 system-ui,sans-serif;background:#f4f7f6;color:#16343b;margin:0}}main{{max-width:1350px;margin:auto;padding:32px 20px}}h1{{margin:4px 0;font-size:36px}}header{{background:#153c42;color:white;padding:28px;border-radius:16px}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px;margin:20px 0}}.metric,.note{{background:white;border:1px solid #d7e3e2;border-radius:12px;padding:18px}}.metric strong{{display:block;font-size:30px}}.metric span{{font-size:13px}}.table{{overflow:auto;background:white;margin:20px 0}}table{{border-collapse:collapse;width:100%;min-width:950px}}th,td{{padding:13px;text-align:left;vertical-align:top;border-bottom:1px solid #dfe8e6}}th{{background:#e5eeeb}}a{{color:#096b66}}input,button{{font:inherit;padding:10px;border:1px solid #b6cdca;border-radius:8px;margin:12px 8px 0 0}}input{{min-width:280px}}summary{{cursor:pointer}}li{{margin:8px 0}}.muted{{color:#526e73}}@media print{{input,button{{display:none}}header{{background:white;color:black}}.table{{overflow:visible}}table{{min-width:0;font-size:10px}}}}</style>
<main><header><small>PRIVATE JOB SEARCH RECORD</small><h1>Applications & interviews</h1><div>Updated {esc(as_of)} · Interview conversion · dated applications only: {esc(conversion)} ({stats['interview_conversions']}/{stats['applications']})</div></header><div class="metrics">{counts}</div>
<div class="note">Found jobs, prepared drafts and opened links are not applications. Only confirmed submissions with a known application date count in conversion rates. Missing application dates limit how representative the rate is. Handled batch roles are excluded from new shortlists; unresolved application-versus-closed outcomes are not counted as confirmed submissions. “No response recorded” means no reply is saved here; your inbox has not been checked. Interview invitations, confirmed attendance, assessments and inferred completion are tracked separately. Inferences do not count as confirmed attendance. Conversion keeps earlier interviews even if the process later ends in rejection. Duplicate LinkedIn URLs count as one posting.</div>
<input id="q" aria-label="Search recorded applications" placeholder="Search company, role, status or date"><button onclick="window.print()">Print / save PDF</button>
<h2>Applied Jobs & hiring history</h2><div class="table"><table><thead><tr><th>ID</th><th>Applied on</th><th>Company / role</th><th>Current state</th><th>Interview / attended</th><th>Follow-up</th><th>Evidence</th></tr></thead><tbody>{''.join(body)}</tbody></table></div>
<div class="note"><b>Applications by date</b><ul>{cohort}</ul><p>Processes missing an application date: {esc(missing)}. These are excluded from the application conversion denominator until the date is confirmed.</p><p>Follow-ups default to {days} days after the latest recorded application or sent follow-up, unless an explicit date is saved. Replies and closed processes stop automatic application reminders. No emails or reminders are sent by this dashboard.</p><p>To update: tell the chat “Applied to [company / role or link] on [date] via [website/email]”, or “Interview scheduled/attended for [role] on [date], [round]”. Approximate or unknown dates should be flagged for confirmation.</p></div><p class="muted">Regenerate this report after tracker updates. Filters select application cohorts; outcomes are the currently saved outcomes. This file does not monitor browser activity or email.</p></main>
<script>document.querySelector('#q').addEventListener('input',e=>{{for(const r of document.querySelectorAll('tbody tr'))r.hidden=!r.innerText.toLowerCase().includes(e.target.value.toLowerCase())}});</script></html>'''
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding='utf-8')
    return {"report": str(output.resolve()), "summary": stats}
