import pytest


@pytest.mark.django_db
def test_health_check_is_public_and_lightweight(client):
    response = client.get("/healthz", HTTP_HOST="100.127.1.238")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.django_db
def test_unknown_host_is_still_rejected_outside_health_check(client):
    response = client.get("/api/", HTTP_HOST="100.127.1.238")

    assert response.status_code == 400
