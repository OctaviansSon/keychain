from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from ..services.ratelimit import limit
from ..services.storage import find_file, read_upload, save_image, save_receipt, thumbnail

router = APIRouter(prefix="/uploads", tags=["uploads"])
CACHE = {"Cache-Control": "public, max-age=86400, immutable"}


@router.post("", dependencies=[Depends(limit("uploads", 30, 60))])
async def upload_photo(file: UploadFile = File(...)):
    return save_image(await read_upload(file))


@router.post("/receipt", dependencies=[Depends(limit("uploads", 30, 60))])
async def upload_receipt(file: UploadFile = File(...)):
    return {"id": save_receipt(await read_upload(file))}


@router.get("/{file_id}")
def get_upload(file_id: str, w: int | None = Query(None, ge=100, le=1600)):
    path = find_file(file_id, "originals")
    if not path:
        raise HTTPException(404)
    if w is None:
        return FileResponse(path, headers=CACHE)
    return FileResponse(thumbnail(path, file_id, w), media_type="image/jpeg", headers=CACHE)
