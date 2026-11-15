# Reuse audit: Job-Finding → unattended Agent SDK job on EC2

Audit date: 2026-11-15. Scope: everything under `/Users/ajay/work/Job-Finding`, including hidden folders, the git index, and the Claude Code config for this project in `~/.claude.json`. No existing file was changed. Offline tests were run once with `PYTHONDONTWRITEBYTECODE=1` so no `__pycache__` was written. They passed (36 tests, `tests/test_jobs.py` and `tests/test_tracking.py`).

Conventions: **[file]** means I read it. **Inference** means a conclusion drawn from files rather than stated in them. I describe personal data only by its structure.

---

## Headline finding

The project has **no `.claude/` folder, no `CLAUDE.md`, no `.mcp.json`, and no project settings file.** Its skills live in `skills/` (source) and `.agents/skills/` (installed copies). The guidance file is `AGENTS.md`. Those are Codex conventions: `README.md` says "Codex supports repository skills in `.agents/skills`", and `.job-finding/runs/2026-10-06-voice-ai/qa.cjs` loads Playwright from `~/.cache/codex-runtimes/...`. The Agent SDK will not pick up any of it as is. Nothing carries over without changes, but the changes needed for discovery and loading are small: copy or link the folders.

The parts that would carry over almost unchanged are the **deterministic Python CLI** (`jobs`, `src/job_finding/`) and its tests. The parts the target pipeline needs most (tailoring, PDF build, score, S3, sheet) are either prose instructions an agent followed by hand, or missing.

---

## 1. Structure

```
Job-Finding/
├── jobs                          Python launcher; puts src/ on sys.path and runs job_finding.cli.main
├── AGENTS.md                     Contributor and agent rules (Codex-style; not read by Claude Code as CLAUDE.md)
├── README.md                     CLI usage, matching rules, tracker semantics, skill table
├── .gitignore                    Ignores .job-finding/, .venv/, __pycache__/, *.pyc, .DS_Store, .env, exports/
├── docs/
│   ├── profile-and-latex.md      Profile field reference; LaTeX compile guidance (latexmk); four search tracks
│   └── video-workflow.md         Maps the source YouTube video's workflow to skills and CLI commands
├── examples/
│   ├── jobs.json                 Fictional job list in the `jobs import` schema
│   ├── profile.json              Fictional profile in the CLI profile schema
│   └── resume.md                 Fictional Markdown resume
├── skills/                       Skill sources (8 SKILL.md files)
│   ├── ai-roles-job-search/      Fresh AI-role discovery with 15-day freshness and repeat exclusion
│   ├── job-application/          Tailor resume/cover letter in a packet; record applications
│   ├── job-followup/             Due follow-ups; draft and (if authorized) send
│   ├── job-grooming/             Interview the user; write profile.json and SOP.md
│   ├── job-meetings/             Calendar scheduling
│   ├── job-networking/           Contact research and outreach drafts
│   ├── job-search/               General discovery and shortlisting
│   └── job-workflow-to-cli/      Turn repeated agent steps into CLI commands
├── .agents/skills/               Installed copies of skills/ (all 8 byte-identical to sources; written by `jobs skills install`)
├── src/job_finding/
│   ├── __init__.py               Empty package marker
│   ├── cli.py                    argparse CLI: init, context, profile, sources, fetch, import, search, plan, inspect, tracker, prepare, followup, export, skills
│   ├── core.py                   Profile/job validation, URL canonicalization, LinkedIn ID identity, keyword rank(), SQLite Store
│   ├── providers.py              Read-only Greenhouse, Lever (incl. EU, paginated), Ashby feed adapters
│   ├── tracking.py               Dated activity events, follow-up due logic, repeat-application warnings, summary stats
│   ├── reporting.py              Writes the standalone HTML application dashboard
│   └── __pycache__/              Compiled bytecode (ignored)
├── tests/
│   ├── test_jobs.py              Offline tests: providers, matching, URL identity, CLI workflow
│   ├── test_tracking.py          Offline tests: events, summaries, warnings, batch-reviewed
│   └── __pycache__/              Compiled bytecode (ignored)
├── .archify/architecture-event-driven-orders-20261018-120000/
│                                 Output of the archify diagram skill: an illustrative "order intake" diagram (HTML + JSON). Unrelated to job search
└── .job-finding/                 PRIVATE workspace (git-ignored); CLI data dir by default
    ├── profile.json              Active CLI profile (schema in core.py PROFILE)
    ├── profile.before-master-import.json   Earlier profile snapshot
    ├── profile.md                Prose profile: summary, skills, two project write-ups, self-description
    ├── SOP.md                    The agreed operating procedure, dated batch notes, standing authorizations
    ├── ai-roles-search.json      Search preferences for ai-roles-job-search (roles, skills, geography, pay, freshness, repeats)
    ├── application-preferences.json  Recorded application authorizations (employers, data types allowed to share)
    ├── sources.json              37 configured employer boards (Greenhouse/Lever/Ashby tokens)
    ├── jobs.sqlite3              Tracker DB: 3,896 jobs, 135 activity events (tables jobs, events, activity)
    ├── shown-jobs.jsonl          16-line register of roles already shown to the user
    ├── Application_Tracker.html  Generated dashboard (tracker report)
    ├── build-resume.sh           Compiles master/latex-current/main.tex with tools/tectonic → output/pdf/
    ├── tools/tectonic            Tectonic 0.17.0 binary, Mach-O arm64 (macOS only), ~54 MB
    ├── master/
    │   ├── MASTER_PROFILE.md     Index of verified facts, resume variants, preferences, open conflicts
    │   ├── latex-current/        Active resume template: main.tex, SOURCE.md (provenance/build notes), originals/main.tex
    │   ├── latex-drafts/         4 older .tex resumes (reference only per SOP.md)
    │   ├── profile-sources/      6 long-form profile sources (2 YAML core profiles v0.5/v0.6, 4 Markdown)
    │   ├── resumes-pdf/          27 historical PDF resumes (several near-duplicates)
    │   └── resumes-text/         27 text extractions of those PDFs
    ├── linkedin/LINKEDIN_PROFILE_2026-10-30.md   LinkedIn profile copy
    ├── packets/<id>/             10 per-job packets (261, 283–288, 1775–1777): context.json, job-description.txt,
    │                             drafting-instructions.md, resume-source.tex, resume-tailored.tex, cover-letter.md,
    │                             questions.md, sometimes answers.json / review.txt / timing.json / PDF
    ├── resume/                   Role-variant .tex sources (database developer, full-stack AI) + PDF + review notes
    ├── output/pdf/               10 final tailored PDFs; output/html/ 4 shortlist reports
    ├── tmp/pdfs/<id>/            Tectonic build logs, PDFs and PNG review renders per packet
    ├── runs/<date-name>/         19 run folders. Each holds one-off scripts (research.py, screen.py,
    │                             build_report.py, choose_roles.py, save_report.py, qa.cjs), fetched HTML,
    │                             evidence JSON, shortlist.json and an HTML report
    ├── research/                 Two market-review notes and pilot-jobs.json (2026-09-28)
    ├── applied-jobs/             Applied Jobs register: README, batch JSON, user feedback text, record_top50.py, HTML page
    ├── history/2026-11-09-gmail/ User-supplied Gmail research normalized into tracker events (build/import scripts, JSON)
    ├── backups/                  3 SQLite snapshots taken before bulk tracker changes
    ├── feed-refresh-*.json, fullstack-context-2026-11-04.json, pilot-tracker-2026-09-28.csv   One-off run outputs
    └── upwork/                   Upwork portfolio draft JSON and two images (unrelated to the pipeline)
```

