import pytest


@pytest.mark.django_db
def test_health_check_is_public_and_lightweight(client):
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
