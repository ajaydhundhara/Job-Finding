import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from job_finding.core import Store, PROFILE, write_json
from job_finding.tracking import record, records, summary, warnings
from job_finding.cli import main, due_jobs
from job_finding.reporting import application_report


def listing(url='https://example.com/jobs/1', company='Example', title='Backend Engineer'):
    return dict(url=url, company=company, title=title, location='India', description='Python APIs')


class TrackingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)
        self.store.init()
        self.store.upsert([listing()])

    def test_dated_funnel_keeps_interview_after_rejection(self):
        record(self.store, 1, 'applied', '2026-01-02', 'User confirmed employer form', channel='website')
        record(self.store, 1, 'reply', '2026-01-04', 'Recruiter replied')
        record(self.store, 1, 'interview_scheduled', '2026-01-06', 'Invitation received', stage='technical')
        record(self.store, 1, 'interview_attended', '2026-01-06', 'User completed technical round', stage='technical')
        record(self.store, 1, 'rejected', '2026-01-08', 'Rejection received')
        result = summary(self.store, '2026-01-10')
        self.assertEqual(result['applications'], 1)
        self.assertEqual(result['interview_conversions'], 1)
        self.assertEqual(result['interviews_attended'], 1)
        self.assertEqual(result['interview_conversion_percent'], 100)
        self.assertEqual(result['by_application_date'], {'2026-01-02': 1})
        self.assertEqual(due_jobs(self.store, 7, '2026-01-20'), [])
        self.assertIn('previous_interview_at_company', [w['reason'] for w in warnings(listing(company='EXAMPLE'), records(self.store))])

    def test_sent_followup_resets_due_date_but_draft_does_not(self):
        record(self.store, 1, 'applied', '2026-01-01', 'Confirmed')
        self.assertEqual(len(due_jobs(self.store, 7, '2026-01-08')), 1)
        record(self.store, 1, 'followup', '2026-01-08', 'User confirmed email sent', channel='email')
        self.assertEqual(due_jobs(self.store, 7, '2026-01-09'), [])
        self.assertEqual(due_jobs(self.store, 7, '2026-01-15')[0]['due_on'], '2026-01-15')
        record(self.store, 1, 'reply', '2026-01-16', 'Recruiter asked for resume')
        self.assertEqual(due_jobs(self.store, 7, '2026-01-30'), [])

    def test_late_application_entry_does_not_demote_interview(self):
        record(self.store, 1, 'interview_attended', '2026-01-05', 'Completed')
        self.assertEqual(summary(self.store)['processes_missing_application_date'], [1])
        record(self.store, 1, 'applied', '2026-01-01', 'Earlier submission confirmed')
        self.assertEqual(self.store.get(1)['status'], 'interview')
        self.assertEqual(summary(self.store)['applications'], 1)

    def test_invalid_dates_or_missing_confirmation_do_not_mutate(self):
        for day, note in [('bad', 'confirmed'), ('2099-01-01', 'confirmed'), ('2026-01-01', '')]:
            with self.assertRaises(ValueError):
                record(self.store, 1, 'applied', day, note)
        self.assertEqual(self.store.get(1)['status'], 'discovered')
        self.assertEqual(records(self.store)[0]['timeline'], [])

    def test_future_interview_is_invitation_not_attendance(self):
        record(self.store, 1, 'interview_scheduled', '2099-01-01', 'User confirmed invitation')
        row = records(self.store)[0]
        self.assertTrue(row['interview_recorded'])
        self.assertFalse(row['interview_attended'])
        with self.assertRaises(ValueError):
            record(self.store, 1, 'interview_attended', '2099-01-01', 'Not yet held')

    def test_equivalent_linkedin_links_preserve_application_and_plan_skips(self):
        self.store.upsert([listing('https://in.linkedin.com/jobs/view/engineer-at-example-1234567890?trk=search')])
        record(self.store, 2, 'applied', '2026-01-01', 'Confirmed')
        self.store.upsert([listing('https://www.linkedin.com/jobs/view/1234567890/', title='Updated title')])
        self.assertEqual(len(self.store.jobs()), 2)
        self.assertEqual(self.store.get(2)['status'], 'applied')
        self.assertEqual(self.store.get(2)['title'], 'Updated title')
        write_json(self.store.root/'profile.json', PROFILE)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(['--data-dir', self.temp.name, 'plan', '--include-blocked']), 0)
        self.assertEqual([r['id'] for r in json.loads(output.getvalue())], [1])

    def test_existing_duplicate_rows_count_once_without_erasing_history(self):
        # Simulate an older database that stored slug and numeric URLs separately.
        self.store.upsert([listing('https://in.linkedin.com/jobs/view/one-1234567890')])
        with self.store.connect() as db:
            db.execute("INSERT INTO jobs(url,data,first_seen,last_seen,status,applied_at) VALUES(?,?,?,?,?,?)",
                       ('https://www.linkedin.com/jobs/view/1234567890', json.dumps(listing('https://www.linkedin.com/jobs/view/1234567890')), '2026-01-01', '2026-01-01', 'applied', '2026-01-01'))
        record(self.store, 2, 'applied', '2026-01-02', 'Same role another saved URL')
        self.assertEqual(summary(self.store)['applications'], 1)
        self.assertEqual(len(self.store.jobs()), 3)
        row = next(r for r in records(self.store) if len(r['linked_ids']) == 2)
        self.assertEqual(row['applied_at'], '2026-01-01')

    def test_sent_followup_replaces_expired_explicit_reminder(self):
        record(self.store, 1, 'applied', '2026-01-01', 'Confirmed', follow_up_on='2026-01-03')
        record(self.store, 1, 'followup', '2026-01-03', 'User confirmed sending')
        self.assertEqual(due_jobs(self.store, 7, '2026-01-04'), [])
        self.assertEqual(due_jobs(self.store, 7, '2026-01-10')[0]['due_on'], '2026-01-10')

    def test_plan_skips_previous_interview_company_after_rejection(self):
        record(self.store, 1, 'interview_attended', '2026-01-03', 'Completed technical round')
        record(self.store, 1, 'rejected', '2026-01-04', 'Recruiter decision')
        self.store.upsert([listing('https://example.com/jobs/2', company='EXAMPLE')])
        write_json(self.store.root/'profile.json', PROFILE)
        for extra, expected in [([], []), (['--include-previous'], [2])]:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(['--data-dir', self.temp.name, 'plan', '--include-blocked'] + extra), 0)
            self.assertEqual([r['id'] for r in json.loads(output.getvalue())], expected)

    def test_undated_historical_interview_and_rejection_keep_dates_unknown(self):
        record(self.store, 1, 'interview_attended', None, 'User confirms historical interview; date unknown')
        record(self.store, 1, 'rejected', None, 'User confirms rejection; date unknown')
        row = records(self.store)[0]
        self.assertTrue(row['interview_attended'])
        self.assertEqual(row['status'], 'rejected')
        self.assertIsNone(row['applied_at'])
        self.assertEqual(row['timeline'][0]['occurred_on'], '')
        self.assertEqual(summary(self.store)['applications'], 0)
        self.assertEqual(summary(self.store)['processes_missing_application_date'], [1])
        self.assertEqual(summary(self.store)['interview_processes_all_history'], 1)
        self.assertEqual(summary(self.store)['attended_processes_all_history'], 1)
        self.assertEqual(summary(self.store)['rejections_all_history'], 1)
        self.assertTrue(warnings(listing(company='Example'), records(self.store)))
        with self.assertRaises(ValueError):
            record(self.store, 1, 'applied', None, 'Unknown date')
        path = Path(self.temp.name)/'report.html'
        application_report(self.store, path, '2026-11-09')
        self.assertIn('Date unconfirmed', path.read_text())

    def test_assessment_and_inference_are_not_confirmed_interview_attendance(self):
        record(self.store, 1, 'assessment_completed', None, 'Assessment receipt confirmed')
        record(self.store, 1, 'interview_inferred', None, 'Next-round invitation implies earlier round')
        row = records(self.store)[0]
        self.assertTrue(row['assessment_completed'])
        self.assertTrue(row['interview_completion_inferred'])
        self.assertFalse(row['interview_attended'])
        self.assertFalse(row['interview_recorded'])
        self.assertEqual(summary(self.store)['attended_processes_all_history'], 0)
        record(self.store, 1, 'rejected', '2026-10-01', 'Decision received')
        record(self.store, 1, 'assessment_inferred', None, 'Late historical entry')
        self.assertEqual(self.store.get(1)['status'], 'rejected')

    def test_historical_gmail_threads_are_distinct_and_not_fresh_search_results(self):
        for thread in ('12345', '67890'):
            job = listing('https://mail.google.com/mail/?authuser=person@example.com#all/thread-f:' + thread)
            job['source'] = 'gmail_history'
            self.store.upsert([job])
        self.assertEqual(len(self.store.jobs()), 3)
        write_json(self.store.root/'profile.json', PROFILE)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(['--data-dir', self.temp.name, 'search', '--include-blocked']), 0)
        self.assertEqual([r['id'] for r in json.loads(output.getvalue())], [1])

    def test_handled_batch_excludes_jobs_without_inventing_submission(self):
        record(self.store, 1, 'application_batch_reviewed', '2026-11-09', 'User handled batch; some closed or previously applied, individual outcomes unknown')
        row = records(self.store)[0]
        self.assertTrue(row['application_batch_reviewed'])
        self.assertIsNone(row['applied_at'])
        self.assertEqual(summary(self.store)['applications'], 0)
        self.assertEqual(summary(self.store)['batch_reviewed_roles_all_history'], 1)
        self.assertEqual(due_jobs(self.store, 7, '2026-11-20'), [])
        self.store.upsert([listing()])
        write_json(self.store.root/'profile.json', PROFILE)
        for command in ('search', 'plan'):
            for extra, expected in [([], []), (['--include-previous'], [1])]:
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(['--data-dir', self.temp.name, command, '--include-blocked'] + extra), 0)
                self.assertEqual([r['id'] for r in json.loads(output.getvalue())], expected)
        record(self.store, 1, 'applied', '2026-11-09', 'Individual submission now confirmed')
        self.assertEqual(summary(self.store)['applications'], 1)
        self.assertEqual(self.store.get(1)['status'], 'applied')

    def test_search_suppresses_known_applications_by_default(self):
        record(self.store, 1, 'applied', '2026-01-01', 'User confirmed')
        write_json(self.store.root/'profile.json', PROFILE)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(['--data-dir', self.temp.name, 'search', '--include-blocked']), 0)
        self.assertEqual(json.loads(output.getvalue()), [])

    def test_failed_evidence_write_rolls_back_job_and_history(self):
        with self.store.connect() as db:
            db.execute("CREATE TRIGGER fail_history BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'simulated failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            record(self.store, 1, 'applied', '2026-01-01', 'Confirmed')
        self.assertEqual(self.store.get(1)['status'], 'discovered')
        self.assertEqual(records(self.store)[0]['timeline'], [])

    def test_legacy_workspace_upgrade_preserves_history(self):
        self.store.status(1, 'applied', 'Legacy confirmation', applied_at='2026-01-01')
        with self.store.connect() as db:
            db.execute('DROP TABLE activity')
        self.assertEqual(summary(self.store)['applications'], 1)
        self.assertEqual(self.store.history(1)[0]['note'], 'Legacy confirmation')
        self.assertEqual(self.store.get(1)['applied_at'], '2026-01-01')

    def test_cohort_denominator_and_safe_report(self):
        self.store.upsert([listing('https://example.com/jobs/2', company='<script>bad</script>')])
        record(self.store, 1, 'applied', '2026-01-01', 'First')
        record(self.store, 2, 'applied', '2026-02-01', '<img onerror=bad>')
        result = summary(self.store, '2026-02-10', since='2026-02-01')
        self.assertEqual(result['applications'], 1)
        path = Path(self.temp.name)/'report.html'
        application_report(self.store, path, '2026-02-10')
        text = path.read_text()
        self.assertIn('&lt;script&gt;bad&lt;/script&gt;', text)
        self.assertNotIn('<script>bad</script>', text)
        self.assertIn('no response recorded', text)


if __name__ == '__main__':
    unittest.main()
