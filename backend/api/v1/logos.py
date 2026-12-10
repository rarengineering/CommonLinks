from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from backend.api.deps import LogoStorageDep

router = APIRouter(prefix="/logos", tags=["logos"])

MEDIA_TYPES = {".png": "image/png", ".svg": "image/svg+xml"}

# Even if a malicious SVG slipped through validation, opening it directly in the
# browser must not run scripts or load anything.
LOGO_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
    "X-Content-Type-Options": "nosniff",
    # The frontend appends ?v=<updated_at>, so a new upload gets a new URL.
    "Cache-Control": "public, max-age=86400",
}


@router.get("/{filename}")
def get_logo(filename: str, logos: LogoStorageDep) -> FileResponse:
    path = logos.path_for(filename)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Logo nicht gefunden")
    return FileResponse(path, media_type=MEDIA_TYPES[path.suffix], headers=LOGO_HEADERS)
