---
name: job-grooming
description: Establish a candidate profile and a practical job-search SOP when starting or changing a job hunt.
---

# Establish the job-search context

Run `./jobs context` from the Job-Finding repository; use `./jobs init` if needed. Read `README.md` for the profile schema and commands. This adapts the video's grilling/grooming workflow.

Reuse facts already supplied by the user. Ask short, focused questions about target roles and seniority, location and remote restrictions, resume evidence, work authorization, compensation preferences, excluded employers, and preferred sources. Ask only what changes the next decision; an exhaustive interview is not required.

Save confirmed facts to `.job-finding/profile.json` (or the selected `JOBS_HOME`). Keep unknowns explicit. Resolve the resume path and validate with `./jobs profile`. Never use `examples/profile.json` as the user's identity.

Write the agreed workflow to `.job-finding/SOP.md`: discovery sources, selection rules, daily batch size, application preparation, tracker use, follow-up timing, and any authorized external actions. Salary and authorization are review criteria; the current CLI does not automatically filter them. Record those limitations.

Finish with the agreed criteria and remaining gaps. A request to create an SOP does not authorize submitting applications or contacting people.
