# Job Finding

A Python command-line utility and seven reusable agent skills based on [Eric Tech's job-hunt video](https://www.youtube.com/watch?v=SWQNAK-p7xk). See [the video-to-project mapping](docs/video-workflow.md) for what was observed, reconstructed, and implemented.

The CLI retrieves public employer listings, ranks cached jobs, preserves application history, prepares drafting packets, lists follow-ups, and exports a tracker. Skills guide research, tailoring, networking, and scheduling. **The CLI does not run an LLM, submit applications, send messages, or book meetings.**

## Requirements and quick start

Python 3.11 or newer. No external Python dependencies, API keys, or build step are required. Run commands from this directory; the launcher also works by absolute path.

```sh
./jobs --help
./jobs init
./jobs context
```

Edit `.job-finding/profile.json` to add your name, role phrases, locations, skills, and the absolute path to your resume. Alternatively import a JSON profile:

```sh
./jobs profile --file /absolute/path/to/my-profile.json
```

Resume paths in an imported profile resolve relative to that profile file. Private state defaults to `.job-finding/`, ignored by Git. Use `JOBS_HOME` or put `--data-dir PATH` **before** the subcommand for a separate workspace. `init` preserves existing data. Keep private files within the ignored workspace; a custom path is your responsibility.

For SDE2/SDE3, database, AI, and forward-deployed roles with LaTeX resumes, see [profile and LaTeX setup](docs/profile-and-latex.md). Profile imports replace the active profile rather than merging individual fields.

## Isolated offline demo

The files in `examples/` are fictional. Do not use them as your actual identity or job leads.

```sh
./jobs --data-dir /tmp/job-finding-demo init
./jobs --data-dir /tmp/job-finding-demo profile --file examples/profile.json
./jobs --data-dir /tmp/job-finding-demo import examples/jobs.json
./jobs --data-dir /tmp/job-finding-demo search
./jobs --data-dir /tmp/job-finding-demo inspect 1
./jobs --data-dir /tmp/job-finding-demo prepare 1
```

Reimporting a job refreshes its details without resetting its tracker status. Packets and CSV exports refuse to overwrite existing files.

## Connect employer boards

Find the actual board token in the employer's careers URL. The CLI queries the boards you configure; it does not search every employer on the internet.

| Provider | Careers URL shape | Command shape |
| --- | --- | --- |
| Greenhouse | `boards.greenhouse.io/TOKEN` or `job-boards.greenhouse.io/TOKEN` | `./jobs sources add greenhouse TOKEN --company 'Company'` |
| Lever | `jobs.lever.co/TOKEN` | `./jobs sources add lever TOKEN --company 'Company'` |
| Ashby | `jobs.ashbyhq.com/TOKEN` | `./jobs sources add ashby TOKEN --company 'Company'` |

For `jobs.eu.lever.co`, add `--region eu`. Replace `TOKEN` and `Company` with verified values, preserving token capitalization.

```sh
./jobs sources list
./jobs fetch
./jobs search --query engineer --limit 10
./jobs search --remote --location India
./jobs plan --limit 5
./jobs inspect 1
```

`fetch` uses read-only HTTPS GET requests. It reports failed sources and exits with code 1 on any failure while keeping successful results. It never replaces failed feeds with demo data. Lever pagination is supported. Contracts come from official [Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api), and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) documentation.

For unsupported boards or web research, use `./jobs import FILE`. Supply a JSON array: each job requires `title`, `company`, and `url`; optional fields are `location`, `description`, `remote` (boolean or null), `source`, `source_id`, `published_at`, and `updated_at` (strings). See `examples/jobs.json`.

## Matching behavior

- `target_roles`: any case-insensitive whole phrase in the title must match, when configured.
- `locations`: any configured phrase must match the location. Remote does not imply worldwide eligibility.
- `remote_only`: requires a confirmed remote designation; unknown and hybrid roles do not pass.
- `exclude_keywords`: any matched phrase blocks a result.
- `skills`: keyword matches contribute to ranking, not exclusion.