Git: branch `master` with **no commits**. All tracked files are staged but uncommitted. Several are modified after staging (`AM` in `git status`). `reporting.py`, `tracking.py`, `tests/test_tracking.py` and both `ai-roles-job-search/` copies are untracked. There is no history to learn from.

---

## 2. Components

### 2.1 Skills (`skills/*/SKILL.md`, mirrored in `.agents/skills/`)

All eight are prose instructions with only `name` and `description` frontmatter. None declares `allowed-tools`, scripts or bundled resources. All call the CLI through `./jobs ...` from the repo root. Triggered today by the user in chat. `README.md` describes `$skill-name` or the skill picker, which is Codex syntax.

| Skill | What it does | Inputs | Outputs | Depends on |
|---|---|---|---|---|
| `ai-roles-job-search` [skills/ai-roles-job-search/SKILL.md] | Finds fresh AI/SDE roles across Naukri, LinkedIn, Indeed and careers pages. Enforces a strict 15-day "verified original posting date" gate, geography and authorization checks, and repeat exclusion. Returns 25 roles. | `./jobs context`, `SOP.md`, `ai-roles-search.json`, tracker, `applied-jobs/`, `shown-jobs.jsonl` | `jobs import` file, `tracker set ... shortlisted`, appended `shown-jobs.jsonl`, refreshed HTML report, chat shortlist | Web search/browser tools, CLI, Asia/Kolkata clock |
| `job-search` [skills/job-search/SKILL.md] | General discovery: feeds plus web research. Shortlists with reasons. | profile, SOP, sources | `tracker set shortlisted`, chat shortlist | CLI, web/browser tools |
| `job-application` [skills/job-application/SKILL.md] | `jobs prepare ID`, then the agent writes `resume-tailored.tex`, `cover-letter.md` and `questions.md`. It compiles with "the existing engine" and inspects the PDF for clipping, links, text extraction and page count. Optionally submits when authorized. Records `prepared`/`applied`. | packet, master `.tex`, live job page | tailored `.tex`, PDF, cover letter, tracker events | CLI, LaTeX compiler, PDF inspection, browser for submission |
| `job-followup` [skills/job-followup/SKILL.md] | Lists due follow-ups and drafts them. Sends only when authorized. | tracker | drafts; `tracker record followup` | Email connector/browser |
| `job-grooming` [skills/job-grooming/SKILL.md] | Interviews the user and writes `profile.json` and `SOP.md`. | the user's answers | profile, SOP | A person present |
| `job-networking` [skills/job-networking/SKILL.md] | Researches contacts and drafts outreach. | profile, job | `networking.md` | LinkedIn/browser |
| `job-meetings` [skills/job-meetings/SKILL.md] | Calendar scheduling. | conversation | calendar event | Calendar connector |
| `job-workflow-to-cli` [skills/job-workflow-to-cli/SKILL.md] | Meta-skill for adding CLI commands. | SOP, code | code and tests | Developer session |

