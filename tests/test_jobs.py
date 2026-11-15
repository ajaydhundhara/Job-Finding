import contextlib
import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from job_finding.cli import due_jobs, export_csv, main, packet
from job_finding.core import PROFILE, Store, canonical_url, rank, validate_profile, write_json
from job_finding.providers import fetch_source, normalize, validate_source


def job(**changes):
    return {"title": "Backend Engineer", "company": "Example", "location": "Remote, India",
            "description": "Python SQL APIs", "url": "https://example.com/jobs/1", "remote": True, **changes}


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "data")
        self.store.init()

    def test_refresh_deduplicates_and_preserves_application(self):
        self.store.upsert([job(url="https://example.com/jobs/1?utm_source=news#details")])
        self.store.status(1, "applied", "Confirmation received", applied_at="2026-01-01")
        self.store.upsert([job(title="Senior Backend Engineer")])
        saved = self.store.get(1)
        self.assertEqual(len(self.store.jobs()), 1)
        self.assertEqual(saved["status"], "applied")
        self.assertEqual(saved["title"], "Senior Backend Engineer")
        self.assertEqual(saved["applied_at"], "2026-01-01")
        self.assertEqual(len(self.store.history(1)), 1)

    def test_invalid_import_is_atomic(self):
        with self.assertRaises(ValueError):
            self.store.upsert([job(), job(url="javascript:alert(1)")])
        self.assertEqual(self.store.jobs(), [])

    def test_query_identity_is_preserved(self):
        self.assertNotEqual(canonical_url("https://example.com/careers?gh_jid=1"), canonical_url("https://example.com/careers?gh_jid=2"))

    def test_init_preserves_existing_profile(self):
        write_json(self.store.root / "profile.json", {**PROFILE, "name": "Person"})
        self.store.init()
        self.assertEqual(self.store.profile()["name"], "Person")

    def test_applied_requires_evidence(self):
        self.store.upsert([job()])
        with self.assertRaises(ValueError):
            self.store.status(1, "applied")
        self.assertEqual(self.store.get(1)["status"], "discovered")

    def test_followups_respect_explicit_dates_and_terminal_states(self):
        self.store.upsert([job(), job(url="https://example.com/jobs/2")])
        self.store.status(1, "applied", "Confirmation", "2026-02-01", "2026-01-01")
        self.store.status(2, "applied", "Confirmation", applied_at="2026-01-01")
        self.assertEqual([r["id"] for r in due_jobs(self.store, 7, "2026-01-08")], [2])
        self.store.status(2, "interview", "Invitation received")
        self.assertEqual(due_jobs(self.store, 7, "2026-01-08"), [])

    def test_packet_preserves_resume_and_never_claims_submission(self):
        self.store.upsert([job()])
        resume = Path(self.temp.name) / "resume.md"
        resume.write_text("Real evidence", encoding="utf-8")
        write_json(self.store.root / "profile.json", {**PROFILE, "name": "Person", "resume_path": str(resume)})
        result = packet(self.store, 1)
        self.assertFalse(result["submitted"])
        self.assertEqual((Path(result["packet"]) / "resume-source.md").read_text(), "Real evidence")
        self.assertEqual(self.store.get(1)["status"], "discovered")
        with self.assertRaises(ValueError):
            packet(self.store, 1)

    def test_export_protects_formula_cells_and_refuses_overwrite(self):
        self.store.upsert([job(company="=HYPERLINK(\"bad\")")])
        path = Path(self.temp.name) / "tracker.csv"
        export_csv(self.store, path)
        rows = list(csv.DictReader(io.StringIO(path.read_text())))
        self.assertTrue(rows[0]["company"].startswith("'="))
        with self.assertRaises(FileExistsError):
            export_csv(self.store, path)

    def test_fetch_reports_partial_failure_without_discarding_success(self):
        write_json(self.store.root / "sources.json", [
            {"provider": "greenhouse", "board": "one", "company": "One"},
            {"provider": "lever", "board": "two", "company": "Two"},
        ])
        output = io.StringIO()
        with patch("job_finding.cli.fetch_source", side_effect=[[job()], ValueError("offline")]), contextlib.redirect_stdout(output):
            code = main(["--data-dir", str(self.store.root), "fetch"])
        self.assertEqual(code, 1)
        self.assertTrue(json.loads(output.getvalue())["partial"])
        self.assertEqual(len(self.store.jobs()), 1)


