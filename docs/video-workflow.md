# From the video to this project

## What was reviewed

Source: Eric Tech, [GPT-6 Astra Automated My Entire Job Hunt](https://www.youtube.com/watch?v=SWQNAK-p7xk), published September 11, 2026. This analysis uses the full auto-generated transcript and expanded video description, not the creator's source repository. Auto-captions contain errors, including “COI” for CLI.

The [Computer Use Playbook](https://free.erictech.ca/computer-use-playbook?src=yt-astra-computer-use) requires name and email for delivery. No signup was submitted. Its landing page calls the interview workflow a “grilling skill”; the transcript calls it “grooming.” Our `job-grooming` recreates that function. Exact original skill files and a complete original skill inventory were not available.

## Demonstrated approach

1. **Build context, 3:18–5:55.** Create a project, initialize repository guidance, interview the user about goals and workflow decisions, and write the agreed SOP to Markdown.
2. **Run the SOP, 5:56–6:40.** Test against actual job sources and a tracker. The creator also changes direction to recently funded YC companies.
3. **Package reusable skills, 6:41–7:40.** Turn the tested process into a job-search skill for fresh sessions, including job-specific resumes and tracker updates.
4. **Introduce CLI operations, 9:08–12:35.** Use structured commands for context, listings, inspection, and tracker planning; retain computer use for unsupported pages and forms.

The opening demonstrates follow-ups, LinkedIn networking, and calendar booking without teaching each implementation in detail. The transcript explicitly names the interview/grooming and job-search skills. Additional names below are our decomposition of demonstrated capabilities, not claimed original names.

## Implementation mapping

| Capability | Skill | CLI support | Tool-dependent work |
| --- | --- | --- | --- |
| Profile and SOP | `job-grooming` | `init`, `profile`, `context` | Agent interview and SOP writing |
| Discovery | `job-search` | `sources`, `fetch`, `import`, `search`, `plan`, `inspect` | Find new companies; check funding, eligibility, and unsupported sites |
| Applications | `job-application` | `prepare`, `tracker` | Agent writes tailored documents; authorized browser submission |
| Follow-ups | `job-followup` | `followup due`, `followup draft`, `tracker` | Inbox checks, authorized sending, requested scheduling |
| Networking | `job-networking` | Profile and job context | Contact research and authorized outreach |
| Meetings | `job-meetings` | Application context and notes | Calendar availability and booking |
| Optimization | `job-workflow-to-cli` | Existing commands and tests | Extend adapters for demonstrated needs |
| Google Sheets | Across skills | `export` | CSV import; live sync is a future integration |

## Architecture and limits

An agent reads the relevant `SKILL.md`, profile, and SOP, calls deterministic CLI operations, and uses connected tools where needed. The CLI is a standard-library Python program with SQLite persistence and JSON configuration. Ordinary retrieval and tracker updates need no model call.

Public employer feeds need a known board token. Broad discovery, YC funding research, and LinkedIn access are separate research steps. Greenhouse and Lever submission APIs require employer-side credentials, not simply an applicant account. Use the actual application page as a job seeker. See [Greenhouse authentication](https://docs.greenhouse.io/job-board.html#authentication) and the [Lever Postings API](https://github.com/lever/postings-api).

Skills are reusable instructions, not standalone integrations. Email, calendar, and browser tools must be available and authorized. The CLI has no send or submit command; local preparation and recording work without external integrations.

The video reports roughly 22% fewer tokens for reading job details in its comparison. This project has not measured token savings and makes no percentage claim. A useful benchmark would compare the same roles and extracted fields using browser reading versus compact CLI output, counting failures and omitted information.

## Personalization and extension

Start with `job-grooming` and the user's actual resume. Save target roles, location constraints, exclusions, authorization notes, compensation expectations, and preferred employer sources. Exercise one shortlist and one reviewed application packet before expanding. Update the SOP when an observed edge case changes a decision.

Each skill needs a precise trigger, relevant context, preferred commands, decision rules, and observable outputs. Add code for repeated deterministic work. Use the [official skill format](https://learn.chatgpt.com/docs/build-skills). Add live Sheets, email, and calendar integrations as needed, and verify external operations from their actual results.
