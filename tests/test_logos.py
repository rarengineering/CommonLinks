from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.logo_storage import MAX_LOGO_BYTES, PNG_SIGNATURE

# Smallest valid-looking PNG: signature plus some bytes. The server only checks the signature.
PNG_BYTES = PNG_SIGNATURE + b"\x00" * 64
SAFE_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
    b' viewBox="0 0 10 10"><defs><circle id="c" r="4"/></defs>'
    b'<use xlink:href="#c" x="5" y="5" fill="teal"/></svg>'
)


@pytest.fixture
def link(admin_client: TestClient) -> dict[str, Any]:
    response = admin_client.post(
        "/api/v1/links", json={"title": "Wiki", "url": "https://wiki.intern.example"}
    )
    result: dict[str, Any] = response.json()
    return result


def upload(client: TestClient, link_id: str, content: bytes, filename: str = "logo.png") -> Any:
    return client.post(
        f"/api/v1/links/{link_id}/logo",
        files={"file": (filename, content, "application/octet-stream")},
    )


def test_upload_png(admin_client: TestClient, link: dict[str, Any], settings: Settings) -> None:
    response = upload(admin_client, link["id"], PNG_BYTES)

    assert response.status_code == 200
    assert response.json()["logo"] == f"{link['id']}.png"
    assert (settings.logos_dir / f"{link['id']}.png").read_bytes() == PNG_BYTES


def test_upload_safe_svg(admin_client: TestClient, link: dict[str, Any]) -> None:
    response = upload(admin_client, link["id"], SAFE_SVG, "logo.svg")

    assert response.status_code == 200
    assert response.json()["logo"] == f"{link['id']}.svg"


def test_type_is_detected_by_content_not_filename(
    admin_client: TestClient, link: dict[str, Any]
) -> None:
    response = upload(admin_client, link["id"], PNG_BYTES, "logo.svg")

    assert response.json()["logo"] == f"{link['id']}.png"


def test_new_upload_replaces_old_logo(
    admin_client: TestClient, link: dict[str, Any], settings: Settings
) -> None:
    upload(admin_client, link["id"], PNG_BYTES)
    upload(admin_client, link["id"], SAFE_SVG, "logo.svg")

    assert not (settings.logos_dir / f"{link['id']}.png").exists()
    assert (settings.logos_dir / f"{link['id']}.svg").exists()


@pytest.mark.parametrize(
    "svg",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><rect onClick="alert(1)"/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><foreignObject><p>x</p></foreignObject></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        b'<a href="javascript:alert(1)"><text>x</text></a></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
        b'<image xlink:href="https://evil.example/track.png"/></svg>',
    ],
)
def test_unsafe_svg_is_rejected(admin_client: TestClient, link: dict[str, Any], svg: bytes) -> None:
    response = upload(admin_client, link["id"], svg, "logo.svg")

    assert response.status_code == 422


def test_svg_with_entities_is_rejected(admin_client: TestClient, link: dict[str, Any]) -> None:
    billion_laughs = (
        b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "aaaa">]>'
        b'<svg xmlns="http://www.w3.org/2000/svg"><text>&a;</text></svg>'
    )

    response = upload(admin_client, link["id"], billion_laughs, "logo.svg")

    assert response.status_code == 415


@pytest.mark.parametrize(
    "content",
    [b"GIF89a....", b"<html><body>no svg</body></html>", b"plain text"],
)
def test_other_file_types_are_rejected(
    admin_client: TestClient, link: dict[str, Any], content: bytes
) -> None:
    assert upload(admin_client, link["id"], content).status_code == 415


def test_too_large_logo_is_rejected(admin_client: TestClient, link: dict[str, Any]) -> None:
    too_large = PNG_SIGNATURE + b"\x00" * MAX_LOGO_BYTES

    assert upload(admin_client, link["id"], too_large).status_code == 413


def test_upload_requires_login(admin_client: TestClient, link: dict[str, Any]) -> None:
    admin_client.post("/api/v1/auth/logout")

    assert upload(admin_client, link["id"], PNG_BYTES).status_code == 401


def test_upload_for_unknown_link_returns_404(admin_client: TestClient) -> None:
    unknown_id = "00000000-0000-4000-8000-000000000000"

    assert upload(admin_client, unknown_id, PNG_BYTES).status_code == 404


def test_get_logo_sends_security_headers(admin_client: TestClient, link: dict[str, Any]) -> None:
    upload(admin_client, link["id"], SAFE_SVG, "logo.svg")

    response = admin_client.get(f"/api/v1/logos/{link['id']}.svg")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in response.headers["content-security-policy"]


@pytest.mark.parametrize("filename", ["..%2F..%2Fcommonlinks.db", "links.json", "x.png"])
def test_get_logo_rejects_unknown_names(client: TestClient, filename: str) -> None:
    assert client.get(f"/api/v1/logos/{filename}").status_code == 404


def test_delete_logo(admin_client: TestClient, link: dict[str, Any], settings: Settings) -> None:
    upload(admin_client, link["id"], PNG_BYTES)

    response = admin_client.delete(f"/api/v1/links/{link['id']}/logo")

    assert response.status_code == 200
    assert response.json()["logo"] is None
    assert not (settings.logos_dir / f"{link['id']}.png").exists()


def test_deleting_link_deletes_logo(
    admin_client: TestClient, link: dict[str, Any], settings: Settings
) -> None:
    upload(admin_client, link["id"], PNG_BYTES)

    admin_client.delete(f"/api/v1/links/{link['id']}")

    assert not (settings.logos_dir / f"{link['id']}.png").exists()