Scoring awards 50 points for a role match, 20 for location, and up to 30 for skill overlap. It is a keyword heuristic, not hiring likelihood. Unconfigured dimensions earn no points. `--include-blocked` shows excluded results with reasons. Salary, seniority, work authorization, funding, and eligibility require agent or human review. Compensation and authorization notes are stored but not automatically enforced.

Search and inspect use cached data and show `last_seen`. Refreshing does not remove missing jobs or prove they are closed. Verify availability on the live employer page before applying. Deduplication uses normalized URLs, retaining identity-bearing query parameters. LinkedIn numeric and slug URLs with the same job ID share an identity. Other cross-site duplicates still need manual review.

## Applications and follow-ups

```sh
./jobs tracker set 1 shortlisted --note 'Relevant backend experience'
./jobs prepare 1
./jobs tracker list --status shortlisted
```

`prepare` creates `.job-finding/packets/1/` with the source resume, job description, structured context, and drafting instructions. It does **not** generate a tailored resume or mark an application submitted. Invoke `job-application` to draft and review the actual materials.

For LaTeX, set `resume_path` to the main `.tex` file. The packet copies that file only; the agent must preserve template dependencies, tailor the `.tex`, and compile and inspect the PDF. Automatic project copying and compilation are not CLI features.

After actual submission, record the evidence and actual date, replacing these sample values:

```sh
./jobs tracker record 1 applied --on 2026-11-02 --channel 'Employer website' --note 'User confirmed successful submission'
./jobs tracker record 1 reply --on 2026-11-04 --note 'Recruiter requested availability'
./jobs tracker record 1 interview_scheduled --on 2026-11-05 --stage 'Technical round' --note 'Invitation confirmed'
./jobs tracker record 1 interview_attended --on 2026-11-05 --stage 'Technical round' --note 'User confirmed completion'
./jobs tracker summary --since 2026-11-01 --until 2026-11-30
./jobs tracker report --output .job-finding/Application_Tracker.html
./jobs followup due --days 7
./jobs followup draft 1
./jobs export --output .job-finding/tracker.csv
```

Completed events cannot be recorded in the future; scheduled interviews can. Other event kinds are `followup` (actually sent), `offer`, `rejected`, and `withdrawn`. Each event requires a confirmation note. Applications and sent follow-ups require an actual date; historical replies, interviews and outcomes can omit `--on` to keep their dates explicitly unconfirmed. For example, record a known historical interview with `tracker record ID interview_attended --note DETAILS`, then `tracker record ID rejected --note DETAILS`. Recording time is stored separately and is never used as a guessed event date. Optional `--reference`, `--channel`, `--stage`, and `--follow-up-on` preserve context. Late entries preserve advanced or closed status. The older `tracker set ... applied --applied-on ... --note ...` command remains supported.

Statuses: `discovered`, `shortlisted`, `prepared`, `applied`, `responded`, `interview`, `offer`, `rejected`, `withdrawn`. `inspect` includes dated activity and historical status changes. A scheduled interview records an invitation, not attendance. All-history interview, attendance and rejection counts include undated historical processes. Unknown application dates remain unconfirmed and are excluded from conversion denominators. Confirmation notes record evidence supplied by the user or observed by the agent; the CLI does not verify submissions independently or monitor the browser.

`tracker summary` counts unique job postings applied to by date, replies, interview conversions, attendance, no response recorded, and due follow-ups. Conversion means a recorded interview invitation or attendance divided by confirmed dated applications, including processes that later end in rejection. Date filters select application cohorts; outcomes reflect current records, not reconstructed historical snapshots. No response recorded does not mean the inbox was checked. Existing duplicate LinkedIn rows keep their history but count once.

`tracker report` refreshes a private, searchable HTML dashboard at the specified path. Regenerate it after recording changes; it does not synchronize itself. To maintain the record through chat, report: “Applied to [company / role or link] on [date] via [channel]”, then share replies, interview rounds and outcomes when they occur. Do not infer applications from opened links or drafted materials. Approximate dates must be clarified before recording a dated submission.

