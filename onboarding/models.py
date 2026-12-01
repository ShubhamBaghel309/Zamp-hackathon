from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Status = Literal["approved", "pending", "rejected"]
Owner = Literal["vendor", "procurement"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class VendorForm(Record):
    legal_name: str = ""
    gstin: str = ""
    account_number: str = ""
    ifsc: str = ""


class Evidence(Record):
    document_id: NonEmpty
    page: Annotated[int, Field(ge=1)]
    quote: NonEmpty


class VerifiedFact(Record):
    """Created by the evidence verifier before invoking the policy."""

    value: NonEmpty
    evidence: Evidence


class UnresolvedFact(Record):
    issue: Literal["ambiguous", "unreadable"]


DocumentFact = VerifiedFact | UnresolvedFact | None


class TaxRegistration(Record):
    legal_name: DocumentFact = None
    gstin: DocumentFact = None


class BankLetter(Record):
    account_holder: DocumentFact = None
    account_number: DocumentFact = None
    ifsc: DocumentFact = None


class Submission(Record):
    form: VendorForm
    tax_registration: TaxRegistration | None = None
    bank_letter: BankLetter | None = None


class RegistryVendor(Record):
    vendor_id: NonEmpty
    legal_name: NonEmpty
    gstin: NonEmpty
    account_number: NonEmpty
    ifsc: NonEmpty
    active: bool = True


class Finding(Record):
    rule_id: str
    outcome: Literal["passed", "needs_action", "duplicate"]
    reason: str
    owner: Owner | None = None
    vendor_message: str | None = None
    compared_values: dict[str, str] = Field(default_factory=dict)
    evidence: tuple[Evidence, ...] = ()
    registry_vendor_ids: tuple[str, ...] = ()


class VendorDecision(Record):
    status: Status
    next_owner: Owner | None
    messages: tuple[str, ...]


class Decision(Record):
    policy_version: str
    status: Status
    next_owner: Owner | None
    findings: tuple[Finding, ...]

    def for_vendor(self) -> VendorDecision:
        if self.status == "approved":
            messages = ("Your submission passed the onboarding checks.",)
        elif self.status == "rejected":
            messages = ("This business already has an active vendor record.",)
        else:
            messages = tuple(dict.fromkeys(
                finding.vendor_message for finding in self.findings if finding.vendor_message
            ))
            if self.next_owner == "procurement":
                messages = ("Procurement is reviewing your submission.", *messages)
        return VendorDecision(status=self.status, next_owner=self.next_owner, messages=messages)
