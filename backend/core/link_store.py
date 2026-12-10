"""Stores links in a single JSON file.

Writes are atomic (temp file + rename) and serialized with a lock. The lock only
works within one process, so the backend must run with a single uvicorn worker.
"""

import os
import tempfile
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from models.link import Link, LinkCreate, LinkUpdate

_links_adapter = TypeAdapter(list[Link])


class LinkNotFoundError(Exception):
    def __init__(self, link_id: str) -> None:
        super().__init__(f"Link {link_id} not found")
        self.link_id = link_id


class LinkStoreError(Exception):
    """The links file exists but cannot be read. It is never overwritten in that case."""


class LinkStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()

    def get_all(self) -> list[Link]:
        return sorted(self._read(), key=lambda link: (link.position, link.title.lower()))

    def get(self, link_id: str) -> Link:
        for link in self._read():
            if link.id == link_id:
                return link
        raise LinkNotFoundError(link_id)

    def create(self, data: LinkCreate) -> Link:
        with self._lock:
            links = self._read()
            next_position = max((link.position for link in links), default=-1) + 1
            link = Link(
                **data.model_dump(),
                id=str(uuid.uuid4()),
                position=next_position,
                updated_at=_utc_now(),
            )
            links.append(link)
            self._write(links)
            return link

    def update(self, link_id: str, data: LinkUpdate) -> Link:
        with self._lock:
            links = self._read()
            index = _index_of(links, link_id)
            updated = links[index].model_copy(
                update={**data.model_dump(), "updated_at": _utc_now()}
            )
            links[index] = updated
            self._write(links)
            return updated

    def set_logo(self, link_id: str, logo: str | None) -> Link:
        with self._lock:
            links = self._read()
            index = _index_of(links, link_id)
            updated = links[index].model_copy(update={"logo": logo, "updated_at": _utc_now()})
            links[index] = updated
            self._write(links)
            return updated

    def delete(self, link_id: str) -> Link:
        with self._lock:
            links = self._read()
            removed = links.pop(_index_of(links, link_id))
            self._write(links)
            return removed

    def _read(self) -> list[Link]:
        if not self._path.exists():
            return []
        try:
            return _links_adapter.validate_json(self._path.read_bytes())
        except ValidationError as error:
            raise LinkStoreError(f"{self._path} is invalid: {error}") from error

    def _write(self, links: list[Link]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        content = _links_adapter.dump_json(links, indent=2)

        # Write to a temp file in the same directory, then atomically replace the
        # original. A crash mid-write therefore never leaves a half-written file.
        fd, temp_name = tempfile.mkstemp(dir=self._path.parent, prefix=".links-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as temp_file:
                temp_file.write(content)
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_name, self._path)
        except BaseException:
            Path(temp_name).unlink(missing_ok=True)
            raise


def _index_of(links: list[Link], link_id: str) -> int:
    for index, link in enumerate(links):
        if link.id == link_id:
            return index
    raise LinkNotFoundError(link_id)


def _utc_now() -> datetime:
    return datetime.now(UTC)
