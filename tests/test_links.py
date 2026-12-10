from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app

NEW_LINK = {"title": "Wiki", "url": "https://wiki.intern.example/"}


def create_link(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post("/api/v1/links", json={**NEW_LINK, **overrides})
    assert response.status_code == 201, response.text
    link: dict[str, Any] = response.json()
    return link


def test_api_docs_can_be_disabled(settings: Settings) -> None:
    settings.api_docs = False
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/docs").status_code == 404
        assert client.get("/api/openapi.json").status_code == 404


def test_list_is_empty_initially(client: TestClient) -> None:
    response = client.get("/api/v1/links")

    assert response.status_code == 200
    assert response.json() == []


def test_list_is_public(admin_client: TestClient, client: TestClient) -> None:
    create_link(admin_client)
    admin_client.post("/api/v1/auth/logout")

    assert len(client.get("/api/v1/links").json()) == 1


def test_create_link(admin_client: TestClient) -> None:
    link = create_link(admin_client, description="Interne Doku", category="Tools")

    assert link["title"] == "Wiki"
    assert link["url"] == "https://wiki.intern.example/"
    assert link["description"] == "Interne Doku"
    assert link["category"] == "Tools"
    assert link["logo"] is None
    assert link["position"] == 0
    assert link["id"]


def test_new_links_are_appended(admin_client: TestClient) -> None:
    first = create_link(admin_client, title="A")
    second = create_link(admin_client, title="B")

    assert (first["position"], second["position"]) == (0, 1)
    titles = [link["title"] for link in admin_client.get("/api/v1/links").json()]
    assert titles == ["A", "B"]


def test_create_requires_login(client: TestClient) -> None:
    assert client.post("/api/v1/links", json=NEW_LINK).status_code == 401


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
        "ftp://files.example",
        "wiki.intern.example",
        "https://",
    ],
)
def test_create_rejects_non_http_urls(admin_client: TestClient, url: str) -> None:
    response = admin_client.post("/api/v1/links", json={**NEW_LINK, "url": url})

    assert response.status_code == 422


def test_create_rejects_empty_title(admin_client: TestClient) -> None:
    response = admin_client.post("/api/v1/links", json={**NEW_LINK, "title": "   "})

    assert response.status_code == 422


def test_update_link(admin_client: TestClient) -> None:
    link = create_link(admin_client)

    response = admin_client.put(
        f"/api/v1/links/{link['id']}",
        json={"title": "Neues Wiki", "url": "https://wiki2.intern.example", "position": 5},
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["title"] == "Neues Wiki"
    assert updated["position"] == 5
    assert updated["updated_at"] > link["updated_at"]


def test_update_unknown_link_returns_404(admin_client: TestClient) -> None:
    response = admin_client.put("/api/v1/links/does-not-exist", json={**NEW_LINK, "position": 0})

    assert response.status_code == 404


def test_update_requires_login(admin_client: TestClient, client: TestClient) -> None:
    link = create_link(admin_client)
    admin_client.post("/api/v1/auth/logout")

    response = client.put(f"/api/v1/links/{link['id']}", json={**NEW_LINK, "position": 0})

    assert response.status_code == 401


def test_delete_link(admin_client: TestClient) -> None:
    link = create_link(admin_client)

    response = admin_client.delete(f"/api/v1/links/{link['id']}")

    assert response.status_code == 204
    assert admin_client.get("/api/v1/links").json() == []


def test_delete_unknown_link_returns_404(admin_client: TestClient) -> None:
    assert admin_client.delete("/api/v1/links/does-not-exist").status_code == 404


def test_delete_requires_login(admin_client: TestClient, client: TestClient) -> None:
    link = create_link(admin_client)
    admin_client.post("/api/v1/auth/logout")

    assert client.delete(f"/api/v1/links/{link['id']}").status_code == 401


def test_links_are_stored_in_json_file(admin_client: TestClient, settings: Settings) -> None:
    create_link(admin_client)

    assert settings.links_file.exists()
    assert "wiki.intern.example" in settings.links_file.read_text(encoding="utf-8")


def test_corrupt_links_file_is_not_overwritten(
    admin_client: TestClient, settings: Settings
) -> None:
    settings.links_file.write_text("{ not json", encoding="utf-8")

    assert admin_client.get("/api/v1/links").status_code == 500
    assert admin_client.post("/api/v1/links", json=NEW_LINK).status_code == 500
    assert settings.links_file.read_text(encoding="utf-8") == "{ not json"