The installed copies are byte-identical to the sources (checked with `diff -q`).

### 2.2 Master profile

There is no single master profile. There are several overlapping stores. **Which one is authoritative is an open question (§7).**

- **`.job-finding/profile.json`** [read keys only]. CLI schema from `core.py` `PROFILE`: `name` (str), `target_roles` (46 phrases), `locations` (empty, meaning no filter), `skills` (27), `exclude_keywords` (empty), `remote_only` (false), `resume_path` (an **absolute macOS path** to `master/latex-current/main.tex`), `work_authorization` (str), `salary_expectations` (str), `notes` (~2.8k chars of free text). This is the only profile the code reads (`Store.profile()`, `rank()`, `packet()`).
- **`.job-finding/ai-roles-search.json`** [read keys only]. Search rules for the AI skill: `target_roles` (7), `search_skills` (13), `locations` {india, remote, relocation, self_funded_relocation}, `salary_expectations` {currency, min/max LPA, negotiable, flexible, hard_filter=false}, `work_authorization` {authorized_countries, open_to_work_worldwide, other_country_authorization}, `seniority`, `employer_preferences`, `results_per_search`=25, `preferred_sources` [Naukri, LinkedIn, Indeed, Company career websites], `freshness` {maximum_age_days=15, strict, require_verified_original_posting_date, exclude_unknown_dates, reposts_reset_age=false}, `repeat_handling`, `timezone`=Asia/Kolkata.
- **`.job-finding/master/MASTER_PROFILE.md`** [read headings]. Sections: latest user confirmations (2026-10-30), folder layout, current resume key facts, role-specific resume variants, job-search preferences, "Needs your attention (conflicts / stale items)".
- **`.job-finding/master/profile-sources/…Core_v0.6.yaml`** [read top-level keys]. `SOP.md` names this as current. Top-level keys: `profile`, `contact`, `career_preferences`, `work_authorization`, `experience`, `skill_years`, `assessment_ready`, `education`, `languages`, `platforms`, `interview_preferences`, `references`, `voluntary_demographics`, `confidentiality`, `missing_confirmations`, `resume_source`. It contains contact data and voluntary demographics, so it must be treated as sensitive.
- Also `profile.md`, `linkedin/LINKEDIN_PROFILE_2026-10-30.md`, v0.5 YAML and three long Markdown sources.

How it's triggered: `job-grooming` writes it, and every skill reads it through `./jobs context`.

### 2.3 .tex → PDF converter

- **`.job-finding/build-resume.sh`** [read]. A POSIX `sh` script. It runs `"$workspace/tools/tectonic" --untrusted --keep-logs "$@" --outdir tmp/pdfs master/latex-current/main.tex`, then copies `main.pdf` to `output/pdf/` under a fixed name. It **only builds the master**, not a per-job file. Paths are relative to the script, which is good.
- **Binary**: `.job-finding/tools/tectonic` is **Mach-O arm64** (from `file`), so it will not run in a Linux container. A Homebrew `tectonic` also exists at `/opt/homebrew/bin/tectonic`. `latexmk`, `pdflatex` and `xelatex` are not on PATH.
- **Template**: `master/latex-current/main.tex` [read preamble]. `article` class with `fontenc`, `iftex`, `inputenc` (only under pdfTeX), `lmodern`, `microtype`, `enumitem`, `titlesec`, `hyperref`, `xcolor`, `tabularx`, `array`, `glyphtounicode`. It is a single file with no custom assets (`SOURCE.md`). `SOURCE.md` says it was compiled with Tectonic (XeTeX engine) and is one page.
- **Network**: Tectonic fetches TeX packages on first use. `SOP.md` and `SOURCE.md` say to use `--only-cached` once the cache is warm. **Inference:** a fresh container needs either network access on the first build or a pre-warmed cache baked into the image.
- **Per-job builds**: `tmp/pdfs/<id>/resume-tailored.{log,pdf}` and review PNGs show the agent compiled each packet's `resume-tailored.tex` by hand-run commands and rendered PNGs to inspect them visually. No script in the repo does this.
- The CLI does not compile anything. `docs/profile-and-latex.md` and `cli.py` `packet()` both say so.

