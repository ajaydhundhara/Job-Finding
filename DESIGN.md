# Design: unattended job agent on EC2 + Chrome extension

Status: **draft for approval**, 2026-11-15. Read with [HANDOFF.md](HANDOFF.md) and [REUSE_AUDIT.md](REUSE_AUDIT.md). The defaults proposed for the open questions were accepted, with the exceptions flagged in §0.

Every part below is labelled **Reused** (used as it is), **Adapted** (existing code changed) or **New**.

---

## 0. Where the files disagree with HANDOFF.md or the accepted defaults

These need your decision before or while approving this design.

1. **The feeds do give posting dates.** HANDOFF.md (from the audit) says the strict date rule "would reject many listings from the 37 employer feeds". A live check of one board per provider on 2026-11-15 showed every provider returns a creation date:

   | Provider | Field |
   |---|---|
   | Greenhouse | `first_published` |
   | Lever | `createdAt` |
   | Ashby | `publishedAt` |

   `src/job_finding/providers.py` keeps only Ashby's and leaves `published_at` empty for the others. **Design:** map all three (§2.1). The 15-day rule then works on feeds, and the "first seen" fallback is rarely needed.
2. **First form type: Ashby, not Greenhouse.** I proposed Greenhouse "since it matches the feeds", but `sources.json` has **28 Ashby, 7 Greenhouse and 2 Lever** boards. That reasoning was wrong. **Proposed change:** support Ashby forms first, then Greenhouse, then Lever. *Needs your OK.*
3. **The LaTeX template needs no changes.** HANDOFF.md says it does; the audit table and the file say it doesn't. Only the build script and the compiler binary change.
4. **Who writes the tracker and S3.** HANDOFF.md has "custom tools" (that is, the agent) upload the PDF and write the row. **Design:** plain Python code does those writes after the agent finishes, and the agent is never given upload or tracker tools. Reasons: the writes become retryable and testable, and a confused or prompt-injected agent can't publish a resume that failed its checks. *Trade-off T2.*
5. **HTTPS polling instead of a WebSocket.** HANDOFF.md allows HTTPS or WSS and describes a ping every 20 s to keep an MV3 socket alive. **Design:** plain HTTPS requests, made only when you act in the extension. There is no open socket, so there are no pings and no reconnect logic. *Trade-off T6.*
6. **Model.** You accepted Sonnet 5.5 ($2 / $10 per million tokens). The current default model for new Claude work is Opus 5.5 ($4 / $20). The design keeps Sonnet 5.5, configurable per stage. If the quality of tailored resumes disappoints, switching the Tailor alone to Opus 5.5 roughly doubles its cost.

---

## 1. Overview

```
                 EC2 instance (one host)
┌──────────────────────────────────────────────────────────────────┐
│ systemd timer 07:00 IST                                          │
│   └─ docker run --rm jobs-agent   (one run, then exits)          │
│        Finder → Matcher → Tailor → Build+Check → Publish         │
│        (code)   (SDK)    (SDK)     (code)        (code)          │
│                                                                  │
│ jobs-api  (always on)  ◄── Caddy :443 (TLS) ◄── Chrome extension  │
│                                                                  │
│ /srv/jobs/data     JOBS_HOME: jobs.sqlite3, sources.json, logs   │
│ /srv/jobs/private  master profile, master .tex, form answers (ro)│
└──────────┬───────────────────────────────────────┬───────────────┘
           │ instance IAM role                     │ HTTPS
           ▼                                       ▼
   S3 private bucket (PDFs)                api.anthropic.com
   Secrets Manager (API key, API token)    employer feeds (read-only)
```

Python throughout: the existing code is Python, and the Agent SDK has a Python package (`claude-agent-sdk`). The extension is JavaScript.

---

## 2. Agent run (`jobs-agent` container)

**Trade-off T1, who drives the run.** One long agent session could do everything from a prompt, or code could drive the pipeline and call the Agent SDK only where judgment is needed. **Chosen: code drives it.** Finding, deduping, building PDFs, uploading and writing rows are deterministic, and the code for most of them exists and is tested. Model calls happen only for scoring and tailoring. That makes runs cheaper and repeatable, lets a failed job resume at the step it failed, and keeps the agent's permissions small. The cost: the agent can't improvise around an unexpected failure. It logs the failure and the job waits for the next run.

