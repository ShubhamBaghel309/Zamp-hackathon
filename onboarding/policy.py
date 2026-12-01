import re
from collections.abc import Callable, Iterable

from .models import Decision, DocumentFact, Finding, RegistryVendor, Submission, UnresolvedFact, VerifiedFact

POLICY_VERSION = "india-demo-v1"
GSTIN = re.compile(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]")
IFSC = re.compile(r"[A-Z]{4}0[A-Z0-9]{6}")
ACCOUNT = re.compile(r"[0-9]+")
PRIVATE_SUFFIX = re.compile(r"\s+(?:pvt\.?|private)\s+(?:ltd\.?|limited)$")


def legal_name(value: str) -> str:
    value = " ".join(value.lower().split())
    return PRIVATE_SUFFIX.sub(" private limited", value)


def code(value: str) -> str:
    value = value.strip()
    return value.upper() if value.isascii() else value


def account(value: str) -> str:
    return value.strip()


def compare(
    rule_id: str,
    label: str,
    form_value: str,
    fact: DocumentFact,
    normalize: Callable[[str], str],
    pattern: re.Pattern[str] | None = None,
) -> Finding:
    if isinstance(fact, UnresolvedFact) and fact.issue == "ambiguous":
        return Finding(
            rule_id=rule_id,
            outcome="needs_action",
            owner="procurement",
            reason=f"The document has ambiguous evidence for the {label}.",
        )
    if not isinstance(fact, VerifiedFact):
        reason = f"No verifiable {label} was found in the required document."
        fact = None
    elif not normalize(form_value) or (
        pattern and not all(pattern.fullmatch(normalize(value)) for value in (form_value, fact.value))
    ):
        reason = f"The {label} is missing from the form or has an invalid format."
    elif normalize(form_value) != normalize(fact.value):
        reason = f"The {label} on the form differs from the document."
    else:
        return Finding(
            rule_id=rule_id,
            outcome="passed",
            reason=f"The {label} agrees with the form.",
            compared_values={"form": form_value, "document": fact.value},
            evidence=(fact.evidence,),
        )
    return Finding(
        rule_id=rule_id,
        outcome="needs_action",
        owner="vendor",
        reason=reason,
        vendor_message=f"{reason} Provide matching, readable evidence for the {label}.",
        compared_values={"form": form_value, **({"document": fact.value} if fact else {})},
        evidence=(fact.evidence,) if fact else (),
    )


def evaluate(submission: Submission, registry: Iterable[RegistryVendor]) -> Decision:
    """Evaluate a new application against the supplied registry snapshot."""
    form = submission.form
    tax = submission.tax_registration
    bank = submission.bank_letter
    findings = [
        compare("tax.legal_name", "registered legal name", form.legal_name,
                tax.legal_name if tax else None, legal_name),
        compare("tax.gstin", "GSTIN", form.gstin, tax.gstin if tax else None, code, GSTIN),
        compare("bank.account_holder", "bank account holder", form.legal_name,
                bank.account_holder if bank else None, legal_name),
        compare("bank.account_number", "bank account number", form.account_number,
                bank.account_number if bank else None, account, ACCOUNT),
        compare("bank.ifsc", "IFSC", form.ifsc, bank.ifsc if bank else None, code, IFSC),
    ]
    passed = {finding.rule_id for finding in findings if finding.outcome == "passed"}
    active = sorted((vendor for vendor in registry if vendor.active), key=lambda vendor: vendor.vendor_id)
    tax_matches = []
    if "tax.gstin" in passed:
        tax_matches = [vendor for vendor in active if code(vendor.gstin) == code(form.gstin)]
    duplicate_vendor = None
    if tax_matches:
        duplicate = (
            len(tax_matches) == 1
            and "tax.legal_name" in passed
            and legal_name(tax_matches[0].legal_name) == legal_name(form.legal_name)
        )
        if duplicate:
            duplicate_vendor = tax_matches[0]
        findings.append(Finding(
            rule_id="registry.duplicate" if duplicate else "registry.identity_conflict",
            outcome="duplicate" if duplicate else "needs_action",
            reason=("An active vendor has the same verified legal name and GSTIN." if duplicate
                    else "The verified GSTIN links to an active record requiring identity review."),
            owner=None if duplicate else "procurement",
            evidence=tuple(
                fact.evidence for fact in (tax.gstin, tax.legal_name) if isinstance(fact, VerifiedFact)
            ),
            registry_vendor_ids=tuple(vendor.vendor_id for vendor in tax_matches),
        ))
    # Check what the bank letter actually identifies even if it differs from the form.
    # A mismatch still requires correction, and a registry conflict requires procurement.
    if (bank and isinstance(bank.account_number, VerifiedFact)
            and isinstance(bank.ifsc, VerifiedFact)
            and ACCOUNT.fullmatch(account(bank.account_number.value))
            and IFSC.fullmatch(code(bank.ifsc.value))):
        bank_account = account(bank.account_number.value)
        bank_ifsc = code(bank.ifsc.value)
        bank_matches = [
            vendor for vendor in active
            if account(vendor.account_number) == bank_account
            and code(vendor.ifsc) == bank_ifsc
            and vendor != duplicate_vendor
        ]
        if bank_matches:
            findings.append(Finding(
                rule_id="registry.shared_account",
                outcome="needs_action",
                reason="An active vendor record shares the submitted bank account and IFSC.",
                owner="procurement",
                compared_values={"account_ending": "…" + bank_account[-4:]},
                evidence=(bank.account_number.evidence, bank.ifsc.evidence),
                registry_vendor_ids=tuple(vendor.vendor_id for vendor in bank_matches),
            ))
    if any(finding.outcome == "duplicate" for finding in findings):
        status, owner = "rejected", None
    elif any(finding.owner == "procurement" for finding in findings):
        status, owner = "pending", "procurement"
    elif any(finding.owner == "vendor" for finding in findings):
        status, owner = "pending", "vendor"
    else:
        status, owner = "approved", None
    return Decision(policy_version=POLICY_VERSION, status=status, next_owner=owner, findings=tuple(findings))
