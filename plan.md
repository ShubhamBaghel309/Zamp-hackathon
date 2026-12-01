# Vendor onboarding — ASA case study plan

Build a vendor review desk for Zamp's PS-2 case study. A reviewer opens one URL, runs a realistic submission, watches the checks execute, and can trace each decision to a document passage or vendor-registry record. The vendor receives a clear status and, whenever action is needed, an explanation of what happens next.

## Scope and deliverables

- Target a one-day build within the guide's one-week assignment window. On Day 1 of the assignment, the candidate communicates the PS-2 choice to the coordinator. On Day 7, the candidate submits a runnable link and a screen recording of five minutes or less. These are candidate milestones. Track their completion when confirmed.
- Support domestic Indian vendors with a vendor form, a GST registration document, and a bank letter. Use synthetic records and realistic PDFs. Check the shape of GSTIN and IFSC and compare account numbers as digit strings that preserve leading zeros. The demo uses format and consistency checks. [GSTIN structure](https://gstcouncil.gov.in/node/3879) · [IFSC format](https://www.rbi.org.in/scripts/FS_FAQs.aspx?Id=60&fn=9)
- Deliver a procurement review desk, vendor correction view, live stage view, and dashboard showing run history, status, and outputs. Prepare the successful path and four edge cases for a possible live interview.
- Gemini proposes facts from documents. Python verifies evidence and applies a versioned policy. Humans resolve ambiguity. Approval describes the checks performed on the submitted evidence. External authentication of a tax registration or bank account would require its own integration.

## Technical and visual choices

| Area | Decision |
| --- | --- |
| Backend | Python, FastAPI, and Pydantic for the API, typed facts, policy, findings, and run events. |
| Document AI | Gemini for extraction, PyMuPDF for page text and word positions. Preserve the original document, the proposed value, and its evidence. |
| Frontend | React and Vite. Reuse the navigation, filters, and table from [Sat Naing's Shadcn Admin](https://github.com/satnaing/shadcn-admin). Retain the [MIT notice](https://github.com/satnaing/shadcn-admin/blob/main/LICENSE) with reused code. Build the evidence and correction screens for this workflow. |
| Persistence | Supabase Postgres for cases, the synthetic registry, versions, events, and decisions. Private Supabase Storage for documents. |
| Deployment | One Hugging Face Docker Space serving the React build and FastAPI API. Keep credentials server-side and completed runs in Supabase. |
| Design | Draw on [Zamp's](https://www.zamp.ai/) restrained typography and generous whitespace. Use a warm ivory workspace (#F7F6F2), white documents, ink text (#20231F), muted green approvals (#286549), and dark amber findings (#855612). Pair color with text. Use Instrument Sans for the interface and IBM Plex Mono for identifiers and timestamps. |

## Part 1 — Complete the core workflow

Work through each step independently. Use the preceding step's verified outputs as fixtures. Check access to Gemini, Supabase, and Hugging Face within the first hour while the core engine can still be developed offline.

### 1. Define acceptance cases and build the Python decision engine

1. Define the form fields, legal-name normalization, identifier formats, and demo registry. Store identifiers as strings and preserve leading zeros. Require an exact account-and-routing match for the cross-vendor bank check.
2. Create fictional packets and write down expected fields, evidence locations, findings, status, and next owner before running the model.
3. Define typed records for submissions, document facts, registry facts, findings, and decisions. Each finding carries a rule ID, compared values, evidence references, reason, next owner, and appropriate vendor-facing message.
4. Implement explicit rules for required evidence, document consistency, bank-account reuse, and an existing active vendor identity. Limit automatic name normalization to documented punctuation, spacing, case, and suffix equivalents. Similar names alone cannot establish a match.
5. Evaluate all applicable rules. Only independently verified matching identity and tax ID can close a fresh onboarding as a duplicate. Conflicting or ambiguous identity goes to review. Preserve every finding and consolidate correction requests.
6. Test each policy branch with fixed inputs. Include simultaneous findings, near-identical names, one-digit identifier differences, and repeated runs against the same registry snapshot and policy.

| Acceptance case | Expected result and next action |
| --- | --- |
| Complete evidence with an allowed legal-suffix abbreviation | **Approved.** Show both original names and the normalization applied. |
| Account holder differs from the registered vendor | **Pending vendor correction.** Ask for bank proof in the registered entity's name. A valid replacement can clear the case. |
| Documents agree, but a different active vendor uses the same account and routing identifier | **Pending procurement review.** Show the matched records internally. Tell the vendor the submission is under review. |
| Fresh application exactly matches an active vendor's verified tax ID and identity | **Rejected as duplicate onboarding** under demo policy. Show procurement the existing record and explain the outcome to the submitter. A network retry returns the original run. |
| Missing, unreadable, or ambiguous critical evidence | **Pending clarification.** Request the exact missing evidence or route ambiguity to procurement. A provider outage produces a retryable technical failure. |

**Done when** one local command verifies status, findings, and owner for these cases without a UI, model call, or database.

### 2. Build the review and correction interfaces

1. Adapt the reusable task table into a queue with vendor, status, next owner, and last checked. Feed it saved Step 1 results while the backend integrations are built.
2. Open the sample Northstar Packaging case with the document visible and a single **Run review** action. Keep the queue one click away.
3. Give the document approximately 60% of desktop width. In the adjacent pane, show run stages, decision, next owner, and findings. Selecting a verified finding opens its page and highlights its source. Registry conflicts show both references and masked identifiers.
4. Design a separate vendor view for status, requested corrections, and replacement uploads. Keep sensitive internal findings inside the procurement view and enforce the same boundary at the API.
5. Cover ready, processing, completed, awaiting correction, and retryable failure. Check keyboard operation, readable status labels, laptop layout, and the recording viewport.

**Done when** a reviewer can answer what happened, which evidence explains it, and who acts next using fixture data. The vendor can find the requested correction unaided.

### 3. Extract document facts and verify evidence

1. Index text and word locations by page with PyMuPDF. Give each document version a stable reference.
2. Request a narrow Gemini response for each field with its proposed value, field label, page, and supporting passage. Allow missing and ambiguous results. Treat text in uploaded documents as untrusted data. Exclude policy and final status from the model's response schema.
3. Validate the schema, page, quote, value, and label context in Python. Confirm the account holder is the named beneficiary, for example. A bank name elsewhere on the same page cannot satisfy that check.
4. Send unsupported critical fields to review. Preserve ambiguity where an identifier contains an uncertain digit or multiple account holders are plausible. For a scan with no independently locatable critical evidence, surface the specific unresolved field.
5. Apply a bounded retry and timeout for transient extraction failures. Reuse verified extraction for the same case and document version. Distinguish provider errors from problems with vendor evidence.
6. Evaluate extracted values and evidence against the labeled samples, including misleading field labels and instruction-like text. Keep extraction metrics separate from rule outcomes.

**Done when** every critical fact used for an automatic decision has inspectable evidence and difficult samples yield either the expected fact or an explicit unresolved finding.

### 4. Connect storage, live execution, and corrections

1. Store cases, submission versions, files, runs, findings, and timestamped events. Keep the policy version, extraction version, and registry evidence used for each decision.
2. Run intake, extraction, evidence verification, policy checks, and outcome persistence through FastAPI. Stream stage changes as work occurs. Rebuild the view from persisted events on refresh.
3. Use an idempotency key for submission retries. Save the final decision and its findings atomically. Mark interrupted work visibly and allow safe retry.
4. Give the vendor a scoped correction link. Link a replacement upload to the earlier version, rerun validation against the current registry, and preserve both results. Show the changed field and the resolved or remaining issues.
5. Isolate each reviewer's demo session and seed it with the same synthetic registry. Scope file access and signed links to the case. Verify the vendor API response omits internal findings.
6. Test refresh during a run, double-submit, correction, stale links or unauthorized case access, and a second independent demo session.

**Done when** a user completes submission, correction, and approval end to end. Both decisions survive refresh, and another demo session has independent data.

### 5. Deploy and verify the public submission

1. Serve the React build and FastAPI from the same Docker Space. Configure secrets on the server. Confirm the deployed application can reach the database, storage, and model provider.
2. From a fresh browser, run the happy path and all four edge cases. Use a fresh PDF as well as the sample button. Check that restarting the app preserves completed runs.
3. Exercise a technical failure and retry. Confirm the UI recovers without recording an erroneous vendor rejection or a duplicate run.
4. Record actual results for extraction, evidence verification, decisions, and next-owner display. Trace any failure to its layer and rerun the affected acceptance case after fixing it.
5. Rehearse the video. Open with a successful run, show at least one live edge case, click through to evidence, explain the next owner, and finish with run history. Prepare the other cases for the live interview.

**Done when** a fresh visitor can open the public link, submit or select an input, see real stages and a reasoned result, and complete the correction flow. Verify the video link and five-minute limit before submission.

## Part 2 — Features that distinguish the submission

### 1. Let the reviewer challenge a decision

1. Add **Try a variation** to a completed sample case. Supply two replacement bank letters and allow the reviewer to predict the result before running one.
2. For the first variation, change layout, field order, and wording while preserving the facts. The expected outcome stays approved.
3. For the second, change the account to one shared with a different active vendor. The expected outcome becomes pending procurement review.
4. Run the actual pipeline on the replacement. Show the before-and-after evidence, the changed field, the rule outcome, and the next owner.

**Done when** both variations run from the deployed UI and a reviewer can explain why one outcome stayed the same and the other changed.

### 2. Show how well the system works

1. Add a compact **Quality checks** view backed by the labeled packets and observed test runs. Identify the sample count and evaluated version.
2. Report separate counts for field extraction, verified support on the claimed page, and correct decision plus next owner. Include expected abstentions.
3. Make a failed or unresolved case inspectable. Show expected and observed values and the evidence so the reviewer can see the failure mode.

**Done when** every displayed count can be reproduced from recorded evaluation results. A simple table is enough if time is tight.

## One-day priorities

Budget approximately six hours for the core workflow, one hour for the document variations, and one hour for evaluation presentation and rehearsal. Treat these as planning estimates. Prioritize the runnable public workflow, evidence view, and vendor correction loop. Add Part 2 once Part 1 passes its acceptance checks. Keep current execution status in [progress.md](progress.md).