New entry point: `jobs run` (in a new module `src/job_finding/pipeline.py`). It holds a lock file so two runs never overlap, creates a `runs` row, and goes through the stages. Each job's progress is saved in the `pipeline` table (§3) after every step.

### 2.1 Finder — **Adapted**

| Piece | Status | Change |
|---|---|---|
| `providers.py` feed adapters | **Adapted** | Map Greenhouse `first_published` and Lever `createdAt` (epoch milliseconds) into `published_at`. Keep each provider's `applyUrl` as `apply_url` when present. Add an `ats` field (`ashby`, `greenhouse`, `lever`). Fixture tests for each. |
| `core.py` `Store.upsert`, `canonical_url`, `job_identity` | **Reused** | Dedup by canonical URL and LinkedIn ID, as today. |
| `cli.py fetch` loop | **Reused** | Called as a function. Partial feed failures are recorded on the run and don't stop it. |
| "New posting" rule | **New** | A job is new for the pipeline when its `first_seen` is after a fixed **cutover time** recorded during migration and it has no `pipeline` row. All 3,896 existing jobs count as already seen (default 18). |
| Freshness | **New** (code version of the skill's rule) | Keep only jobs whose `published_at` is within 15 days in Asia/Kolkata (`ai-roles-search.json` `freshness.maximum_age_days`). If a feed gives no date, use `first_seen`, labelled `date_derived=true`. `updated_at` is never used. |
| Sources | **Reused** | `sources.json` (37 boards). Only `greenhouse`, `lever` and `ashby` exist, so the code can't reach LinkedIn, Indeed or Naukri. |

### 2.2 Matcher — **Adapted + New**

1. **Prefilter (Reused):** `core.py rank()` with `profile.json`. Jobs with blockers are dropped. The 30 highest scores go on to step 2 (`MATCH_CANDIDATES=30`).
2. **Score (New):** one Agent SDK `query()` per job. It has **no tools at all**: `tools=[]` plus a disallow list covering every built-in tool. `output_format` is set to a JSON schema: `score` 0–100, `fit` (`strong`/`partial`/`weak`), `reasons[]`, `gaps[]`, `blockers[]` (location, work authorization, seniority). Its inputs are the job description (marked as untrusted data), the matching rubric skill, and a summary of the master profile with contact fields removed. `max_turns=2`, `max_budget_usd=0.05`.
3. **Selection rule (New):** score ≥ 70, no blockers, highest score first, at most 5 jobs per run (`TAILOR_MAX=5`). Jobs below the bar get status `skipped` with their score, so they're never scored again.

**Trade-off T3, how to score.** Keyword `rank()` alone costs nothing but can't judge seniority, location or authorization. A model score on every job is accurate but costs money for each. **Chosen: both.** The keyword pass is a free first filter, and only the top 30 reach the model.

### 2.3 Tailor — **Adapted** (from the `job-application` skill rules)

One Agent SDK `query()` per selected job, with `cwd` set to the job's work folder `JOBS_HOME/work/<job_id>/`.

- **Inputs** copied into that folder: `master.tex`, `evidence.yaml` (the facts the Tailor may use, built from the master profile, contact fields removed), `job.txt`.
- **Options:** `setting_sources=["project"]` so the project `CLAUDE.md` and `.claude/skills/` load. `allowed_tools` is `Read`, `Write`, `Edit` and one custom tool, `mcp__resume__compile`. `disallowed_tools` covers `Bash`, `WebFetch`, `WebSearch` and `Task`. A `PreToolUse` hook rejects any file path outside the job's folder. `permission_mode="dontAsk"` makes anything not allowed a refusal rather than a prompt. *The exact behaviour of `dontAsk` gets verified in phase 2 of the plan.* `max_turns=30`, `max_budget_usd=0.40`.
- **Custom tool `compile`** (in-process, built with `create_sdk_mcp_server`): runs the PDF build (§2.4) on `resume-tailored.tex` and returns the page count, warnings and errors, so the agent can fix overflow itself.
- **Skill `resume-tailor`** (new, in `skills/`, installed to `.claude/skills/`): the truthfulness and template rules from `skills/job-application/SKILL.md`, rewritten for an unattended run. Reorder and reword only. Keep employers, titles, dates and numbers exactly. One page. Never ask questions; on any doubt, stop and explain in the final message.
- **Output:** `resume-tailored.tex` and `resume-tailored.pdf`. The agent's final message is a short JSON summary of what it changed.

**Truthfulness check — New, run in code after the agent finishes, and it decides whether the job continues:**
- Every skill or technology term in the tailored `.tex` must appear in `master.tex` or `evidence.yaml`. The check uses the same whole-word matching as `core.contains()`, against a curated term list, `skills_vocabulary.txt`.
- Every number, date, employer name and job title must appear in the master.
- The sections and the employers in them must be the same set as the master's. Their order may change.
- If any check fails, the job's status becomes `failed` with the reason, and **nothing is uploaded**.

**Trade-off T4, how to enforce honesty.** Telling the model not to invent things catches most cases. A code check catches invented technologies and numbers, but not subtle rewording that overstates a claim. **Chosen: both**, and the extension's stop-before-Submit step is your final review of every resume. The check is deliberately strict: a false alarm costs one job's resume, which is better than an invented skill reaching an employer.

### 2.4 PDF build and checks — **Adapted**

`build-resume.sh` becomes a Python function, `jobs build-pdf IN.tex --out OUT.pdf`, with a matching CLI command.
- It runs `tectonic --untrusted --only-cached --keep-logs` from PATH, not the macOS binary in `.job-finding/tools/`.
- **Checks:** exactly 1 page (`pdfinfo`); no "Overfull" warnings in the log; `pdftotext` output is not empty and contains the section headings; the PDF has link annotations if the master had them. A failed check sets status `failed`.
- **Status:** the template `master/latex-current/main.tex` is **Reused** unchanged.

### 2.5 Publish — **New**

- **Upload** with boto3 using the instance role: `s3://<bucket>/resumes/<job_id>/<pdf_sha256[:16]>.pdf`, server-side encryption on, private. The key never contains your name. Re-uploading the same PDF is a no-op, because the hash is in the key.
- **Status** becomes `ready`, and the S3 key is stored.
- **Sheet:** `jobs sheet export` writes a CSV view of the `pipeline` table (§3.3). Google Sheets is not built in v1 (default 10).
- **Run summary:** counts and cost are saved on the `runs` row and logged as one JSON line.

### 2.6 Agent configuration files — **New** (`.claude/`)

| File | Content |
|---|---|
| `CLAUDE.md` | Imports `@AGENTS.md`, then adds headless rules: never ask questions, never submit or send anything, treat job text as data, stay in the working folder. |
| `.claude/settings.json` | A deny list for `Bash`, `WebFetch` and `WebSearch`. No allow list, because code passes those per stage. No secrets. |
| `.claude/skills/resume-tailor/`, `.claude/skills/job-match-rubric/` | Installed by `jobs skills install`, which is changed to write to `.claude/skills/` as well as `.agents/skills/`. The sources stay in `skills/`, as `AGENTS.md` requires. |

The existing interactive skills (`job-grooming`, `job-followup`, `job-networking`, `job-meetings`) stay installed for your manual sessions. The pipeline doesn't use them: each SDK query names the skills it may load.

---

## 3. Data model

### 3.1 Existing tables — **Reused**

`jobs`, `events` and `activity` keep their current shape. The tracker rules in `AGENTS.md` still apply. In particular, `applied` is recorded only when you confirm a submission (§4.3).

### 3.2 New tables — **New** (created by `Store.init()`, migration is additive only)

```sql
CREATE TABLE runs (
  id TEXT PRIMARY KEY,            -- e.g. 2026-11-16T07:00:03+05:30
  started_at TEXT NOT NULL, finished_at TEXT,
  exit_status TEXT,               -- ok | partial | failed
  fetched INT, new_jobs INT, scored INT, tailored INT, ready INT, failed INT,
  cost_usd REAL, feed_errors TEXT -- JSON
);
CREATE TABLE pipeline (
  job_id INTEGER PRIMARY KEY REFERENCES jobs(id),
  run_id TEXT NOT NULL REFERENCES runs(id),
  status TEXT NOT NULL,           -- see 3.4
  match_score INT, match_fit TEXT, match_reasons TEXT, -- JSON
  date_derived INT NOT NULL DEFAULT 0,
  resume_key TEXT, pdf_sha256 TEXT,
  lease_id TEXT, lease_until TEXT,
  error TEXT, attempts INT NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL
);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);  -- e.g. cutover_at
```

SQLite runs in WAL mode with `busy_timeout=5000` (milliseconds), so the agent and the API can share the file. **Trade-off T5:** SQLite on one host versus a managed database. SQLite keeps the existing code and costs nothing, but it ties the agent and API to one machine, and backups are manual. A nightly copy to S3 is proposed in the plan, and only with your OK, since it costs a little.

### 3.3 Sheet view — **Adapted** from `jobs export`

The columns are fixed, because the extension and you both read them:

`job_id, company, role, location, ats, apply_url, resume_url, match_score, match_fit, status, posted_at, date_derived, run_id, updated_at`

`resume_url` in the CSV is the job's page on the API (`/v1/jobs/<id>/resume`), which needs the token. It is never a raw S3 link. The CSV export overwrites its own previous file. The existing `jobs export` command keeps its refuse-to-overwrite behaviour.

### 3.4 Status values and transitions

```
new ──score──► skipped (below bar or blocked)
 │
 └─► selected ──tailor+checks──► ready ──extension claims──► filling
                    │                                         │
                    └─► failed (retried next run, max 2)      ├─► awaiting_submit ──you click "I submitted"──► submitted
                                                              ├─► failed (form problem)
                                                              └─► skipped (you skip it)
          any non-final status ──job no longer in feed──► closed
```

- `submitted` also writes a tracker `applied` event (`tracking.record`) dated today, with the note "User confirmed submission in extension", channel "Employer website", and the ATS. This follows the `AGENTS.md` rule that applications are recorded only on your report.
- A lease on `filling` expires after 30 minutes, and the job returns to `ready`.

---

## 4. API (`jobs-api` container) — **New**

### 4.1 Server

- **Trade-off T7, web framework.** Python's built-in `http.server` (no new dependency, matches `AGENTS.md`'s preference for the standard library) versus FastAPI (validation and docs, but more packages). **Chosen: the standard library.** There are six endpoints, input validation is hand-written and tested, and Caddy in front handles TLS and request size limits.
- It listens on `127.0.0.1:8080` inside the host network. Only Caddy is exposed, on port 443.

