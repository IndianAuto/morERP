"""Provider-free text PDF extraction for the MVP finance inbox."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO

from pypdf import PdfReader


class DocumentExtractionError(ValueError):
    pass


def extract_pdf(file_bytes: bytes, filename: str = "document.pdf") -> dict:
    if not file_bytes:
        raise DocumentExtractionError("The uploaded document is empty.")
    if len(file_bytes) > 10 * 1024 * 1024:
        raise DocumentExtractionError("The PDF is larger than the 10 MB limit.")
    try:
        reader = PdfReader(BytesIO(file_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:
        raise DocumentExtractionError("The PDF could not be read.") from exc
    if not text.strip():
        raise DocumentExtractionError(
            "This PDF has no selectable text. Scanned-image OCR is not configured yet."
        )
    return extract_fields(text, filename)


def extract_fields(text: str, filename: str = "document.pdf") -> dict:
    compact = re.sub(r"[ \t]+", " ", text)
    normalized = re.sub(r"\s+", " ", text).strip()
    lower = normalized.lower()
    warnings: list[str] = []
    currency = _currency(text)
    amount = _first_decimal(compact, [
        r"CURRENT BILL\s*[₹$€£]?\s*([\d,]+(?:\.\d{2})?)",
        r"Total amount you owe\s*[₹$€£]?\s*([\d,]+(?:\.\d{2})?)",
        r"(?:amount due|invoice total|total due)\s*[:\-]?\s*[₹$€£]?\s*([\d,]+(?:\.\d{2})?)",
    ])
    if amount is None:
        warnings.append("Invoice total was not found; enter it before saving.")

    statement_date = _date_after(normalized, ["Statement Date", "Invoice Date", "Bill Date"])
    due_date = _date_after(normalized, ["NEW CHARGES DUE BY", "Due Date", "Payment Due"])
    if not statement_date:
        warnings.append("Bill date was not found; review it before saving.")
    if not due_date:
        warnings.append("Due date was not found; review it before saving.")

    account = _match(normalized, r"Account Number\s*:?\s*([A-Z0-9-]{4,})")
    if "fpl.com" in lower or "florida power" in lower:
        vendor = "Florida Power & Light"
    else:
        vendor = re.sub(r"[_-]+", " ", re.sub(r"\.[^.]+$", "", filename)).strip()
    found = sum(bool(value) for value in (vendor, amount, statement_date, due_date, account))
    reference = f"Account {account}" if account else re.sub(r"\.[^.]+$", "", filename)[:128]
    if currency != "INR":
        warnings.append(
            f"Detected {currency}. This MVP workspace currently reports totals in INR; currency conversion is not applied."
        )
    return {
        "vendor_name": vendor,
        "amount": f"{amount:.2f}" if amount is not None else "",
        "reference": reference,
        "bill_date": statement_date,
        "due_date": due_date,
        "currency": currency,
        "confidence": round(found / 5, 2),
        "warnings": warnings,
    }


def _currency(text: str) -> str:
    if "$" in text or re.search(r"\bUSD\b", text, re.I): return "USD"
    if "€" in text or re.search(r"\bEUR\b", text, re.I): return "EUR"
    if "£" in text or re.search(r"\bGBP\b", text, re.I): return "GBP"
    return "INR"


def _first_decimal(text: str, patterns: list[str]) -> Decimal | None:
    for pattern in patterns:
        match = re.search(pattern, text, re.I | re.S)
        if match:
            try: return Decimal(match.group(1).replace(",", ""))
            except InvalidOperation: pass
    return None


def _date_after(text: str, labels: list[str]) -> str:
    month = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    for label in labels:
        date_value = rf"({month}\s+\d{{1,2}},\s+\d{{4}})"
        match = re.search(rf"{re.escape(label)}\s*:?\s*{date_value}", text, re.I)
        if not match:
            match = re.search(rf"{date_value}\s*{re.escape(label)}", text, re.I)
        if match:
            for fmt in ("%b %d, %Y", "%B %d, %Y"):
                try: return datetime.strptime(match.group(1), fmt).date().isoformat()
                except ValueError: continue
    return ""


def _match(text: str, pattern: str) -> str:
    match = re.search(pattern, text, re.I)
    return match.group(1).strip() if match else ""
