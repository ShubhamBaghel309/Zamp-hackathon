import fitz

from .models import RegistryVendor, VendorForm

SAMPLE_FORM = VendorForm(
    legal_name="Northstar Packaging Private Limited",
    gstin="06ZZZZZ0000Z1Z0",
    account_number="000012345678",
    ifsc="DEMO0000001",
)
CEDAR = RegistryVendor(
    vendor_id="V-204",
    legal_name="Cedar Paper Private Limited",
    gstin="06ZZZZZ0001Z1Z0",
    account_number="000012349204",
    ifsc=SAMPLE_FORM.ifsc,
)
NORTHSTAR = RegistryVendor(vendor_id="V-117", **SAMPLE_FORM.model_dump())
SCENARIOS = {
    "clean": ("Clean submission", "approved", None),
    "shared": ("Shared bank account", "pending", "procurement"),
    "mismatch": ("Different account holder", "pending", "vendor"),
    "duplicate": ("Already active vendor", "rejected", None),
    "missing": ("Missing bank letter", "pending", "vendor"),
}
VARIATIONS = {
    "layout": ("Same details, different layout", "approved", None),
    "shared": SCENARIOS["shared"],
}


def sample_pdf(kind: str, scenario: str = "clean") -> bytes:
    bank = kind == "bank"
    title = "Bank account confirmation" if bank else "GST registration extract"
    issuer = "Meridian Bank" if bank else "Vendor registration record"
    account = CEDAR.account_number if scenario == "shared" else SAMPLE_FORM.account_number
    holder = ("Northstar Trading Pvt. Ltd." if scenario == "mismatch"
              else "Northstar Packaging Pvt. Ltd.")
    fields = [
        f"Account holder: {holder}", f"Account number: {account}", f"IFSC: {SAMPLE_FORM.ifsc}"
    ] if bank else [f"Legal name: {SAMPLE_FORM.legal_name}", f"GSTIN: {SAMPLE_FORM.gstin}"]
    if bank and scenario == "layout":
        fields = [f"Branch routing code: {SAMPLE_FORM.ifsc}",
                  f"Beneficiary account number: {account}", f"Beneficiary name: {holder}"]

    ink = (0.13, 0.16, 0.15)
    green = (0.13, 0.28, 0.23)
    muted = (0.31, 0.37, 0.33)
    with fitz.open() as pdf:
        page = pdf.new_page(width=540, height=605)
        page.draw_rect(fitz.Rect(0, 0, 540, 8), color=green, fill=green)
        page.insert_text((42, 53), issuer.upper(), fontsize=9, color=green, fontname="hebo")
        page.insert_text((42, 100), title, fontsize=28, color=ink, fontname="tibo")
        page.insert_text((42, 126), "18 November 2026  /  Reference DEMO–116".replace("–", "-"),
                         fontsize=10, color=muted)
        page.draw_line((42, 149), (498, 149), color=(0.8, 0.83, 0.8), width=0.6)
        page.insert_text((42, 183), "To the procurement team," if bank else "Registered supplier details",
                         fontsize=12, color=ink, fontname="hebo")
        intro = ("The details below identify the account designated by the supplier for settlement."
                 if bank else "This example records the company name and its GST registration reference.")
        page.insert_textbox(fitz.Rect(42, 202, 490, 242), intro, fontsize=11, color=muted)
        page.draw_rect(fitz.Rect(42, 251, 498, 370), color=(0.9, 0.92, 0.9),
                       fill=(0.96, 0.97, 0.95), width=0.6)
        for i, field in enumerate(fields):
            page.insert_text((56, 281 + i * 28), field, fontsize=12, color=ink)
        page.insert_text((42, 422), "Vendor onboarding documentation", fontsize=11, color=ink)
        page.insert_text((42, 447), "Prepared for the procurement review desk.", fontsize=10, color=muted)
        page.draw_line((42, 546), (498, 546), color=(0.8, 0.83, 0.8), width=0.6)
        page.insert_text((42, 565), "SYNTHETIC SAMPLE / FOR DEMONSTRATION", fontsize=8, color=muted)
        return pdf.tobytes(deflate=True)


def sample_inputs(scenario: str):
    form = SAMPLE_FORM
    if scenario == "shared":
        form = form.model_copy(update={"account_number": CEDAR.account_number})
    registry = [CEDAR, NORTHSTAR] if scenario == "duplicate" else [CEDAR]
    documents = {"tax": sample_pdf("tax")}
    if scenario != "missing":
        documents["bank"] = sample_pdf("bank", scenario)
    return form, registry, documents
