# Vendor onboarding — progress

## Current status

Part 1, Steps 1–4 run locally. A React review desk can submit or select a synthetic case, view real run events and document evidence, and send a replacement PDF through the vendor correction view. Both Part 2 features run locally. Step 5 has deployment configuration and local verification. The public deployment is pending.

## Completed

- Selected PS-2, vendor onboarding, and defined the AI extraction and deterministic policy boundary.
- Selected the Python/FastAPI and React/Vite stack, storage and deployment approach, reusable frontend components, and visual direction.
- Documented both parts of the plan and established the recurring progress-update instruction in [AGENTS.md](AGENTS.md).
- Implemented typed inputs, explainable findings, and a vendor-safe decision view. Passed all five acceptance scenarios and six additional policy checks with `python -m unittest discover -s tests -v`.
- Built the React review desk, case history, PDF evidence highlights, and vendor correction view. Adapted the Shadcn Admin table container and retained its MIT notice.
- Generated synthetic GST registration and bank-letter PDFs. Added Gemini structured extraction and deterministic checks for source page, label, quote, and value. Local runs use PyMuPDF's PDF text layer without a provider key.
- Added SQLite and local private files for local runs, plus Supabase persistence and private file storage configuration for hosting. Implemented version history, safe retries, and live run events.
- Added both document variations and the quality panel. The local evaluation found 22 of 22 expected fields, located 22 of 22 supporting passages, and matched the decision and next owner in 5 of 5 synthetic cases.
- Verified 12 automated tests and the Vite production build. In the browser, ran clean and shared-account cases, clicked a finding to highlight the source, ran the changed-account variation, refreshed the saved case, and checked the displayed evaluation.
- Added the Docker Space build, Supabase SQL, and local startup and demo instructions in [README.md](README.md).
- Enabled ignored local `.env` configuration and added support for current Supabase secret keys alongside legacy service-role keys. Added a live check that runs all five synthetic cases through Gemini and Supabase.

## Remaining

- Part 1, Step 5 — Provision Supabase, deploy the Docker Space, and repeat the acceptance runs from a separate browser session on the public URL.
- Hosted verification — Gemini and Supabase credentials are still absent. The local provider request and configuration tests pass. The live five-case check awaits credentials and the Supabase schema. Hugging Face access and the Docker image build remain pending.
- Candidate milestones — Coordinator notification, final recording, and submission have no confirmed completion in this workspace.

## Next iteration

Confirm the project schema and run the five-case live verification once Gemini and Supabase credentials are available. Hugging Face deployment follows when access is provided.

## Iteration log

| Date | Work completed | Verification and handoff |
| --- | --- | --- |
| 2026-11-30 | Saved the full plan, added the repository instruction, and initialized this tracker. | Documentation milestone only. The first implementation task is the offline Python policy engine. |
| 2026-11-30 | Recommended GPT-6.2 Sol at Medium effort and Standard speed for implementation, with GPT-6.2 Astra at High for difficult cross-component debugging or final review. | Checked OpenAI's Codex model guidance and credit rates. Implementation still begins with the five acceptance fixtures. |
| 2026-11-30 | Implemented the offline India demo policy and synthetic acceptance fixtures. | All seven test methods passed, including the five acceptance scenarios. Sample PDFs, UI, and live services remain pending. |
| 2026-11-30 | Built and verified the local app, corrections, document variations, evaluation panel, and hosted configuration. | Vite production build and 12 tests passed. Browser confirmed document evidence, a rerun with changed decision, case restoration, and the evaluation counts. The public deployment and live provider checks require hosted credentials. |
| 2026-11-30 | Prepared Gemini and Supabase setup and a credential-safe live verification command. | All 15 tests passed, including a Gemini SDK request against a mocked response and Supabase credential header checks. Live connections await local credentials. |
| 2026-12-01 | Published the source, tests, and documentation to the [GitHub repository](https://github.com/ShubhamBaghel309/Zamp-hackathon). | Verified the initial commit on remote `main`. Credentials and runtime files were excluded. Live provider verification and deployment are pending. |
