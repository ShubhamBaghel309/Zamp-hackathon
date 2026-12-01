import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from onboarding.app import app
from onboarding.documents import Proposal, ProposedFact, verify_document
from onboarding.samples import SAMPLE_FORM, sample_pdf
from onboarding.storage import LocalStorage


class ReviewTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(app.state, "storage", LocalStorage(Path(directory))))
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": "", "COOKIE_SECURE": "0"}))
        self.client = self.enterContext(TestClient(app))
        self.assertEqual(self.client.get("/api/session").status_code, 200)

    def sample(self, scenario):
        case_id = uuid4()
        response = self.client.post(f"/api/samples/{scenario}/{case_id}")
        self.assertEqual(response.status_code, 200, response.text)
        return self.case(case_id)

    def case(self, case_id):
        response = self.client.get(f"/api/cases/{case_id}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_pdf_evaluation_suite_and_rendered_evidence(self):
        response = self.client.get("/api/evaluation")
        self.assertEqual(response.status_code, 200)
        rows = response.json()["rows"]
        self.assertEqual(len(rows), 5)
        for row in rows:
            self.assertEqual(row["expected"], row["observed"], row["label"])
            self.assertTrue(all(item["expected"] == item["observed"] and item["evidence"] for item in row["fields"]))
        case = self.sample("shared")
        run = case["runs"][0]
        self.assertEqual(run["decision"]["next_owner"], "procurement")
        self.assertTrue(all(entry["boxes"] for entry in run["highlights"]))
        page = self.client.get(f"/api/cases/{case['id']}/documents/{run['documents']['bank']}/1.png")
        self.assertEqual(page.headers["content-type"], "image/png")
        events = self.client.get(f"/api/cases/{case['id']}/events")
        self.assertIn("text/event-stream", events.headers["content-type"])
        self.assertIn('"state": "done"', events.text)

    def test_correction_is_private_idempotent_and_persists_history(self):
        case = self.sample("mismatch")
        case_id = case["id"]
        with TestClient(app) as vendor:
            vendor.get("/api/session")
            self.assertEqual(vendor.get(f"/api/cases/{case_id}").status_code, 404)
            self.assertEqual(vendor.get(f"/api/vendor/{case_id}", headers={"X-Vendor-Token": "wrong"}).status_code, 404)
            headers = {"X-Vendor-Token": case["vendor_token"]}
            pending = vendor.get(f"/api/vendor/{case_id}", headers=headers).json()
            self.assertTrue(pending["can_correct"])
            self.assertNotIn("findings", pending["decision"])
            request = f"/api/vendor/{case_id}/corrections/{uuid4()}"
            sample = vendor.get("/api/samples/correction.pdf")
            self.assertEqual(sample.status_code, 200)
            files = {"bank": ("corrected.pdf", sample.content, "application/pdf")}
            self.assertEqual(vendor.post(request, headers=headers, files=files).status_code, 200)
            self.assertEqual(vendor.post(request, headers=headers, files=files).status_code, 200)
        restored = LocalStorage(app.state.storage.root).get(case_id)
        self.assertEqual([run["decision"]["status"] for run in restored["runs"]], ["pending", "approved"])

    def test_upload_and_variations_execute_actual_pdfs(self):
        request = f"/api/cases/{uuid4()}/submit"
        self.assertEqual(self.client.post(request, data=SAMPLE_FORM.model_dump(),
                         files={"bank": ("wrong.pdf", b"not PDF", "application/pdf")}).status_code, 422)
        self.assertEqual(self.client.post(request, data=SAMPLE_FORM.model_dump(), files={
            kind: (f"{kind}.pdf", sample_pdf(kind), "application/pdf") for kind in ("tax", "bank")
        }).status_code, 200)
        self.assertEqual(self.case(request.split("/")[-2])["runs"][0]["decision"]["status"], "approved")
        case = self.sample("clean")
        for variation, expected in (("layout", "approved"), ("shared", "pending")):
            response = self.client.post(f"/api/cases/{case['id']}/variations/{variation}/{uuid4()}")
            self.assertEqual(response.status_code, 200, response.text)
            result = self.case(case["id"])["runs"][-1]
            self.assertEqual(result["decision"]["status"], expected)
        self.assertEqual(result["decision"]["next_owner"], "procurement")

    def test_model_failure_has_no_decision_and_can_retry(self):
        with patch("onboarding.app.model_key", return_value="test-key"), patch(
            "onboarding.app.gemini_proposal", side_effect=TimeoutError,
        ):
            case = self.sample("clean")
        first = case["runs"][0]
        self.assertEqual((first["state"], first["decision"]), ("failed", None))
        response = self.client.post(f"/api/cases/{case['id']}/retry/{uuid4()}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.case(case["id"])["runs"][-1]["decision"]["status"], "approved")

    def test_wrong_model_value_page_or_label_cannot_be_verified(self):
        pdf = sample_pdf("bank")
        data = Proposal(facts=[
            ProposedFact(field="account_holder", value="Meridian Bank", quote="MERIDIAN BANK", page=1),
            ProposedFact(field="ifsc", value=SAMPLE_FORM.ifsc, quote=f"IFSC: {SAMPLE_FORM.ifsc}", page=2),
            ProposedFact(field="account_number", value="999", quote=f"Account number: {SAMPLE_FORM.account_number}", page=1),
        ])
        self.assertEqual(verify_document(pdf, "bank", "bank.pdf", data).model_dump(),
                         {"account_holder": None, "account_number": None, "ifsc": None})