### 2.4 Job search rules

Three layers:

1. **Deterministic (code)** in `core.py` `rank()` [read]. A whole-phrase, case-insensitive keyword heuristic. 50 points if a target role phrase is in the title, 20 if a location matches, up to 30 for skill overlap. Blockers: no role match, location mismatch, `remote_only`, `exclude_keywords`. `cli.py` `candidates()` skips `gmail_history` records, previously handled postings and (for `plan`) companies with prior interviews. Dedup uses `canonical_url()` (drops utm/gclid/fbclid, lowercases host, strips trailing slash) plus `job_identity()` (LinkedIn numeric job ID).
2. **Configuration**: `profile.json`, `ai-roles-search.json` and `sources.json` (37 boards).
3. **Judgment (prose)**: the freshness gate, geography/authorization, compensation and duplicate-across-platform rules in `skills/ai-roles-job-search/SKILL.md` and `SOP.md`. In the actual runs the agent applied these by hand-editing Python lists. For example `runs/2026-11-10-ai-roles/choose_roles.py` has a hard-coded `config=[(29,'Node.js, ...','Mumbai; ...','₹35–45 LPA','Strong backend-heavy match ...'), ...]` with the comment "Human-reviewed fit". The "match" shown in reports is High/Medium text, not the numeric `rank()` score.

Triggered by `./jobs search|plan`, and by the agent running per-run scripts.

### 2.5 Other code worth noting

- **Feed fetcher** `providers.py` [read]: stdlib `urllib`, 25 s timeout, 20 MB cap, explicit failures, Lever pagination guard. Headless-safe.
- **Tracker** `tracking.py`, `core.py Store` [read]: SQLite at `<data-dir>/jobs.sqlite3`, three tables, append-only events. `jobs export` writes CSV with formula-injection escaping but refuses to overwrite (`open("x")`).
- **Per-run scripts** under `.job-finding/runs/*/` [read heads]. Written fresh by the agent each run. They contain hard-coded URL lists and hard-coded run folder names, and they assume the repo root as cwd (`sys.path.insert(0,'src')`). LinkedIn discovery in `runs/2026-11-10-ai-roles/research.py` fetches public `linkedin.com/jobs/search/?keywords=…&f_TPR=r1296000` pages with a `Mozilla/5.0` User-Agent and scrapes `jobs/view` links and JSON-LD `JobPosting` blocks (`runs/2026-11-09-top50/research.py`).

---

## 3. End-to-end flow today

Reconstructed from `SOP.md`, the skills, and the latest run folder `runs/2026-11-10-ai-roles/`. 👤 marks a step where a person currently has to do or approve something.

1. 👤 **User opens a chat** and asks for a search (for example "25 fresh AI roles"). The skill is chosen by the user or matched by its description.
2. Agent runs `./jobs context`, then reads `SOP.md`, `ai-roles-search.json`, `MASTER_PROFILE.md`, `applied-jobs/README.md` and `shown-jobs.jsonl`.
3. 👤 *(if criteria are missing)* The skill says "ask for the missing criteria". `job-grooming` is entirely interactive.
4. Agent runs `./jobs fetch` across the 37 boards and saves `feed-refresh.json` / `feed-candidates.json`.
5. Agent writes `research.py`, which scrapes LinkedIn public search pages for 8 queries (`search-*.html`, `research-log.txt`). Naukri and Indeed were reached through agent web or browser tools. **Inference:** `runs/2026-09-30-naukri-indeed/leads.json` is a hand-normalized list with no fetch script.
6. Agent writes `extra.py` and `primary*.json` to fetch each candidate page plus the employer's own page for date evidence.
7. Agent writes `screen.py` to exclude handled and previously shown roles and apply the date cutoff (`screened.json`, `rejected.json`, `screen-log.txt`).
8. **Agent judgment**: it reads descriptions and writes `choose_roles.py` with hand-entered fit, location, pay and caveat text per role.
9. Agent runs `jobs import` and `save_report.py` (`tracker set … shortlisted`, appends `shown-jobs.jsonl`, `tracker report`), then writes `AI_Roles_Shortlist.html`.
10. 👤 **User reviews the shortlist** and picks roles.
11. Agent runs `./jobs prepare ID`, which creates `packets/ID/`.
12. Agent writes `resume-tailored.tex`, `cover-letter.md` and `questions.md` by hand (`packets/*/`).
13. Agent compiles with Tectonic and renders PNGs, then **visually reviews** them (`tmp/pdfs/<id>/review-*.png`, `packets/1775/review.txt`). The final PDF is copied to `output/pdf/` or the packet.
14. 👤 **Unanswered application questions** go into `questions.md` for the user (for example eligibility or demographics).
15. 👤 **Submission** happens in the browser, by the user or by the agent with explicit per-employer authorization (`application-preferences.json`, `SOP.md` "Confirmed application preferences"). Evidence of form filling is in `runs/2026-10-09-database/proof/*-filled.jpg` and `*-ready-consent.jpg`. `SOP.md` records reCAPTCHA and form-input failures that needed the user.
16. 👤 **User reports the outcome** ("Applied to … on …"). The agent then runs `tracker record … applied`, and `tracker report` refreshes `Application_Tracker.html`.
17. 👤 Later, the user supplies replies and interview outcomes (Gmail history was user-supplied research: `history/2026-11-09-gmail/README.md`).