class MatchingTests(unittest.TestCase):
    def test_remote_does_not_override_geography(self):
        result = rank(job(location="Remote, US"), {**PROFILE, "locations": ["India"], "remote_only": True})
        self.assertTrue(result["blockers"])

    def test_keywords_have_boundaries(self):
        result = rank(job(description="JavaScript for paid campaigns"), {**PROFILE, "skills": ["Java", "AI", "JavaScript"]})
        self.assertEqual(result["matched_skills"], ["JavaScript"])

    def test_full_match_has_explanations(self):
        result = rank(job(), {**PROFILE, "target_roles": ["Backend Engineer"], "skills": ["Python", "SQL"], "locations": ["India"]})
        self.assertEqual(result["score"], 100)
        self.assertEqual(result["blockers"], [])

    def test_profile_rejects_malformed_criteria(self):
        for change in ({"skills": "Python"}, {"target_roles": [""]}, {"remote_only": "yes"}):
            with self.assertRaises(ValueError):
                validate_profile(change)


class ProviderTests(unittest.TestCase):
    def test_greenhouse_decodes_html_and_skips_prospect_forms(self):
        payload = {"jobs": [{"id": 1, "title": "Engineer", "absolute_url": "https://example.com/1",
                             "content": "&lt;p&gt;Python &amp; SQL&lt;/p&gt;", "location": {"name": "Remote, India"}},
                            {"id": 2, "internal_job_id": None}]}
        records = normalize({"provider": "greenhouse", "board": "example", "company": "Example"}, payload)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["description"], "Python & SQL")
        self.assertTrue(records[0]["remote"])

    def test_lever_includes_requirements_and_workplace(self):
        records = normalize({"provider": "lever", "board": "example", "company": "Example"}, [
            {"id": "abc", "text": "Engineer", "hostedUrl": "https://example.com/1", "descriptionPlain": "Build APIs",
             "workplaceType": "hybrid", "categories": {"location": "London"},
             "lists": [{"text": "Requirements", "content": "<li>Python</li>"}]}])
        self.assertIn("Python", records[0]["description"])
        self.assertFalse(records[0]["remote"])

    def test_ashby_omits_unlisted_roles_and_keeps_secondary_locations(self):
        records = normalize({"provider": "ashby", "board": "example", "company": "Example"}, {"jobs": [
            {"title": "Engineer", "jobUrl": "https://example.com/1", "location": "London", "isRemote": True,
             "secondaryLocations": [{"location": "India"}]}, {"isListed": False}]})
        self.assertEqual(len(records), 1)
        self.assertIn("India", records[0]["location"])

    def test_lever_pagination_reads_second_page(self):
        calls = []
        def get(url):
            calls.append(url)
            if "skip=0&" in url:
                return [{"id": str(i), "text": "Engineer", "hostedUrl": f"https://example.com/{i}"} for i in range(100)]
            return [{"id": "last", "text": "Engineer", "hostedUrl": "https://example.com/last"}]
        rows = fetch_source({"provider": "lever", "board": "example", "company": "Example", "region": "eu"}, get)
        self.assertEqual(len(rows), 101)
        self.assertEqual(len(calls), 2)
        self.assertIn("api.eu.lever.co", calls[0])

    def test_invalid_provider_payload_fails_clearly(self):
        with self.assertRaises(ValueError):
            normalize({"provider": "greenhouse", "board": "example", "company": "Example"}, {"error": "not found"})
        with self.assertRaises(ValueError):
            validate_source({"provider": "lever", "board": "../private", "company": "Example"})


class CliTests(unittest.TestCase):
    def test_offline_workflow_from_another_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            def run(*args, expected=0):
                result = subprocess.run([sys.executable, str(ROOT / "jobs"), "--data-dir", temp, *args],
                                        cwd=temp, capture_output=True, text=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                return json.loads(result.stdout) if result.stdout else None
            run("init")
            run("profile", "--file", str(ROOT / "examples/profile.json"))
            result = run("import", str(ROOT / "examples/jobs.json"))
            self.assertEqual(result["inserted"], 3)
            self.assertEqual(len(run("search")), 2)
            self.assertEqual(len(run("search", "--remote")), 1)
            run("tracker", "set", "1", "shortlisted", "--note", "Relevant role")
            self.assertEqual(run("inspect", "1")["status"], "shortlisted")
            self.assertFalse(run("prepare", "1")["submitted"])
            run("tracker", "set", "1", "applied", "--note", "Demo confirmation", "--applied-on", "2026-01-01")
            self.assertEqual(len(run("plan")), 1)
            self.assertEqual(len(run("followup", "due", "--as-of", "2026-01-08")), 1)
            self.assertFalse(run("followup", "draft", "1")["sent"])
            self.assertEqual(run("export", "--output", str(Path(temp) / "tracker.csv"))["rows"], 3)


if __name__ == "__main__":
    unittest.main()
