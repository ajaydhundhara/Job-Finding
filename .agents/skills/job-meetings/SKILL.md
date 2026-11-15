---
name: job-meetings
description: Arrange job-search networking or interview meetings when the user requests scheduling assistance.
---

# Coordinate a job-search meeting

Read the relevant application or networking record and the actual scheduling conversation. Establish the participants, purpose, duration, explicit time zone, and acceptable time window. Do not infer availability from a blank local tracker.

Use an available calendar connector or browser with authorized calendar access to check conflicts. If calendar access is unavailable, propose candidate times and identify them as unverified. The jobs CLI has no calendar integration.

Prepare the concrete event details: participants, title, start and end with time zone, meeting location or link, and a short agenda. Resolve ambiguous time zones or conflicting participant availability before booking.

Create the event or send invitations only when the user has requested that action and the required tool permissions are satisfied. Do not invent a video meeting URL. Verify the resulting event and attendees.

Record the event ID or URL and time in `.job-finding/networking.md` or the relevant tracker note, using `JOBS_HOME` if configured. Move an application to `interview` only when an interview is actually arranged. Scheduling a networking conversation does not imply an interview.