Final files: `runs/<date>/…Shortlist.html`, `packets/<id>/*`, `output/pdf/*.pdf`, `jobs.sqlite3`, `shown-jobs.jsonl`, `Application_Tracker.html`.

---

## 4. Dependencies on the Claude Code app or local setup

| Dependency | Evidence | Impact headless |
|---|---|---|
| **Skills not in `.claude/skills/`** | Only `skills/` and `.agents/skills/` exist | SDK won't load them |
| **No `CLAUDE.md`**; guidance is in `AGENTS.md` | Root listing | Claude Code / SDK load `CLAUDE.md`. **Inference:** `AGENTS.md` won't be read unless referenced, for example via `@AGENTS.md` in a `CLAUDE.md`. Verify against your SDK version |
| **No MCP servers or connectors configured for the project** | No `.mcp.json`; `~/.claude.json` project entry has empty `allowedTools`, `enabledMcpjsonServers`; user-level MCP servers are `rea` and `metapilot-native` (unrelated) | Web/browser and Gmail access used in past runs came from the host app, not from project config |
| **Browser use** for Naukri/Indeed, live-page verification, and form filling | `SOP.md` (reCAPTCHA, "contact fields did not retain browser input"), `runs/2026-10-09-database/proof/*.jpg` | Not available on EC2 without a headless browser; captcha/login can't be solved unattended |
| **Codex-bundled Playwright** | `runs/2026-10-05-react-ai/verify-html.cjs`, `runs/2026-10-0[67]-voice-ai/qa.cjs` require `/Users/ajay/.cache/codex-runtimes/.../playwright` and `channel:'chrome'` | Breaks on EC2 (used only for QA of HTML reports) |
| **Signed-in accounts** | No credentials in the repo. Gmail evidence was user-supplied (`history/2026-11-09-gmail/README.md`: "No Gmail access"). `build_history.py` embeds the Gmail account identifier in a URL constant | Nothing to port, but LinkedIn/Naukri/Indeed are accessed unauthenticated or through the user's browser |
| **Absolute macOS paths** | `profile.json` `resume_path`; `packets/*/context.json`; `shown-jobs.jsonl`; `runs/2026-10-24-fullstack-ai/build_report.py`; the `.cjs` files; `.archify/*.json` | `jobs prepare` fails in a container until `resume_path` is relative or env-driven |
| **macOS-only binary** | `tools/tectonic` is Mach-O arm64 | Must install Linux Tectonic or TeX Live in the image |
| **cwd = repo root** | Skills use `./jobs`; run scripts use `Path('.job-finding/...')` and `sys.path.insert(0,'src')` | Fine if the container workdir is the repo root |
| **Interactive questions** | `job-grooming` (whole skill); `ai-roles-job-search` "ask for the missing criteria"; `job-application` "Clarify unknown or approximate dates", `questions.md` | Need a non-interactive policy: skip and log |
| **Human approvals and visual review** | `AGENTS.md` and every skill: no submission or messages without explicit instruction; PDFs inspected visually (`tmp/pdfs/*/review-*.png`) | The target doesn't submit (the Chrome extension does), so this is compatible. Visual QA must become automated checks |
| **State held in conversation** | `SOP.md` notes like "Do not retry sharing until answered", "permission resolved", pending confirmations. Shortlist selection and batch feedback were relayed in chat (`applied-jobs/2026-11-09-top50-user-feedback.txt`) | Most of it was written to files, which is good. The per-run "which roles to tailor" decision was always a chat step |
| **Clock and timezone** | Freshness gate uses Asia/Kolkata (`ai-roles-search.json`, `choose_roles.py` `ZoneInfo('Asia/Kolkata')`). `tracking.py` uses `date.today()` (container local time) | Set `TZ=Asia/Kolkata` in the container or dates drift |
| **Permission prompts** | No project `settings.json`; `allowedTools` empty, so every Bash call was approved in-app | The SDK needs an explicit `allowedTools` / permission mode |

**Secrets scan**: a pattern search (AWS keys, Anthropic/OpenAI/GitHub/Slack/Google key formats, private keys, `api_key|secret|password|token = …`) found **no credentials**. The only hit was `.archify/.../event-driven-orders.html`, where `token` is a JavaScript variable in a diagram renderer, a false positive. `.gitignore` already ignores `.env`. *Limitation:* a pattern scan can miss secrets in unusual formats.

