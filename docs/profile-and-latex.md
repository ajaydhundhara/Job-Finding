# Profile and LaTeX resume setup

## What belongs in the profile

Edit `.job-finding/profile.json` or import a complete JSON profile with `./jobs profile --file PATH`. An import replaces the active profile; it does not merge fields. The tracker and job cache remain intact. Validate and view the active profile with `./jobs profile`.

| Field | What to enter |
| --- | --- |
| `name` | Your actual resume name |
| `target_roles` | Title phrases to include; alternatives in this list are ORed |
| `locations` | Accepted city/country phrases; an empty list means no location filter |
| `skills` | Technologies you can support with real experience or projects |
| `exclude_keywords` | Carefully chosen exclusions; these scan the entire posting |
| `remote_only` | `true` requires a remote designation; `false` imposes no work-mode filter |
| `resume_path` | Absolute path to the main LaTeX `.tex` file, not a directory |
| `work_authorization` | Confirmed authorization or sponsorship requirements; manually reviewed |
| `salary_expectations` | Desired range with currency, period, and base/total distinction; manually reviewed |
| `notes` | Experience, level expectations, notice period, portfolio evidence, compiler, and template constraints |

Do not list a desired job's required technologies as your skills unless they are supported by your experience. A desired role is a preference, not a claim of qualification. Years of experience and seniority are currently notes for agent review, not automatic filters.

## Four search tracks

These are useful title aliases, not a guarantee of complete job coverage or company-level equivalence.

| Track | Example title phrases | Resume emphasis when supported by evidence |
| --- | --- | --- |
| SDE2/SDE3 | Software Engineer II/III, Software Development Engineer II/III, SDE 2/3, SDE II/III, Senior Software Engineer | Ownership, backend design, distributed systems, delivery impact; leadership and broader scope where applicable |
| Database | Database Developer, SQL Developer, PL/SQL Developer, Database Engineer | Query performance, schemas, indexing, stored procedures, migrations, reliability |
| AI | AI Engineer, Machine Learning Engineer, ML Engineer, Generative AI Engineer, GenAI Engineer, LLM Engineer, MLOps Engineer, AI Platform Engineer, Applied Scientist | Actual model/application work, evaluation, deployment, reliability, latency, cost, and data pipelines |
| FDE | Forward Deployed Engineer, Forward-Deployed Engineer, Forward Deployed Software Engineer, Forward Deployed AI Engineer | Customer problem discovery, integrations, end-to-end delivery, and production outcomes |

FDE is provisionally interpreted as Forward Deployed Engineer. Confirm if a different meaning is intended. AI research and engineering roles have different requirements; review the actual role rather than treating every AI title as equally suitable.

The CLI uses whole-phrase matching, not semantic expansion. `SDE2` will not match `Software Engineer II` unless both aliases are present. `--query` accepts one literal phrase; it does not parse Boolean expressions. Profile criteria and explicit query/location/remote flags are combined. An empty result can mean an alias mismatch; inspect `./jobs search --include-blocked` and check the listing itself.

Avoid exclusions such as `junior` without considering postings that say “mentor junior engineers.” Remote listings can still restrict country or work authorization. Location variants such as Bengaluru/Bangalore must be listed or reviewed separately. The CLI's `missing_keywords` field means candidate keywords absent from the posting, not evidence that the candidate lacks required skills.

For more focused scoring, save complete per-track JSON profiles under `.job-finding/profiles/` and switch with, for example, `./jobs profile --file .job-finding/profiles/sde.json`. Each should retain the same verified personal facts but select relevant truthful skills and the appropriate LaTeX resume variant. A very broad combined skills list dilutes overlap scores. Profile variants are an optional organization pattern, not a built-in multi-profile command.

## Preserve the LaTeX template

Keep the full project accessible, including the main file, custom classes/styles, included section files, fonts, and images. Set `resume_path` to its main `.tex` file. The current `prepare` command copies that single file as `resume-source.tex`; it does not discover or copy dependencies.

The application skill should create a separate project inside the job packet, preserve the template layout and relative dependencies, tailor evidence to the role, and compile a PDF with the template's existing engine. Never change employment facts or invent metrics. A useful optional layout for a master resume is:

```text
.job-finding/resumes/master/
  main.tex
  resume.cls
  sections/
  assets/
```

Use only the folders and files your actual template needs. There is no requirement to restructure an existing working template. See [Overleaf's multi-file project guide](https://www.overleaf.com/learn/latex/Multi-file_LaTeX_projects).

If `latexmk` and the required TeX distribution are already installed, run from the tailored project's directory:

```sh
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

Use `-xelatex` or `-lualatex` instead of `-pdf` when required by the template. Choose the engine that already builds your master; do not switch just because another is available. References: [latexmk](https://ctan.org/pkg/latexmk) and [Overleaf compiler settings](https://docs.overleaf.com/getting-started/recompiling-your-project/selecting-a-tex-live-version-and-latex-compiler).

At setup review, `latexmk`, `pdflatex`, `xelatex`, and `lualatex` were absent from the current command path. This does not prove no installation exists elsewhere. If you use Overleaf, retain its main-file and compiler settings and compile there, or separately install/configure a local TeX toolchain. No compiler was installed during this explanation.

Before applying, inspect the PDF for overflow and page count, verify selectable text and extracted reading order, and check links. Successful compilation alone does not prove the resume parses well in an application system. Upload the resulting PDF unless the employer asks for a different format.

## First real run

Ask the agent: “Use job-grooming to complete my profile for these four tracks using my LaTeX resume. Leave unsupported facts unknown.” Then use `job-search` to discover real employer boards and assess relevant roles.

From the repository, after configuring sources:

```sh
./jobs fetch
./jobs plan --limit 10
./jobs inspect 1
./jobs prepare 1
```

Replace `1` with an actual returned ID. Ask: “Use job-application for job ID 1. Keep my LaTeX template, tailor supported experience, and produce a reviewed PDF.” The agent performs the writing and document checks; `prepare` only creates drafting inputs.

Use `./jobs tracker set ID applied --note 'Actual confirmation reference'` only after submission is confirmed. `./jobs followup due --days 7` lists due records; `./jobs followup draft ID` prepares text without sending it. Other skills handle authorized outreach or scheduling when the corresponding tools are available.
