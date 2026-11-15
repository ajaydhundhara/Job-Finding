# Handoff: unattended job-application agent on EC2 + Chrome extension

Written 15 November 2026 from a planning chat. It records what was decided, what the audit of the existing job search project found, and what is still open. Read it together with `REUSE_AUDIT.md` in the project root, which has the full audit; only its summary is repeated here.

## Goal

Turn the existing job search project, which Ajay runs by hand through a coding-agent app, into two things:

1. **An unattended agent** that runs on a schedule on AWS EC2 with nobody present. Each run finds new job postings, scores them against the master profile, tailors a resume for each job worth applying to, builds the PDF from LaTeX, uploads it, and records a row per job.
2. **A Chrome extension** that reads those rows and fills the application form for each job, attaching the matching resume.

## Decisions made so far

| Topic | Decision |
|---|---|
| Agent framework | Claude Agent SDK (`claude-agent-sdk` on pip, `@anthropic-ai/claude-agent-sdk` on npm) |
| Hosting | One EC2 instance, agent in a Docker container, a fresh container per run, started by cron or a systemd timer |
| Agent stages | Finder (new postings only), Matcher (score against profile), Tailor (resume per job, PDF) |
| Outputs per job | Company, role, apply link, resume link, match score, status |
| Resume storage | S3, reached through the instance's IAM role |
| Secrets | Anthropic API key in AWS Secrets Manager, never in code or the image |
| Extension to server | HTTPS (or WSS) to a small always-on API service on the same instance, with a token on every request |
| Submitting | The extension fills the form and stops; Ajay presses Submit, at least at first |

Language is not fixed. The existing code is Python, so Python is the natural choice unless there is a reason to switch.

## Target design

**Agent run (daily batch)**
1. Finder pulls postings from the configured sources and drops any already in the tracker.
2. Matcher scores each new posting against the master profile and keeps those above the bar.
3. Tailor rewrites the resume for each kept job, using only what the master profile contains, and compiles the `.tex` to PDF.
4. Custom tools upload the PDF to S3 and write the row to the tracker and the sheet.

**API service (always on)**
- Gives the extension the next job to apply to (apply link, resume link, answers for common form fields).
- Receives the result from the extension and updates the job's status.

**Chrome extension (Manifest V3)**
- Content script reads the form and fills it; background service worker talks to the API.
- Chrome suspends an idle service worker after about 30 seconds, so any open socket needs a ping roughly every 20 seconds and automatic reconnect.
- Stops before the final Submit button.

**Facts about the Agent SDK that shape the design** (from Anthropic's docs, checked 15 November 2026)
- The SDK starts and supervises a `claude` CLI subprocess that owns a shell, a working directory and session files on disk. It needs a real machine or container, not a stateless function.
- It loads skills, `CLAUDE.md` and settings from a `.claude/` folder, the same way Claude Code does.
- It needs outbound HTTPS to `api.anthropic.com`, plus whatever sites the agent reads.

## What the audit found (summary of `REUSE_AUDIT.md`)

- **About 60% is reusable, and it is the plain Python code.** The `jobs` command, employer feed fetching, the SQLite tracker and deduplication can be used as they are. The 36 offline tests pass.
- **Needs changes:** the tailoring rules, the search rules and the LaTeX template.
- **Rewrite or leave out:** the discovery scripts, the bundled Tectonic binary (macOS only, so it will not run in a Linux container), and the interactive skills.
- **Nothing carries over unchanged into the Agent SDK.** There is no `.claude/` folder, `CLAUDE.md`, `.mcp.json` or settings file. Skills are in `.agents/skills/` and guidance is in `AGENTS.md`, which are Codex conventions, and some scripts load Codex's bundled Playwright.
- **Biggest blocker: job listings without a browser.** Most recent shortlists came from scraping LinkedIn's public pages, or from Naukri and Indeed through a browser. From an EC2 address those sites are likely to block or challenge requests, and scraping may break their terms. Separately, the strict rule that a job's original posting date must be verified would reject many listings from the 37 employer feeds.
- **Not built yet:** S3 upload, the sheet writer, a per-job PDF build with automated checks, a rule for which jobs get a tailored resume (today Ajay picks them in chat), scheduling, logging, a Dockerfile, and a way for the extension's results to flow back into the tracker.
- **Repo state:** no commits yet. No credentials were found.
- **Personal data:** contact details, demographics and salary sit in the profile source files and must not go into the Docker image.

## Guardrails agreed in the chat

- **Sources:** prefer employer careers pages and public job feeds. Do not scrape LinkedIn, Indeed or Naukri from the server, and do not use signed-in sessions there.
- **Truthful tailoring:** the Tailor may reorder and reword what is in the master profile. It must not add skills or experience.
- **Human submit:** the extension does not submit applications by itself.
- **Personal data:** keep the profile out of the image; mount or fetch it at run time.

## Open questions (only Ajay can answer)

1. Which app has this project actually been running in: Claude Code or Codex? The file conventions point to Codex.
2. Which file is the real master profile?
3. Which job sources are required? If LinkedIn, Naukri and Indeed are dropped on the server, are the 37 employer feeds enough?
4. Should the posting-date rule be relaxed for employer feeds that do not state a date?
5. What rule decides which jobs get a tailored resume, now that nobody picks them in chat?
6. What are the sheet's columns and status values? Is Google Sheets required, or can the SQLite tracker be the record with the sheet as a view of it?
7. Is this for Ajay alone or for several users? That decides how the extension authenticates.
8. Which application forms should the extension support first (which applicant tracking systems)?

## Next steps, in order

1. Commit the current tree, so every later change can be reviewed and undone.
2. Answer the open questions above.
3. Copy one adapted skill into `.claude/skills/` and confirm a small Agent SDK script loads it on the Mac.
4. Replace the macOS Tectonic binary with a Linux build inside a Dockerfile, and get one PDF built in the container.
5. Make one full run work headless on the Mac: feeds, dedupe, match, tailor, PDF.
6. Add S3 upload and the tracker and sheet writer.
7. Add the API service, then the first version of the extension against one form type.
8. Deploy to EC2 with the timer, logging and secrets in place.

## Related material

- `REUSE_AUDIT.md` in the project root: the full audit.
- Claude project "JOB-Finding", doc `claude/tower-a-openings-oct-2026.md`: a hand-made example of the Finder and Matcher output (roles scored as strong or partial fit, with reasons and gaps).
- Agent SDK overview: https://code.claude.com/docs/en/agent-sdk/overview
- Hosting the Agent SDK: https://code.claude.com/docs/en/agent-sdk/hosting
