---
name: job-workflow-to-cli
description: Convert a demonstrated job-search workflow into reliable CLI operations after its inputs and outputs are understood.
---

# Convert repeated steps into CLI tools

Read the demonstrated SOP and the existing `jobs --help`, `README.md`, and affected modules. Identify which repeated browser steps have stable inputs, outputs, and documented APIs. Reuse existing commands before adding new ones.

Prefer deterministic code for feed retrieval, normalization, deduplication, state updates, exports, and compact evidence preparation. Keep research judgment and truthful resume tailoring in skills. Retain browser steps for unsupported pages and forms.

For a new adapter, check current official API documentation. Do not assume a public read endpoint permits candidate submission or that a job seeker owns an employer API key. Describe authentication and operational limits explicitly.

Implement the smallest useful command with structured output, bounded requests, clear failures, and tests for the actual contract. Preserve tracker history across refreshes and avoid duplicate external actions. Update the invoking skill and README so subsequent runs use the command.

Compare identical inputs and outputs when measuring efficiency. Token or time savings must come from a measured comparison with a stated method; the video's reported savings do not establish this project's savings.
