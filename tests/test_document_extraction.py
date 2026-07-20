from decimal import Decimal

from accounting.document_extraction import extract_fields


def test_extracts_fpl_bill_fields():
    result = extract_fields(
        """
        CURRENT BILL
        $256.20 TOTAL AMOUNT YOU OWE
        Apr 6, 2026 NEW CHARGES DUE BY
        FPL.com Electric Bill Statement
        Statement Date: Mar 16, 2026
        Account Number: 92527-53034
        """,
        "FPL Bill.pdf",
    )

    assert result["vendor_name"] == "Florida Power & Light"
    assert Decimal(result["amount"]) == Decimal("256.20")
    assert result["reference"] == "Account 92527-53034"
    assert result["bill_date"] == "2026-03-16"
    assert result["due_date"] == "2026-04-06"
    assert result["currency"] == "USD"
    assert result["confidence"] == 1


def test_missing_fields_are_explicit():
    result = extract_fields("Invoice from Example Vendor", "Example.pdf")
    assert result["amount"] == ""
    assert result["bill_date"] == ""
    assert result["due_date"] == ""
    assert len(result["warnings"]) == 3