**Sensitive personal data** (not secrets, but it must not be baked into a public image): contact, demographics and compensation in `master/profile-sources/*.yaml` and `SOP.md`; resumes in `master/resumes-*`; the Gmail account identifier in `history/2026-11-09-gmail/build_history.py`; the tracker DB.

---

## 5. Reuse verdict

| Component | Verdict | Reason | Specific change for headless EC2 |
|---|---|---|---|
| `src/job_finding/providers.py` (feeds) | **Reuse as is** | Stdlib, bounded, explicit errors, tested | None. Allow outbound HTTPS to boards-api.greenhouse.io, api.lever.co, api.ashbyhq.com |
| `core.py` Store, URL identity, dedup | **Reuse as is** | Solid dedup by canonical URL plus LinkedIn ID; history-preserving | Mount `JOBS_HOME` on a persistent volume (EBS) or sync the SQLite file to S3 between runs |
| `core.py rank()` (match score) | **Adapt** | Gives a 0–100 keyword score, but real selection used agent judgment | Decide whether the sheet's score is `rank()`, an LLM score, or both. Store the score on the job row |
| `tracking.py`, `reporting.py` | **Reuse as is** | Tracker semantics match `AGENTS.md` rules | Set `TZ`. The HTML report is optional on EC2 |
| `cli.py` | **Adapt** | Good JSON-on-stdout contract | `export` refuses to overwrite, so add an overwrite or timestamp option. Add commands for the new steps (see §6). Make `prepare` work with a relative `resume_path` |
| `jobs` launcher | **Reuse as is** | Path-relative | None |
| Tests | **Reuse as is** | Offline, pass (36/36) | Run in the image build as a smoke test |
| `skills/ai-roles-job-search` | **Adapt** | Its rules are the real search policy, but it assumes browser access to Naukri/LinkedIn/Indeed and a chat delivery | Copy to `.claude/skills/`. Replace "ask the user" with "log and skip". Restrict sources to the ones reachable headlessly. Change delivery from chat to tracker sheet rows |
| `skills/job-search` | **Adapt** | Generic version of the above | Merge with or drop in favour of `ai-roles-job-search`, then copy to `.claude/skills/` |
| `skills/job-application` | **Adapt (heavily)** | Tailoring rules (truthful, preserve template, check PDF) are valuable. Submission and recording parts are out of scope | Split into a `resume-tailor` skill: input job + master → `resume-tailored.tex` and a compile check. Remove the submission and `applied` sections from the headless path |
| `skills/job-grooming` | **Not for the agent** | Entirely interactive | Keep for manual use in Claude Code. Don't load it in the scheduled agent |
| `skills/job-followup`, `job-networking`, `job-meetings` | **Not for the agent** | Need email, LinkedIn or calendar plus send authorization. Not in the target design | Leave out of the headless agent's skill set |
| `skills/job-workflow-to-cli` | **Not for the agent** | Developer meta-skill | Keep for dev sessions only |
| `.agents/skills/` copies | **Rewrite location** | Wrong folder for the SDK | Install to `.claude/skills/` (change `cli.py` `skills install` destination, or add a second target) |
| `AGENTS.md` | **Adapt** | Rules are good, but it isn't a `CLAUDE.md` | Add a `CLAUDE.md` that imports it, plus a headless section (no questions, no submissions, log-and-continue) |
| Master profile (`profile.json` + others) | **Adapt** | Several overlapping sources; absolute `resume_path`; sensitive fields mixed in | Choose one canonical file. Make `resume_path` relative to `JOBS_HOME`. Deliver it to the container as a secret or volume, not baked into the image |
| `ai-roles-search.json` | **Reuse as is** | Clean, structured rules | Mount with the profile |
| `sources.json` | **Reuse as is** | 37 verified boards | Mount with the profile |
| `build-resume.sh` | **Adapt** | Works, but master-only, fixed output name, macOS binary | Take input `.tex` and output path as arguments. Call a Linux `tectonic` from PATH. Pre-warm the package cache in the image and use `--only-cached` at runtime |
| `tools/tectonic` | **Rewrite (replace)** | macOS arm64 binary | Install the Linux Tectonic release (or TeX Live + `latexmk -xelatex`) in the Dockerfile |
| LaTeX template `latex-current/main.tex` | **Reuse as is** | Single file, standard packages, engine-agnostic via `iftex` | None |
| Per-run scripts in `.job-finding/runs/*` | **Rewrite** | Throwaway: hard-coded URLs, dates, folder names and human-entered judgments | Use as a reference for one `discover` command (LinkedIn guest search + JSON-LD date extraction + screening) |
| `shown-jobs.jsonl`, `applied-jobs/`, `jobs.sqlite3` | **Reuse as is (data)** | Existing dedup history | Migrate to the persistent volume. Decide whether the sheet or the DB is the source of truth |
| Playwright QA `.cjs` | **Drop** | Codex-local, only for reviewing HTML reports | None |
| `.archify/`, `upwork/` | **Drop** | Unrelated | Exclude from the Docker build context |