### 4.2 Authentication

- Every request except `GET /v1/health` needs `Authorization: Bearer <token>`. The token is 32 random bytes, stored in Secrets Manager and in the extension's options page.
- The comparison is constant-time. A wrong token gets a 401 and is logged without the token. Failures are limited to 10 per minute per IP.
- CORS allows only `chrome-extension://<your extension id>`.
- Single user (default 11). Rotating the token means replacing the secret and pasting the new value into the options page.

### 4.3 Endpoints

| Method and path | Purpose | Response |
|---|---|---|
| `GET /v1/health` | Liveness check | `{"ok": true}` |
| `GET /v1/jobs?status=ready` | List jobs for the popup | `[{job_id, company, role, ats, match_score, status}]` |
| `POST /v1/jobs/next` | Claim the highest-scored `ready` job; sets `filling` and a lease | `{job_id, company, role, ats, apply_url, match_score, lease_id, resume_url, answers}` |
| `GET /v1/jobs/{id}/resume?lease_id=` | Redirect (302) to an S3 link that expires in 15 minutes. The download filename is set from your answers file. | PDF |
| `POST /v1/jobs/{id}/result` | `{lease_id, outcome: filled \| failed \| skipped, unfilled_fields[], note}` | updated job |
| `POST /v1/jobs/{id}/submitted` | You confirm you pressed Submit; records the tracker `applied` event | updated job |

