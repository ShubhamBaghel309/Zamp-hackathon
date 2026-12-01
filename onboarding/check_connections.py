"""Run synthetic onboarding cases against the configured provider accounts."""

import secrets
from uuid import uuid4

import httpx
from fastapi import BackgroundTasks

from .app import model_key, new_case, run_review, storage
from .samples import SCENARIOS, sample_inputs
from .storage import SupabaseStorage


def main():
    provider = storage()
    if not isinstance(provider, SupabaseStorage) or not model_key():
        print("Set GEMINI_API_KEY, SUPABASE_URL, and SUPABASE_SECRET_KEY before running the live check.")
        return 2

    owner = secrets.token_urlsafe(32)
    saved = []
    try:
        if provider.list(owner):
            print("Expected a fresh test session.")
            return 1
        bucket = provider.client.get("/storage/v1/bucket/review-documents")
        bucket.raise_for_status()
        if bucket.json().get("public") is not False:
            print("Set review-documents to private before running the live check.")
            return 1
        print("Supabase case table and private bucket are reachable.", flush=True)

        for scenario, (label, expected_status, expected_owner) in SCENARIOS.items():
            form, registry, documents = sample_inputs(scenario)
            case_id = str(uuid4())
            created = new_case(owner, case_id, scenario, form, registry, documents, BackgroundTasks())
            run_review(case_id, created["runs"][-1]["id"])
            result = provider.get(case_id)["runs"][-1]
            decision = result["decision"] or {}
            if (decision.get("status"), decision.get("next_owner")) != (expected_status, expected_owner):
                print(f"{label}: expected {expected_status}/{expected_owner}, "
                      f"observed {result['state']} {decision.get('status')}/{decision.get('next_owner')}.")
                return 1
            expected_count = 2 + (3 if "bank" in documents else 0)
            if len(result["highlights"]) != expected_count or not all(
                entry["boxes"] for entry in result["highlights"]
            ):
                print(f"{label}: some expected fields lack verified source locations.")
                return 1
            for kind, name in result["documents"].items():
                if provider.get_file(name) != documents[kind]:
                    print(f"{label}: stored PDF readback differs from the synthetic input.")
                    return 1
            saved.append(case_id)
            print(f"{label}: {expected_status}, {expected_count} verified source fields.", flush=True)

        if {case["id"] for case in provider.list(owner)} != set(saved):
            print("The persisted case history is incomplete.")
            return 1
    except httpx.HTTPStatusError as exc:
        print(f"Supabase returned HTTP {exc.response.status_code}. Check the server key and setup.sql.")
        return 1
    except httpx.RequestError as exc:
        print(f"Supabase could not be reached ({type(exc).__name__}).")
        return 1
    print("Gemini and Supabase verified on all five synthetic cases.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