`plan` skips submitted processes and companies with recorded prior interviews. `search` excludes previously handled postings by default; `inspect` shows warnings. `search --include-previous` deliberately includes handled postings for review. Use `plan --include-previous` to review other openings at previously interviewed companies when appropriate; submitted roles remain excluded. Company matching normalizes punctuation and case; aliases and different company names need review. Previous interviews are a review warning rather than a permanent company ban.

Follow-ups default to seven days after the latest application or actually sent follow-up. An explicit date overrides this interval. Replies and closed processes stop application reminders. After sending, use `tracker record ID followup --on YYYY-MM-DD --note DETAILS`; drafting alone changes no dates. Check current correspondence before sending. No background scheduler is installed.

CSV exports the current job/status/application-date snapshot for spreadsheets; use the HTML dashboard or `inspect` for detailed event history. Spreadsheet formula prefixes are escaped. Live spreadsheet synchronization is not implemented.

## Reusable skills

Sources live in `skills/`. Install project-scoped copies:

```sh
./jobs skills list
./jobs skills install
```

Installation writes `.agents/skills/` and refuses to replace a differing existing skill. After editing sources, reconcile installed copies deliberately. [Codex supports repository skills in `.agents/skills`](https://learn.chatgpt.com/docs/build-skills); use the skill picker or `$skill-name` in Codex CLI/IDE prompts. Reload if new skills do not appear.

| Skill | Responsibility |
| --- | --- |
| `job-grooming` | Establish profile, criteria, and SOP |
| `job-search` | Research, fetch, assess, and shortlist |
| `job-application` | Tailor truthful materials and manage authorized applications |
| `job-followup` | Review due applications and prepare follow-ups |
| `job-networking` | Research contacts and draft outreach |
| `job-meetings` | Coordinate availability and requested meetings |
| `job-workflow-to-cli` | Convert proven repeated steps into tested commands |

These reconstruct demonstrated workflows; they are not copies of the creator's private prompts. They require an agent with suitable web, email, LinkedIn, or calendar tools; installation grants no account access. External applications, messages, invitations, and scheduling require user instructions. None were performed while building this project.

## Development

```sh
python3 -m unittest discover -s tests -v
```

Tests run offline with temporary workspaces and provider fixtures, including a complete CLI workflow. No runtime dependency lockfile is needed: the program uses Python's standard library. No formatter or linter is configured. See [AGENTS.md](AGENTS.md) for contributor guidelines.


## Evidence from historical email research

Historical hiring processes can use a Gmail conversation URL as their source; distinct `#all/thread-f:...` fragments retain separate identities. Set `source` to `gmail_history` so these evidence records do not appear as fresh openings in search or plan. Match a verified job posting ID before creating a separate history record; do not guess equivalence from company name alone.

Use `assessment_invited`, `assessment_completed`, `assessment_inferred`, and `interview_inferred` to preserve the distinction between tests, interviews, and inferred completion. These events never imply confirmed interview attendance. `process_note` preserves cancellations, expired links, uncertain outcomes and other context without inventing a rejection or withdrawal. Events that do not include an actual date can omit `--on`; deadlines and email receipt dates are not completion dates. Completed assessments and inferred interview/assessment processes have separate dashboard totals. Save supplied research and its limitations privately, along with source references, and flag uncertain company or requisition matches instead of assigning their outcomes as facts.


## Applied Jobs register and batch feedback

The private Applied Jobs register lives in `.job-finding/applied-jobs/` with source feedback and per-role links. Use `tracker record ID application_batch_reviewed --on YYYY-MM-DD --note DETAILS` when the user confirms handling a batch but cannot identify which roles were submitted, previously applied or closed. This date records the batch report, not an application date. This event preserves the existing status and submission history, excludes the posting from both `search` and `plan` by default, survives listing refreshes and equivalent LinkedIn URLs, and appears in the dashboard without inflating dated application totals or creating follow-ups. Use `--include-previous` deliberately for review. Resolve outcomes individually when the user identifies them; never manufacture successful submissions or arbitrary closed-role assignments from aggregate counts.
