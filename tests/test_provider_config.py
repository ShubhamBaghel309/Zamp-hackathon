import json
import os
import unittest
from unittest.mock import patch

import httpx
from google import genai

from onboarding.documents import gemini_proposal, verify_document
from onboarding.samples import SAMPLE_FORM, sample_pdf
from onboarding.storage import SupabaseStorage, configured_storage


class GeminiRequestTests(unittest.TestCase):
    def test_sdk_sends_pdf_and_schema_and_reads_grounded_field(self):
        data = sample_pdf("tax")
        real_client = genai.Client

        def fake_response(request):
            self.assertTrue(request.url.path.endswith(":generateContent"))
            body = json.loads(request.content)
            self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
            schema = body["generationConfig"]["responseJsonSchema"]
            self.assertFalse(schema["$defs"]["ProposedFact"]["additionalProperties"])
            self.assertIn("gstin: gstin, gst registration number", body["contents"][0]["parts"][0]["text"])
            attachment = body["contents"][0]["parts"][1]["inlineData"]
            self.assertEqual(attachment.get("mimeType", attachment.get("mime_type")), "application/pdf")
            result = {"facts": [{
                "field": "gstin", "value": SAMPLE_FORM.gstin, "page": 1, "quote": f"GSTIN: {SAMPLE_FORM.gstin}",
            }]}
            return httpx.Response(200, json={
                "candidates": [{"content": {"parts": [{"text": json.dumps(result)}], "role": "model"}}],
            })

        with httpx.Client(transport=httpx.MockTransport(fake_response)) as client:
            def build_client(*, api_key, http_options):
                http_options.httpx_client = client
                return real_client(api_key=api_key, http_options=http_options)

            with patch.object(genai, "Client", side_effect=build_client):
                result = gemini_proposal(data, "tax", "synthetic-key")
        fact = verify_document(data, "tax", "sample.pdf", result).gstin
        self.assertEqual(fact.value, SAMPLE_FORM.gstin)


class SupabaseConfigurationTests(unittest.TestCase):
    def test_modern_and_legacy_credentials_set_expected_headers(self):
        for key, bearer in (("sb_secret_test", None), ("legacy-test", "Bearer legacy-test")):
            with self.subTest(key_kind="modern" if bearer is None else "legacy"):
                with SupabaseStorage("https://test.invalid", key).client as client:
                    request = client.build_request("GET", "/rest/v1/review_cases")
                    self.assertEqual(request.headers["apikey"], key)
                    self.assertEqual(request.headers.get("Authorization"), bearer)

    def test_config_prefers_modern_key_and_rejects_insecure_url(self):
        with patch.dict(os.environ, {
            "SUPABASE_URL": "https://test.invalid",
            "SUPABASE_SECRET_KEY": "sb_secret_test",
            "SUPABASE_SERVICE_ROLE_KEY": "unused-legacy",
        }):
            with configured_storage().client as client:
                self.assertEqual(client.headers["apikey"], "sb_secret_test")
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            SupabaseStorage("http://test.invalid", "sb_secret_test")
