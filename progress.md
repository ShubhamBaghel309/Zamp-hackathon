# Vendor onboarding — progress

## Current status

Part 1, Steps 1–4 and both Part 2 features run locally. The cloned workspace passed all 15 automated tests and a clean production build. All five acceptance cases passed over HTTP, repeated submissions returned one run per case, and both versions of a corrected case survived a local server restart. All five synthetic cases also passed the live Gemini and Supabase check after schema setup. The public deployment remains pending.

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

- Part 1, Step 5 — Deploy the Docker app and repeat the acceptance runs from a separate browser session on the public URL. Supabase provisioning and the live provider check are complete.
- Hosted verification — Render Free is the approved deployment target. The container build, public acceptance runs, and persistence across a hosted restart remain pending.
- Candidate milestones — Coordinator notification, final recording, and submission have no confirmed completion in this workspace.

## Next iteration

Deploy `codex/render-deploy` as a Render Free Docker web service, configure its provider secrets, and follow the public acceptance and recording steps in `README.md`.

## Iteration log

| Date | Work completed | Verification and handoff |
| --- | --- | --- |
| 2026-11-30 | Saved the full plan, added the repository instruction, and initialized this tracker. | Documentation milestone only. The first implementation task is the offline Python policy engine. |
| 2026-11-30 | Recommended GPT-6.2 Sol at Medium effort and Standard speed for implementation, with GPT-6.2 Astra at High for difficult cross-component debugging or final review. | Checked OpenAI's Codex model guidance and credit rates. Implementation still begins with the five acceptance fixtures. |
| 2026-11-30 | Implemented the offline India demo policy and synthetic acceptance fixtures. | All seven test methods passed, including the five acceptance scenarios. Sample PDFs, UI, and live services remain pending. |
| 2026-11-30 | Built and verified the local app, corrections, document variations, evaluation panel, and hosted configuration. | Vite production build and 12 tests passed. Browser confirmed document evidence, a rerun with changed decision, case restoration, and the evaluation counts. The public deployment and live provider checks require hosted credentials. |
| 2026-11-30 | Prepared Gemini and Supabase setup and a credential-safe live verification command. | All 15 tests passed, including a Gemini SDK request against a mocked response and Supabase credential header checks. Live connections await local credentials. |
| 2026-12-01 | Published the source, tests, and documentation to the [GitHub repository](https://github.com/ShubhamBaghel309/Zamp-hackathon). | Verified the initial commit on remote `main`. Credentials and runtime files were excluded. Live provider verification and deployment are pending. |
| 2026-12-01 | Cloned the repository into the current workspace, verified the local release, and expanded the hosted acceptance and recording checklist. | All 15 tests and the production build passed. The npm registry TLS handshake failed, so the locked packages were installed via the Yarn registry without changing the lockfile. All five scenarios passed over HTTP with repeat submission. Vendor correction reached approval and both versions survived a server restart. The live check stopped for missing credentials and Hugging Face reported no active login. |
| 2026-12-01 | Moved the supplied provider settings from the tracked template into the ignored `.env` and restored the template. Attempted live verification. | Supabase returned `PGRST205` for the table and `NoSuchBucket` for the bucket. Computer Use stopped because it could not verify the Windows browser URL, so the schema was not applied. Gemini verification and deployment remain pending. |
| 2026-12-01 | Applied the Supabase schema through the dashboard and corrected the Gemini request to send the Pydantic model as JSON Schema. | The initial Gemini request failed with HTTP 400 because the legacy schema field rejected `additional_properties`. After the fix, all 15 tests and all five live cases passed, with 22 verified source fields and successful PDF and case history readback. Deployment awaits Hugging Face sign-in. |
| 2026-12-01 | Checked the signed-in Hugging Face dashboard and opened the new Space form. | The dashboard marked Docker as paid and disabled it for the account. No Space was created. Public deployment needs a Docker-enabled account or an approved alternative host. |
| 2026-12-01 | Confirmed the deployment target remains the Hugging Face Docker Space specified in `plan.md`. | Hugging Face documents that creating a Docker Space requires PRO on a personal account or Team or Enterprise on an organization. Deployment remains blocked until an eligible account or organization is available. |
| 2026-12-01 | Switched the deployment target to Render Free with user approval. | Verified that Render supports Docker builds from GitHub and documented the service configuration and public acceptance checks. |
