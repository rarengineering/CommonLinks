import logging

from fastapi import APIRouter, HTTPException, UploadFile, status

from backend.api.deps import AdminDep, LinkStoreDep, LogoStorageDep
from backend.core.logo_storage import (
    MAX_LOGO_BYTES,
    LogoTooLargeError,
    UnsafeSvgError,
    UnsupportedLogoTypeError,
)
from models.link import Link, LinkCreate, LinkUpdate

router = APIRouter(prefix="/links", tags=["links"])
audit_log = logging.getLogger("commonlinks.audit")


@router.get("")
def list_links(store: LinkStoreDep) -> list[Link]:
    return store.get_all()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_link(data: LinkCreate, admin: AdminDep, store: LinkStoreDep) -> Link:
    link = store.create(data)
    audit_log.info("link.create user=%r id=%s url=%r", admin.username, link.id, link.url)
    return link


@router.put("/{link_id}")
def update_link(link_id: str, data: LinkUpdate, admin: AdminDep, store: LinkStoreDep) -> Link:
    link = store.update(link_id, data)
    audit_log.info("link.update user=%r id=%s url=%r", admin.username, link.id, link.url)
    return link


@router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_link(link_id: str, admin: AdminDep, store: LinkStoreDep, logos: LogoStorageDep) -> None:
    link = store.delete(link_id)
    logos.delete(link.id)
    audit_log.info("link.delete user=%r id=%s url=%r", admin.username, link.id, link.url)


@router.post("/{link_id}/logo")
def upload_logo(
    link_id: str, file: UploadFile, admin: AdminDep, store: LinkStoreDep, logos: LogoStorageDep
) -> Link:
    store.get(link_id)  # 404 before reading the upload

    # Read one byte more than allowed to detect oversized files without reading them fully.
    content = file.file.read(MAX_LOGO_BYTES + 1)
    try:
        filename = logos.save(link_id, content)
    except LogoTooLargeError as error:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(error)) from error
    except UnsupportedLogoTypeError as error:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, str(error)) from error
    except UnsafeSvgError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error

    link = store.set_logo(link_id, filename)
    audit_log.info("link.logo.upload user=%r id=%s file=%s", admin.username, link_id, filename)
    return link


@router.delete("/{link_id}/logo")
def delete_logo(link_id: str, admin: AdminDep, store: LinkStoreDep, logos: LogoStorageDep) -> Link:
    store.get(link_id)
    logos.delete(link_id)
    link = store.set_logo(link_id, None)
    audit_log.info("link.logo.delete user=%r id=%s", admin.username, link_id)
    return link