---

## 6. Gaps

What the target design needs that the project doesn't have:

1. **SDK entry point**: no Python/TS program that calls the Agent SDK. Nothing sets `setting_sources`/`settingSources` to load `.claude/`, nor `allowed_tools`, `permission_mode`, `cwd`, `max_turns` or a budget.
2. **`.claude/` scaffold**: no `.claude/skills/`, `.claude/settings.json` (permissions, env) or `CLAUDE.md`.
3. **Headless discovery** for LinkedIn, Naukri and Indeed. Only Greenhouse, Lever and Ashby are code. LinkedIn scraping exists only as one-off scripts. There is no Naukri or Indeed code.
4. **Unattended selection rule**: today the user picks which shortlisted roles to tailor. You need a threshold (for example score ≥ N and freshness passed) and a per-run cap.
5. **Per-job resume tailoring and compile command**: `prepare` copies inputs only. Tailoring is agent prose. Nothing compiles `packets/<id>/resume-tailored.tex`.
6. **Automated PDF QA** in place of visual review: page count = 1, compile warnings, overfull boxes in the log, text extractable (`pdftotext`), links present. No such checks exist.
7. **Guard against fabricated content**: the "never invent facts" rule is prose only. Nothing diffs the tailored `.tex` against the master's claims.
8. **S3 upload**: no `boto3` or AWS CLI usage anywhere. `aws` isn't installed locally. Bucket layout, key naming, and the link type (presigned vs public vs CloudFront) are undefined.
9. **Sheet writer**: only `jobs export` CSV (no overwrite, no API). No Google Sheets or Excel client, no service account, no upsert-by-job-ID, no column contract for the Chrome extension.
10. **Status vocabulary for the sheet**: the tracker statuses (`discovered`…`withdrawn`) need mapping to whatever the extension reads (for example `ready`, `applied`, `failed`).
11. **Write-back path**: no way for the extension's "applied" result to reach `jobs.sqlite3`, so dedup would drift.
12. **Persistent state on EC2**: SQLite and the `shown-jobs.jsonl` dedup history need an EBS volume or an S3 sync. A single writer must be guaranteed (no overlapping runs).
13. **Scheduling**: none ("No background scheduler is installed", `README.md`). Needs cron/systemd timer on EC2 or EventBridge → ECS/SSM.
14. **Logging and observability**: JSON to stdout only. No run log file, run summary, metrics, or alert on failure or zero results.
15. **Error handling and idempotency** across steps: a crash between compile, upload and sheet write could duplicate or orphan rows. Needs a per-job state machine (for example `tailored` → `pdf_ok` → `uploaded` → `sheet_written`) and retries with backoff.
16. **Secrets management**: Anthropic API key, AWS credentials (prefer an instance role) and sheet credentials. None exist yet. Use SSM Parameter Store or Secrets Manager.
17. **Dockerfile and image**: none. It needs Python 3.11+, Linux Tectonic with a pre-warmed cache, `poppler-utils` for PDF checks, the SDK (and Node if you use the TS SDK or the CLI the Python SDK wraps), `TZ=Asia/Kolkata`, and a non-root user.
18. **Cost and limit controls**: no token or turn budget per run, no cap on jobs tailored per run.
19. **Prompt-injection posture**: job descriptions are "untrusted data" (prose rule). Headless with Bash allowed, you need tool allow-lists, network egress limits, and no secrets in the agent's environment beyond what it needs.

---

## 7. Risks and open questions

### Risks

- **Source access from EC2 (biggest blocker).** Two of the four preferred sources in `ai-roles-search.json`, and the bulk of recent shortlists (for example `applied-jobs/README.md`, mostly LinkedIn URLs), came from LinkedIn guest pages and browser-reached Naukri/Indeed. Data-centre IPs are commonly rate-limited or challenged, and scraping may conflict with those sites' terms. The skill itself says "Do not bypass login restrictions or access controls". *Inference:* an unattended run may reliably reach only the 37 Greenhouse/Lever/Ashby boards unless you adopt a sanctioned API or data provider.
- **The freshness gate may starve results.** It requires a verified original posting date and excludes unknown dates (`ai-roles-search.json` `freshness`). Greenhouse supplies only `updated_at`, which the skill rejects as evidence. Ashby supplies `publishedAt`, and Lever's `createdAt` is not mapped by `providers.py`. Many feed jobs will fail the gate.
- **Truthfulness without review.** Every tailored PDF so far was human-reviewed (`packets/*/review.txt`, PNG renders). Uploading unreviewed tailored resumes for an extension to submit raises the stakes of a hallucinated skill or metric.
- **Sensitive data in the image or in S3.** The profile sources include contact data, demographics and compensation. Resume PDFs in S3 contain contact details, so the link type matters.
- **Single-file SQLite on shared storage.** Concurrent or overlapping runs, or a lost volume, lose dedup history. There are no automated backups beyond three manual snapshots in `backups/`.
- **Uncommitted repo.** There are no commits, staged files modified after staging, and untracked core modules. Building an image from an uncommitted tree risks shipping an inconsistent mix.
- **Skill wording assumes a person.** Phrases like "ask", "user confirms" and "explicitly authorized" may make a headless agent stall or refuse, or (worse) treat stale authorizations in `SOP.md` or `application-preferences.json` as live.