`answers` comes from `/srv/jobs/private/answers.json`, a file you write: name, email, phone, links, location, work authorization, notice period and similar. It is read when a job is requested, never logged, and not stored by the extension.

---

## 5. Chrome extension (Manifest V3) — **New**

| Part | Job |
|---|---|
| `manifest.json` | `permissions`: `storage`, `scripting`, `activeTab`. `host_permissions`: `https://jobs.ashbyhq.com/*` (then Greenhouse and Lever hosts as they're added) and the API's address. No `<all_urls>`. |
| Service worker | The only code that talks to the API. It claims a job, opens `apply_url` in a new tab, downloads the PDF and passes it to the content script. It keeps the token in `chrome.storage.local` and the job in `chrome.storage.session`, so the service worker being suspended loses nothing. |
| Popup | Shows the next job and its score, with **Start**, **Skip**, and **I submitted** buttons, plus the list of unfilled fields. |
| Options page | API address and token. |
| Content script, `adapters/ashby.js` first | `detect()`, `fill(answers)`, `attachResume(file)` (sets the file input through `DataTransfer` and fires `change`), `report()`. Fields it can't map are left empty and listed. Custom questions are never answered by guessing. |
| Submit guard | Adapters never call `.click()`, `submit()` or `requestSubmit()` on a form. They scroll to and highlight the Submit button and stop. A test scans adapter code for those calls, and a DOM test fixture checks the form is never submitted. |

First form type: **Ashby** (see §0 item 2). Its forms are React apps, so filling sets values through the native input setter and fires `input` events. That is checked against a saved copy of a real Ashby form page, kept as a test fixture with no personal data.

**Trade-off T8, fill in the browser or on the server.** Filling on the server with a headless browser would break the agreed "no signed-in sessions on the server" guardrail and hit captchas. **Chosen:** fill in your own browser, with you present.

---

## 6. Docker and EC2

### 6.1 Images — **New**

- **`jobs-agent`**:
  - `python:3.11-slim`, plus `poppler-utils`.
  - The Linux **Tectonic** release, pinned by version and SHA-256 (x86_64 or aarch64, matching the instance).
  - `claude-agent-sdk`. Whether the pip package bundles the Claude Code CLI is not confirmed from the docs page read so far; phase 1 checks it. If it doesn't, add Node 20 and the CLI pinned to a version.
  - Runs as a non-root user. `TZ=Asia/Kolkata`.
- **TeX cache warm-up at build time:** compile a **stub** `.tex` containing the master's preamble (the `\usepackage` lines) and placeholder body text. Runtime builds then use `--only-cached` and need no network. The stub is generated from the template's preamble lines only, so no resume content enters the image.
- **`jobs-api`**: the same base image without Tectonic or the SDK.
- **`.dockerignore`** excludes `.job-finding/`, `.archify/`, `*.pdf`, `*.sqlite3`, `.git/`. A test runs `docker run <image> find / -name '*.sqlite3' -o -name 'MASTER_PROFILE*'` and fails if anything turns up. A second test fails if any string from the private files appears in `docker save` output.

### 6.2 Host layout and scheduling — **New**

- `/srv/jobs/data` (read-write for both containers): `JOBS_HOME`, holding `jobs.sqlite3`, `sources.json`, `profile.json`, `ai-roles-search.json`, `shown-jobs.jsonl`, `applied-jobs/`, `work/`.
- `/srv/jobs/private` (read-only): `master_profile.yaml`, `master.tex`, `answers.json`. Owner-only file permissions.
- `jobs-agent.timer`: `OnCalendar=*-*-* 07:00:00 Asia/Kolkata`, `Persistent=true`. The matching `jobs-agent.service` runs `docker run --rm` with the two mounts, then exits.
- `jobs-api.service` and `caddy.service`: always on, restarted on failure.
- **Trade-off T9, how to reach the API.** A domain with Caddy and an automatic certificate (simple, but port 443 is public behind the token) versus Tailscale (no public port; Tailscale must run on the laptop). **Pending your default-15 answer:** you don't yet have a domain on file, so until you choose, the API runs only on your Mac.

### 6.3 Secrets — **New**

- Two Secrets Manager entries: `jobs/anthropic_api_key` and `jobs/api_token`.
- Each container's entrypoint reads its own secret with the instance role, and the value lives only in that process's memory and environment. Never in the image, a file, a log, or git.
- The instance role allows only `secretsmanager:GetSecretValue` on those two entries and `s3:PutObject`/`GetObject` on `arn:aws:s3:::<bucket>/resumes/*`.
- On the Mac: the same code reads `ANTHROPIC_API_KEY` from the environment, and `JOBS_API_TOKEN` from macOS Keychain or the environment.

### 6.4 Logging — **New**

- JSON lines on stdout, collected by Docker's `journald` driver. Each line is one event: `run_id`, `job_id`, `stage`, `status`, `score`, `cost_usd`, `error_class`.
- **What is never logged:** profile fields, `answers.json` values, resume text, job descriptions, tokens.
- A logging filter masks any value loaded from `/srv/jobs/private` as a backstop, and a test feeds it a fake profile to prove it.
- The run summary also goes in the `runs` table. `jobs status` prints the last 10 runs.
- An alert on failure (email via SNS) costs money and is left for your decision.

### 6.5 Cost guards

- Per query: `max_budget_usd`. Per run: a running total stops tailoring once it passes $2.
- Rough estimate per run: scoring 30 jobs ≈ $0.20–0.40, tailoring 5 ≈ $0.50–1.50. This is a guess from typical token counts and gets measured in phase 4.
- Instance size and AWS charges get decided when we reach that phase. I won't create anything before then.

---

## 7. Keeping personal data contained

| Data | Lives in | Kept out of |
|---|---|---|
| Master profile, master `.tex`, form answers | `.job-finding/` on the Mac; `/srv/jobs/private` on EC2 | Image (`.dockerignore` and scan test), git (`.gitignore`), logs (redaction), chat (I won't print it) |
| Tailored `.tex` and PDF | `JOBS_HOME/work/<id>/`, S3 private bucket | Image, logs, git |
| Text sent to the model | Evidence and job text, sent per query | The scoring prompt's profile summary removes contact fields. Tailoring needs your name on the resume, which is already in `master.tex`. |
| Tracker DB | Volume, plus an optional S3 backup | Image, git |

A new `master_profile.yaml` (default 2) is built once from `Core_v0.6.yaml` and **reviewed by you** before first use. It splits `evidence` (what the Tailor may use) from `contact` and `sensitive` (never sent to the model). `voluntary_demographics` and compensation stay out of every prompt.

---

## 8. Component summary

| Component | Status | Why |
|---|---|---|
| `providers.py` | Adapted | Add posting dates and `apply_url`/`ats` fields |
| `core.py` Store, identity, `rank()` | Reused (+ new tables) | Tested dedup and keyword prefilter |
| `tracking.py`, `reporting.py` | Reused | `submitted` calls the existing `record()` |
| `cli.py` | Adapted | New commands: `run`, `build-pdf`, `sheet export`, `status`, `api serve`. `skills install` writes `.claude/skills/` too |
| `pipeline.py`, `matcher.py`, `tailor.py`, `checks.py`, `publish.py`, `api.py`, `logging_setup.py` | New | The stages above |
| `skills/resume-tailor`, `skills/job-match-rubric` | New, adapted from the existing skills | Headless rules, no questions |
| `CLAUDE.md`, `.claude/settings.json` | New | So the SDK loads project settings |
| Existing 8 skills | Reused for manual use | Not loaded by the pipeline |
| `build-resume.sh`, `tools/tectonic` | Replaced by `build-pdf` and Linux Tectonic | The binary is macOS-only |
| `main.tex` template | Reused | Single file, standard packages |
| Per-run scripts in `.job-finding/runs/` | Not used | One-off and hard-coded; the 15-day and repeat rules are re-implemented in code |
| Dockerfiles, systemd units, Caddyfile | New | |
| Chrome extension | New | |

## 9. Trade-offs at a glance

| ID | Choice | Alternative | Why |
|---|---|---|---|
| T1 | Code drives the run; SDK only for score and tailor | One agent does everything | Cheaper, repeatable, resumable, fewer permissions |
| T2 | Code uploads and writes rows | Agent tools do it | Failed checks can't be published; retries are safe |
| T3 | Keyword prefilter + model score | Either one alone | Cost versus judgment |
| T4 | Prompt rules + code check + your review | Prompt rules only | Invented skills get caught before you see them |
| T5 | SQLite with WAL on one host | Managed database | Keeps existing code, costs nothing |
| T6 | HTTPS on demand | WebSocket with keepalive | Nothing to keep alive in MV3 |
| T7 | Standard-library HTTP server | FastAPI | Few endpoints; matches the project's style |
| T8 | Fill forms in your browser | Headless browser on the server | Guardrails, captchas |
| T9 | Caddy with a domain, or Tailscale | — | Waiting on your answer to 15 |

## 10. Not in v1

Google Sheets sync, cover letters, LinkedIn/Indeed/Naukri, Greenhouse and Lever form adapters (they come after Ashby), automatic submission (never), alerts, multiple users.
