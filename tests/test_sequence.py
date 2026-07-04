"""Pytest skeleton for the DocumentSequence generator (ERP_venu.md rule #5).

A few core guarantees are asserted now; the concurrency guarantee (the reason
select_for_update() exists) is stubbed as an xfail/TODO because it needs a
backend with real row locking (PostgreSQL) rather than the SQLite test DB.
"""

import pytest

from approvals.models import DocumentSequence, DocumentType

pytestmark = pytest.mark.django_db

FY = 2026


def alloc(vertical, doc_type=DocumentType.EXPENSE, fiscal_year=FY):
    return DocumentSequence.next_number(
        vertical=vertical, document_type=doc_type, fiscal_year=fiscal_year
    )


def test_first_number_is_one_and_formatted(vertical):
    number = alloc(vertical)
    assert number == f"{vertical.code}-EXP-{FY}-00001"


def test_numbers_increment_sequentially(vertical):
    first = alloc(vertical)
    second = alloc(vertical)
    third = alloc(vertical)
    assert [first, second, third] == [
        f"{vertical.code}-EXP-{FY}-00001",
        f"{vertical.code}-EXP-{FY}-00002",
        f"{vertical.code}-EXP-{FY}-00003",
    ]


def test_sequences_are_scoped_by_vertical(vertical, other_vertical):
    alloc(vertical)
    alloc(vertical)
    # A different vertical starts its own counter at 1.
    assert alloc(other_vertical) == f"{other_vertical.code}-EXP-{FY}-00001"


def test_sequences_are_scoped_by_document_type(vertical):
    alloc(vertical, DocumentType.EXPENSE)
    assert alloc(vertical, DocumentType.BILL) == f"{vertical.code}-BILL-{FY}-00001"


def test_sequences_are_scoped_by_fiscal_year(vertical):
    alloc(vertical, fiscal_year=2025)
    assert alloc(vertical, fiscal_year=2026) == f"{vertical.code}-EXP-2026-00001"


def test_scope_row_is_reused_not_duplicated(vertical):
    alloc(vertical)
    alloc(vertical)
    assert (
        DocumentSequence.global_objects.filter(
            vertical=vertical, document_type=DocumentType.EXPENSE, fiscal_year=FY
        ).count()
        == 1
    )


@pytest.mark.django_db(transaction=True)
def test_concurrent_allocation_never_collides(vertical):
    """Concurrent allocations must all be unique (proves select_for_update).

    Requires a backend with real row locking; skipped on SQLite (no SELECT ...
    FOR UPDATE), so this runs meaningfully only against PostgreSQL.
    """
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connection

    if connection.vendor != "postgresql":
        pytest.skip("requires PostgreSQL row locking")

    def worker(_):
        try:
            return alloc(vertical)
        finally:
            connection.close()

    n = 25
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(worker, range(n)))

    assert len(set(results)) == n  # no duplicates
