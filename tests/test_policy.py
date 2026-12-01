import unittest

from onboarding.models import (
    BankLetter,
    Evidence,
    RegistryVendor,
    Submission,
    TaxRegistration,
    UnresolvedFact,
    VendorForm,
    VerifiedFact,
)
from onboarding.policy import evaluate

FORM = VendorForm(
    legal_name="Northstar Packaging Private Limited",
    gstin="06ZZZZZ0000Z1Z0",
    account_number="000012345678",
    ifsc="DEMO0000001",
)
OTHER_VENDOR = RegistryVendor(
    vendor_id="vendor-002",
    legal_name="Cedar Paper Private Limited",
    gstin="06ZZZZZ0001Z1Z0",
    account_number=FORM.account_number,
    ifsc=FORM.ifsc,
)


def fact(document, label, value):
    return VerifiedFact(
        value=value,
        evidence=Evidence(document_id=document, page=1, quote=f"{label}: {value}"),
    )


CLEAN = Submission(
    form=FORM,
    tax_registration=TaxRegistration(
        legal_name=fact("tax-registration", "Legal name", FORM.legal_name),
        gstin=fact("tax-registration", "GSTIN", FORM.gstin),
    ),
    bank_letter=BankLetter(
        account_holder=fact("bank-letter", "Account holder", "Northstar Packaging Pvt. Ltd."),
        account_number=fact("bank-letter", "Account number", FORM.account_number),
        ifsc=fact("bank-letter", "IFSC", FORM.ifsc),
    ),
)
WRONG_HOLDER = CLEAN.model_copy(update={
    "bank_letter": CLEAN.bank_letter.model_copy(update={
        "account_holder": fact("bank-letter", "Account holder", "Northstar Trading Pvt. Ltd."),
    }),
})
DUPLICATE_VENDOR = RegistryVendor(vendor_id="vendor-001", **FORM.model_dump())
MISSING_BANK_LETTER = CLEAN.model_copy(update={"bank_letter": None})


class PolicyTests(unittest.TestCase):
    def test_acceptance_cases(self):
        cases = (
            ("clean", CLEAN, [], "approved", None, "bank.account_holder",
             "The bank account holder agrees with the form."),
            ("wrong holder", WRONG_HOLDER, [], "pending", "vendor", "bank.account_holder",
             "The bank account holder on the form differs from the document."),
            ("shared account", CLEAN, [OTHER_VENDOR], "pending", "procurement", "registry.shared_account",
             "An active vendor record shares the submitted bank account and IFSC."),
            ("duplicate", CLEAN, [DUPLICATE_VENDOR], "rejected", None, "registry.duplicate",
             "An active vendor has the same verified legal name and GSTIN."),
            ("missing letter", MISSING_BANK_LETTER, [], "pending", "vendor", "bank.account_holder",
             "No verifiable bank account holder was found in the required document."),
        )
        for label, submission, registry, status, owner, rule, reason in cases:
            with self.subTest(case=label):
                result = evaluate(Submission.model_validate_json(submission.model_dump_json()), registry)
                finding = next(finding for finding in result.findings if finding.rule_id == rule)
                self.assertEqual((result.status, result.next_owner, finding.reason), (status, owner, reason))

    def test_vendor_view_hides_internal_conflict_but_keeps_correction(self):
        result = evaluate(WRONG_HOLDER, [OTHER_VENDOR])
        self.assertEqual(result.next_owner, "procurement")
        self.assertIn("registry.shared_account", [finding.rule_id for finding in result.findings])
        vendor = result.for_vendor()
        self.assertEqual(vendor.messages[0], "Procurement is reviewing your submission.")
        self.assertEqual(len(vendor.messages), 2)
        for private_value in (OTHER_VENDOR.vendor_id, OTHER_VENDOR.legal_name, FORM.account_number):
            self.assertNotIn(private_value, vendor.model_dump_json())

    def test_registry_requires_matching_account_and_ifsc_and_active_status(self):
        neighbors = [
            OTHER_VENDOR.model_copy(update={"account_number": "000012345679"}),
            OTHER_VENDOR.model_copy(update={"ifsc": "DEMO0000002"}),
            OTHER_VENDOR.model_copy(update={"active": False}),
        ]
        self.assertEqual(evaluate(CLEAN, neighbors).status, "approved")

    def test_matching_gstin_alone_routes_to_procurement(self):
        name_conflict = OTHER_VENDOR.model_copy(update={"gstin": FORM.gstin})
        result = evaluate(CLEAN, [name_conflict])
        self.assertEqual((result.status, result.next_owner), ("pending", "procurement"))
        self.assertIn("registry.identity_conflict", [finding.rule_id for finding in result.findings])

    def test_ambiguous_evidence_routes_to_procurement(self):
        ambiguous_letter = BankLetter(account_holder=UnresolvedFact(issue="ambiguous"))
        result = evaluate(CLEAN.model_copy(update={"bank_letter": ambiguous_letter}), [])
        self.assertEqual((result.status, result.next_owner), ("pending", "procurement"))

    def test_format_checks_and_leading_zeros(self):
        result = evaluate(CLEAN.model_copy(update={"form": VendorForm(
            legal_name=FORM.legal_name, gstin="invalid", ifsc="DEMOO000001",
            account_number=FORM.account_number.lstrip("0"),
        )}), [])
        failed = {finding.rule_id for finding in result.findings if finding.outcome == "needs_action"}
        self.assertEqual(failed, {"tax.gstin", "bank.account_number", "bank.ifsc"})

    def test_registry_order_does_not_change_decision(self):
        second = OTHER_VENDOR.model_copy(update={"vendor_id": "vendor-003"})
        self.assertEqual(evaluate(CLEAN, [second, OTHER_VENDOR]), evaluate(CLEAN, [OTHER_VENDOR, second]))
