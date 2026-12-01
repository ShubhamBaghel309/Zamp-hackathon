import logging
import asyncio
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from dotenv import load_dotenv
from fastapi import BackgroundTasks, Cookie, Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from .documents import MAX_BYTES, extract_document, gemini_proposal, inspect_pdf, locate_quote, render_page, verify_document
from .models import BankLetter, RegistryVendor, Submission, TaxRegistration, VendorForm, VerifiedFact
from .policy import evaluate
from .samples import CEDAR, SCENARIOS, VARIATIONS, sample_inputs, sample_pdf
from .storage import configured_storage

load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
app = FastAPI(title="Vendor Review Desk")
app.state.storage = configured_storage()
SESSION = "review_session"
logger = logging.getLogger(__name__)
RUN_TIMEOUT = timedelta(minutes=3)


@app.middleware("http")
async def private_api(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def now():
    return datetime.now(timezone.utc)


def storage():
    return app.state.storage


def model_key():
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")


def extraction_version():
    return f"labels-v2:{os.getenv('GEMINI_MODEL', 'gemini-3.1-flash-lite')}" if model_key() else "labels-v1:local"


def session(review_session: Annotated[str | None, Cookie()] = None):
    if not review_session or len(review_session) != 43:
        raise HTTPException(401, "Start a review session first.")
    return review_session


def get_case(case_id, owner=None, vendor_token=None):
    case = storage().get(str(case_id))
    allowed = case and (case["owner"] == owner or (
        vendor_token and secrets.compare_digest(vendor_token, case["vendor_token"])
    ))
    if not allowed:
        raise HTTPException(404, "Case not found.")
    return case


def interrupted(run):
    return run["state"] == "running" and now() - datetime.fromisoformat(run["events"][-1]["at"]) > RUN_TIMEOUT


def view(case):
    return {key: case[key] for key in ("id", "form", "scenario", "vendor_token")} | {
        "runs": [
            {key: value for key, value in run.items() if key not in ("facts", "request_key")}
            | {"state": "failed" if interrupted(run) else run["state"]}
            for run in case["runs"]
        ],
    }


def event(stage, state):
    return {"stage": stage, "state": state, "at": now().isoformat()}


def add_run(case, documents, request_key, label):
    run = {
        "id": uuid4().hex, "request_key": request_key, "version": len(case["runs"]) + 1,
        "label": label, "documents": documents, "state": "running", "events": [event("intake", "done")],
        "decision": None, "vendor_decision": None, "highlights": [],
        "extraction_version": extraction_version(),
    }
    case["runs"].append(run)
    return run


def save_documents(documents):
    names = {}
    for kind, data in documents.items():
        name = f"{uuid4().hex}.pdf"
        storage().put_file(name, data)
        names[kind] = name
    return names


def run_review(case_id, run_id):
    case = storage().get(case_id)
    run = case["runs"][-1]
    if run["id"] != run_id or run["state"] != "running":
        return

    def commit():
        updated = storage().save(case)
        if updated is None:
            raise RuntimeError("The run was replaced.")
        case["row_version"] = updated["row_version"]

    def mark(stage, state):
        run["events"].append(event(stage, state))
        commit()

    stage = "extract"
    try:
        mark(stage, "running")
        documents = {name: storage().get_file(name) for name in run["documents"].values()}
        facts = {}
        proposals = {}
        key = model_key()
        for kind, name in run["documents"].items():
            cached = next((
                previous["facts"][kind] for previous in reversed(case["runs"][:-1])
                if previous["state"] == "done" and previous["documents"].get(kind) == name
                and previous["extraction_version"] == run["extraction_version"]
            ), None)
            if cached is not None:
                model = TaxRegistration if kind == "tax" else BankLetter
                facts[kind] = model.model_validate(cached)
            else:
                proposals[kind] = gemini_proposal(documents[name], kind, key) if key else None
        mark(stage, "done")
        stage = "verify"
        mark(stage, "running")
        for kind, proposal in proposals.items():
            name = run["documents"][kind]
            facts[kind] = verify_document(documents[name], kind, name, proposal)
        highlights = [
            {"evidence": fact.evidence.model_dump(), "boxes": locate_quote(documents[name], fact.evidence)}
            for kind, name in run["documents"].items()
            for field in type(facts[kind]).model_fields
            if isinstance(fact := getattr(facts[kind], field), VerifiedFact)
        ]
        mark(stage, "done")
        stage = "policy"
        mark(stage, "running")
        submission = Submission(form=case["form"], tax_registration=facts.get("tax"), bank_letter=facts.get("bank"))
        decision = evaluate(submission, (RegistryVendor.model_validate(record) for record in case["registry"]))
        mark(stage, "done")
        stage = "save"
        run.update(
            decision=decision.model_dump(), vendor_decision=decision.for_vendor().model_dump(),
            facts={kind: result.model_dump() for kind, result in facts.items()}, highlights=highlights,
            state="done",
        )
        mark(stage, "done")
    except Exception as exc:
        logger.warning("Review %s stopped at %s (%s)", run_id, stage, type(exc).__name__)
        run.update(state="failed", decision=None, vendor_decision=None, highlights=[])
        if storage().get(case_id)["row_version"] == case["row_version"]:
            mark(stage, "failed")


def new_case(owner, case_id, scenario, form, registry, documents, task):
    existing = storage().get(str(case_id))
    if existing:
        return view(get_case(case_id, owner))
    case = {
        "id": str(case_id), "owner": owner, "row_version": 0, "scenario": scenario,
        "form": form.model_dump(), "registry": [vendor.model_dump() for vendor in registry],
        "vendor_token": secrets.token_urlsafe(32), "runs": [],
    }
    run = add_run(case, save_documents(documents), str(case_id), "Initial submission")
    try:
        storage().create(case)
    except Exception:
        if storage().get(str(case_id)):
            return view(get_case(case_id, owner))
        raise
    task.add_task(run_review, case["id"], run["id"])
    return view(case)


def read_pdf(upload):
    data = upload.file.read(MAX_BYTES + 1)
    try:
        inspect_pdf(data)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return data


@app.get("/api/session")
def initialize(response: Response, review_session: Annotated[str | None, Cookie()] = None):
    if not review_session or len(review_session) != 43:
        response.set_cookie(SESSION, secrets.token_urlsafe(32), httponly=True,
                            secure=os.getenv("COOKIE_SECURE") == "1", samesite="strict", max_age=86_400)
    response.headers["Cache-Control"] = "no-store"
    return {"scenarios": {key: record[0] for key, record in SCENARIOS.items()},
            "mode": "gemini" if model_key() else "local"}


@app.get("/api/cases")
def queue(owner: Annotated[str, Depends(session)]):
    rows = []
    for case in storage().list(owner):
        run = case["runs"][-1]
        decision = run["decision"] or {}
        rows.append({"id": case["id"], "vendor": case["form"]["legal_name"],
                     "state": "failed" if interrupted(run) else run["state"],
                     "status": decision.get("status"), "next_owner": decision.get("next_owner"),
                     "updated": run["events"][-1]["at"]})
    return sorted(rows, key=lambda row: row["updated"], reverse=True)


@app.get("/api/samples/{scenario}/{kind}.png")
def sample_preview(scenario: str, kind: str):
    if scenario not in SCENARIOS or kind not in ("tax", "bank") or (scenario == "missing" and kind == "bank"):
        raise HTTPException(404)
    return Response(render_page(sample_pdf(kind, scenario), 1), media_type="image/png")


@app.post("/api/samples/{scenario}/{case_id}")
def run_sample(scenario: str, case_id: UUID, owner: Annotated[str, Depends(session)], task: BackgroundTasks):
    if scenario not in SCENARIOS:
        raise HTTPException(404, "Sample not found.")
    return new_case(owner, case_id, scenario, *sample_inputs(scenario), task)


@app.post("/api/cases/{case_id}/submit")
def submit(case_id: UUID, task: BackgroundTasks, owner: Annotated[str, Depends(session)],
           legal_name: Annotated[str, Form(min_length=1, max_length=200)],
           gstin: Annotated[str, Form(max_length=40)], account_number: Annotated[str, Form(max_length=40)],
           ifsc: Annotated[str, Form(max_length=40)],
           tax: Annotated[UploadFile | None, File()] = None,
           bank: Annotated[UploadFile | None, File()] = None):
    form = VendorForm(legal_name=legal_name, gstin=gstin, account_number=account_number, ifsc=ifsc)
    documents = {kind: read_pdf(upload) for kind, upload in (("tax", tax), ("bank", bank)) if upload}
    return new_case(owner, case_id, "upload", form, [CEDAR], documents, task)


@app.get("/api/cases/{case_id}")
def case_detail(case_id: UUID, owner: Annotated[str, Depends(session)]):
    return view(get_case(case_id, owner))


@app.get("/api/cases/{case_id}/events")
def case_events(case_id: UUID, request: Request, owner: Annotated[str, Depends(session)]):
    initial = get_case(case_id, owner)

    async def snapshots():
        case = initial
        last_version = None
        while not await request.is_disconnected():
            state = view(case)
            done = state["runs"][-1]["state"] != "running"
            if case["row_version"] != last_version or done:
                yield f"data: {json.dumps(state)}\n\n"
                last_version = case["row_version"]
            if done:
                break
            await asyncio.sleep(0.5)
            case = await run_in_threadpool(get_case, case_id, owner)

    return StreamingResponse(snapshots(), media_type="text/event-stream",
                             headers={"X-Accel-Buffering": "no"})


@app.get("/api/cases/{case_id}/documents/{name}/{page}.png")
def case_page(case_id: UUID, name: str, page: int, owner: Annotated[str, Depends(session)]):
    case = get_case(case_id, owner)
    if not any(name in run["documents"].values() for run in case["runs"]):
        raise HTTPException(404, "Document not found.")
    try:
        content = render_page(storage().get_file(name), page)
    except IndexError as exc:
        raise HTTPException(404, str(exc)) from exc
    return Response(content, media_type="image/png", headers={"Cache-Control": "private, no-store"})


def vendor_view(case):
    run = case["runs"][-1]
    decision = run["vendor_decision"]
    return {"id": case["id"], "vendor": case["form"]["legal_name"],
            "state": "failed" if interrupted(run) else run["state"],
            "decision": decision, "version": run["version"],
            "can_correct": can_correct(run)}


def can_correct(run):
    return run["state"] == "done" and run["decision"]["status"] == "pending" and any(
        finding["owner"] == "vendor" for finding in run["decision"]["findings"]
    )


@app.get("/api/vendor/{case_id}")
def vendor_detail(case_id: UUID, x_vendor_token: Annotated[str, Header()]):
    return vendor_view(get_case(case_id, vendor_token=x_vendor_token))


def next_run(case, request_key, task, label, replacements=None, retry=False):
    if any(run["request_key"] == str(request_key) for run in case["runs"]):
        return case
    previous = case["runs"][-1]
    if previous["state"] == "running":
        if not (retry and interrupted(previous)):
            raise HTTPException(409, "A review is already running.")
        previous["state"] = "failed"
        previous["events"].append(event(previous["events"][-1]["stage"], "failed"))
    if retry and previous["state"] != "failed":
        raise HTTPException(409, "Only a failed or interrupted run can be retried.")
    if len(case["runs"]) >= 20:
        raise HTTPException(409, "This case has reached its run limit. Start a fresh case.")
    documents = {**previous["documents"], **save_documents(replacements or {})}
    run = add_run(case, documents, str(request_key), label)
    updated = storage().save(case)
    if not updated:
        current = storage().get(case["id"])
        if any(run["request_key"] == str(request_key) for run in current["runs"]):
            return current
        raise HTTPException(409, "The case changed. Refresh and try again.")
    task.add_task(run_review, case["id"], run["id"])
    return updated


@app.post("/api/vendor/{case_id}/corrections/{request_key}")
def correct(case_id: UUID, request_key: UUID, task: BackgroundTasks,
            x_vendor_token: Annotated[str, Header()],
            tax: Annotated[UploadFile | None, File()] = None,
            bank: Annotated[UploadFile | None, File()] = None):
    case = get_case(case_id, vendor_token=x_vendor_token)
    if any(run["request_key"] == str(request_key) for run in case["runs"]):
        return vendor_view(case)
    if not can_correct(case["runs"][-1]):
        raise HTTPException(409, "The current decision has no vendor correction request.")
    documents = {kind: read_pdf(upload) for kind, upload in (("tax", tax), ("bank", bank)) if upload}
    if not documents:
        raise HTTPException(422, "Choose a document to replace.")
    return vendor_view(next_run(case, request_key, task, "Vendor correction", documents))


@app.post("/api/cases/{case_id}/variations/{variation}/{request_key}")
def vary(case_id: UUID, variation: str, request_key: UUID, task: BackgroundTasks,
         owner: Annotated[str, Depends(session)]):
    case = get_case(case_id, owner)
    if case["scenario"] != "clean" or variation not in VARIATIONS:
        raise HTTPException(404, "This variation is available on the clean sample.")
    return view(next_run(case, request_key, task, VARIATIONS[variation][0],
                         {"bank": sample_pdf("bank", variation)}))


@app.post("/api/cases/{case_id}/retry/{request_key}")
def retry_case(case_id: UUID, request_key: UUID, task: BackgroundTasks,
               owner: Annotated[str, Depends(session)]):
    return view(next_run(get_case(case_id, owner), request_key, task, "Retry", retry=True))


@app.get("/api/samples/correction.pdf")
def correction_sample():
    return Response(sample_pdf("bank"), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="corrected-bank-letter.pdf"'})


@app.get("/api/evaluation")
def evaluation(owner: Annotated[str, Depends(session)]):
    rows = []
    for scenario, (label, status, next_owner) in SCENARIOS.items():
        form, registry, documents = sample_inputs(scenario)
        actual = {kind: extract_document(data, kind, kind, None) for kind, data in documents.items()}
        expected = {"tax": {"legal_name": form.legal_name, "gstin": form.gstin}}
        if "bank" in documents:
            expected["bank"] = {
                "account_holder": ("Northstar Trading Pvt. Ltd." if scenario == "mismatch"
                                   else "Northstar Packaging Pvt. Ltd."),
                "account_number": form.account_number, "ifsc": form.ifsc,
            }
        fields = []
        for kind, values in expected.items():
            for field, value in values.items():
                fact = getattr(actual[kind], field)
                fields.append({
                    "field": field, "expected": value, "observed": fact.value if isinstance(fact, VerifiedFact) else None,
                    "evidence": bool(isinstance(fact, VerifiedFact) and locate_quote(documents[kind], fact.evidence)),
                })
        decision = evaluate(Submission(form=form, tax_registration=actual.get("tax"),
                                       bank_letter=actual.get("bank")), registry)
        rows.append({"label": label, "expected": [status, next_owner],
                     "observed": [decision.status, decision.next_owner], "fields": fields})
    return {"mode": "local", "rows": rows}


DIST = Path(__file__).resolve().parents[1] / "dist"
if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def frontend():
    if not (DIST / "index.html").exists():
        raise HTTPException(503, "Build the interface with npm run build.")
    return FileResponse(DIST / "index.html")
