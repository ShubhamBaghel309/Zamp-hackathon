---
title: Vendor Desk
sdk: docker
app_port: 7860
---

# Vendor Desk

An evidence-based onboarding workflow for the ASA PS-2 case study. Use synthetic submissions and documents throughout the demo.

## Run locally

Use Python 3.11+ and Node.js 22+.

~~~sh
python -m pip install -r requirements.txt
npm ci
npm run build
python -m uvicorn onboarding.app:app --host 127.0.0.1 --port 8000
~~~

Open [Vendor Desk](http://127.0.0.1:8000). For frontend development, run `npm run dev` in another terminal while FastAPI is running.

The default configuration uses SQLite and private files under `.data`. It extracts labeled fields from actual PDFs with PyMuPDF. The app identifies this mode as local extraction. The deterministic policy sets the decision and next owner. A scan without extractable text goes to clarification. The demo checks identifier formats and consistency across sources.

## Connect Gemini and Supabase

1. Copy [the environment example](.env.example) to the ignored local `.env` file. Set `GEMINI_API_KEY`, `SUPABASE_URL`, and `SUPABASE_SECRET_KEY`. A legacy service role key uses `SUPABASE_SERVICE_ROLE_KEY`. Existing process variables take precedence. Restart FastAPI after changing configuration.
2. Run [supabase/setup.sql](supabase/setup.sql) in the project's SQL editor. It sets up the server-only case table and private document bucket.
3. Run `python -m onboarding.check_connections`. It sends only the built-in synthetic packets to Gemini and saves the resulting reviews and source PDFs in the configured Supabase project. It checks extraction, expected decisions, and readback of documents and case history.

Gemini proposes structured facts. Python independently checks the proposed label, exact value, page, and quote. Set `GEMINI_MODEL` to select a model.

## Deploy to a Docker Space

1. Run [supabase/setup.sql](supabase/setup.sql) in your Supabase project's SQL editor. It creates the server-only case table and private document bucket.
2. Create a Hugging Face Docker Space and upload the source files. The Dockerfile builds React and serves the app and API together.
3. Set `GEMINI_API_KEY`, `SUPABASE_URL`, and `SUPABASE_SECRET_KEY` as Space secrets. `GEMINI_MODEL` can be set as a variable. On deployed HTTPS the session cookie is secure by default.
4. Open the Space from a fresh browser. Run the shared-account and clean samples, verify the extraction mode, then upload a synthetic PDF and complete a correction.

Use Supabase for a hosted review that needs to preserve results across container restarts. The default Space filesystem is ephemeral. Keep model and storage keys on the server.

## Demo walkthrough

1. Open the shared-account sample and select **Run review**. Once it reaches procurement review, open the shared-account finding to highlight its source line.
2. Select the clean sample and run it. Open **Try a document variation**, predict a result, and replace the bank letter. Check the before-and-after findings.
3. Select **Different account holder**. Open the vendor view, download the synthetic corrected letter, and upload it there. Return to the review desk to inspect both versions.
4. Open **Case history** for run status and **Quality checks** for observed local sample results.

~~~sh
python -m unittest discover -s tests -v
~~~

See [plan.md](plan.md), [progress.md](progress.md), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