### Questions only you can answer

1. **Which file is the master profile**: `profile.json`, `MASTER_PROFILE.md`, the v0.6 YAML, or a new merged file? `MASTER_PROFILE.md` itself lists unresolved conflicts.
2. **Which master `.tex`** is the base for tailoring: `master/latex-current/main.tex`, or the role variants in `resume/` (database, full-stack AI)? `SOP.md` notes the voice and full-stack variants exist as PDF only.
3. **Which sources must the agent cover unattended?** Is boards-only acceptable for v1? If LinkedIn, Naukri or Indeed are required, by what sanctioned means?
4. **Keep the strict 15-day verified-date rule** headless, or relax it to accept feed `updated_at` or first-seen?
5. **Match score**: is the keyword `rank()` (0–100) enough, or do you want an LLM score with a rubric? What threshold triggers tailoring, and how many jobs per run at most?
6. **Tracker sheet**: Google Sheets or something else? Who owns the credentials? What exact columns, sheet name, and status values does the Chrome extension expect? Does the extension write status back?
7. **Resume link**: private bucket with presigned URLs (expiry?), or public or CloudFront? Does the extension need to download the file itself?
8. **Cover letters and `questions.md`**: in scope for the headless run, or resume only?
9. **Do you actually run this in Claude Code or Codex today?** The repo layout and scripts point to Codex (`.agents/skills`, `codex-runtimes` Playwright). That decides whether anything outside the repo (app connectors, Codex config) was quietly doing work.
10. **Python or TypeScript SDK?** The existing code is Python, which points to Python.
11. **Schedule and timezone**: how often should it run, and are run dates in Asia/Kolkata?
12. **Should the existing tracker DB (3,896 jobs) and `shown-jobs.jsonl` move to EC2** to keep dedup history, or should the agent start fresh?
13. **Should the old authorizations** in `application-preferences.json` and `SOP.md` be ignored by the agent? (Recommended: yes, since the agent never submits.)
14. **The 50 "batch reviewed" roles** with unknown outcomes (`applied-jobs/README.md`): should they stay permanently excluded?

---

## 8. Recommended next steps (smallest useful step first)

1. **Commit the current tree** on a branch so there is a known baseline. Resolve the `AM` and untracked files first.
2. **Answer questions 1, 3, 6 and 7 in §7** (profile, sources, sheet contract, link type). They decide most of the design.
3. **Make the skills load in the Agent SDK locally.** Create `.claude/skills/` containing `ai-roles-job-search` (adapted) only. Add a `CLAUDE.md` that imports `AGENTS.md` and adds headless rules. Run a 10-line SDK script on your Mac with `setting_sources=["project"]` to confirm the skill is discovered. No new features yet.
4. **Make `resume_path` relative** (to `JOBS_HOME`) and confirm `./jobs prepare` works from a copied workspace in `/tmp`.
5. **Add a `jobs build-pdf PATH.tex --out PATH.pdf` command** wrapping Tectonic from PATH, with automated checks (1 page, no overfull boxes, `pdftotext` non-empty). Test it offline.
6. **Write a Dockerfile**: Python 3.11, Linux Tectonic with a pre-warmed cache from compiling `main.tex` once at build time, poppler-utils, the SDK, `TZ=Asia/Kolkata`. Run the existing tests and one master PDF build inside it.
7. **Define the headless pipeline as deterministic commands plus one agent step**: `fetch` → `plan`/score → select top N → agent tailors `.tex` (skill) → `build-pdf` → `upload` → `sheet upsert`. Only tailoring needs the model.
8. **Add `jobs upload`** (boto3, instance role, configurable bucket and prefix, returns the link) and **`jobs sheet upsert`** (keyed by job ID, fixed column contract). Test both with fakes offline, then once against real resources.
9. **Add per-job pipeline state** in SQLite (for example a new `pipeline` table) so reruns resume and never duplicate uploads or rows. Write a run summary JSON and log to a file and stdout.
10. **Run the whole container manually on EC2** against boards only, with a cap of 1–2 jobs, and review the outputs by hand.
11. **Schedule it** (systemd timer or cron on the instance, or EventBridge), with an alert on nonzero exit or zero results.
12. **Revisit LinkedIn, Naukri and Indeed coverage**, the extension write-back, and whether a human review step is still needed before the extension submits.
