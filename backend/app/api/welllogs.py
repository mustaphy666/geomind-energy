from starlette.concurrency import run_in_threadpool
from app.services.upload_limits import save_upload, validate_upload
import os
import uuid

from fastapi import Request, APIRouter, UploadFile, File, HTTPException

from app.services.curve_service import match_curves
from app.services.welllog_service import (
    load_las_file,
    get_well_metadata,
    depth_settings,
    get_curve_information,
)


router = APIRouter(
    prefix="/welllogs",
    tags=["Well Logs"],
)







@router.post("/upload")
async def upload_las(
    request: Request,
    file: UploadFile = File(...)
):

    validate_upload(file, ".las")
    os.makedirs(request.state.log_dir, exist_ok=True)
    well_id = str(uuid.uuid4())

    file_path = os.path.join(
        request.state.log_dir,
        f"{well_id}.las"
    )

    await run_in_threadpool(save_upload, file, file_path)

    try:

        las = load_las_file(file_path)

        depth_settings(las)
        metadata = get_well_metadata(las)

        curves = get_curve_information(las)
        matches = match_curves(las)

    except Exception as error:

        if os.path.exists(file_path):
            os.remove(file_path)

        raise HTTPException(
            status_code=422,
            detail=f"Could not process LAS file: {error}"
        )

    return {
        "well_id": well_id,
        "filename": file.filename,
        "metadata": metadata,
        "curves": curves,
        "matches": matches,
    }
