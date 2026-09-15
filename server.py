"""
server.py – FastAPI Web Server for Optimizer IMG.
Exposes REST endpoints for image optimization and serves the web interface.
"""

import base64
import io
import os
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from converter import (
    SIZE_PRESETS,
    ConversionResult,
    convert_image,
    format_bytes,
    open_as_pillow_image,
)

app = FastAPI(
    title="Pesadilla Optimizer",
    description="Optimización y conversión inteligente de imágenes a WebP",
    version="2.0.0",
)

# Base directory
BASE_DIR = Path(__file__).parent.resolve()
STATIC_DIR = BASE_DIR / "static"
TEMP_SESSION_DIR = Path(tempfile.gettempdir()) / "optimizer_img_sessions"
TEMP_SESSION_DIR.mkdir(parents=True, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def get_index():
    """Serve main web app interface."""
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Index HTML not found")
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))


def _create_thumbnail_base64(img_path: Path, max_dim: int = 150) -> str:
    """Generate a lightweight base64 WebP data URI thumbnail for UI preview."""
    try:
        img = open_as_pillow_image(img_path)
        img.thumbnail((max_dim, max_dim))
        buf = io.BytesIO()
        img.save(buf, format="WEBP", quality=60, method=0)
        encoded = base64.b64encode(buf.getvalue()).decode("utf-8")
        img.close()
        return f"data:image/webp;base64,{encoded}"
    except Exception:
        return ""


@app.post("/api/convert")
def api_convert(
    files: List[UploadFile] = File(...),
    quality: int = Form(80),
    size_preset: str = Form("< 1 MB"),
):
    """
    Upload and convert batch of images to WebP.
    Returns conversion metadata, statistics, and thumbnail Data URLs.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    # Resolve size limit in bytes
    max_size_bytes = SIZE_PRESETS.get(size_preset, 1 * 1024 * 1024)

    # Create session directory
    session_id = str(uuid.uuid4())
    session_dir = TEMP_SESSION_DIR / session_id
    input_dir = session_dir / "input"
    output_dir = session_dir / "output"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    results_data = []
    total_orig_bytes = 0
    total_conv_bytes = 0
    success_count = 0
    fail_count = 0

    for file in files:
        if not file.filename:
            continue

        # Save uploaded file
        src_path = input_dir / file.filename
        with open(src_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Generate thumbnail of original file for preview
        thumb_data = _create_thumbnail_base64(src_path)

        # Perform conversion using converter.py
        result: ConversionResult = convert_image(
            source=src_path,
            output_dir=output_dir,
            quality=quality,
            max_size_bytes=max_size_bytes,
        )

        if result.success and result.output_path:
            success_count += 1
            total_orig_bytes += result.original_size
            total_conv_bytes += result.converted_size
            out_filename = result.output_path.name

            results_data.append({
                "id": str(uuid.uuid4())[:8],
                "original_name": file.filename,
                "output_name": out_filename,
                "original_size": result.original_size,
                "original_size_str": format_bytes(result.original_size),
                "converted_size": result.converted_size,
                "converted_size_str": format_bytes(result.converted_size),
                "savings_bytes": result.savings_bytes,
                "savings_bytes_str": format_bytes(result.savings_bytes),
                "savings_percent": round(result.savings_percent, 1),
                "final_quality": result.final_quality,
                "was_resized": result.was_resized,
                "original_dimensions": result.original_dimensions,
                "final_dimensions": result.final_dimensions,
                "thumbnail_url": thumb_data,
                "download_url": f"/api/download-single/{session_id}/{out_filename}",
                "success": True,
                "error": "",
            })
        else:
            fail_count += 1
            results_data.append({
                "id": str(uuid.uuid4())[:8],
                "original_name": file.filename,
                "output_name": "",
                "original_size": result.original_size,
                "original_size_str": format_bytes(result.original_size),
                "converted_size": 0,
                "converted_size_str": "0 B",
                "savings_bytes": 0,
                "savings_bytes_str": "0 B",
                "savings_percent": 0.0,
                "final_quality": 0,
                "was_resized": False,
                "original_dimensions": (0, 0),
                "final_dimensions": (0, 0),
                "thumbnail_url": thumb_data,
                "download_url": "",
                "success": False,
                "error": result.error or "Error desconocido durante la conversión.",
            })

    total_savings_bytes = max(0, total_orig_bytes - total_conv_bytes)
    total_savings_percent = (
        round((total_savings_bytes / total_orig_bytes) * 100, 1)
        if total_orig_bytes > 0
        else 0.0
    )

    return JSONResponse(
        content={
            "session_id": session_id,
            "results": results_data,
            "stats": {
                "total": len(files),
                "successful": success_count,
                "failed": fail_count,
                "total_original_bytes": total_orig_bytes,
                "total_original_str": format_bytes(total_orig_bytes),
                "total_converted_bytes": total_conv_bytes,
                "total_converted_str": format_bytes(total_conv_bytes),
                "total_savings_bytes": total_savings_bytes,
                "total_savings_str": format_bytes(total_savings_bytes),
                "total_savings_percent": total_savings_percent,
            },
        }
    )


@app.get("/api/download-single/{session_id}/{filename}")
async def download_single(session_id: str, filename: str):
    """Download a single converted image."""
    file_path = TEMP_SESSION_DIR / session_id / "output" / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    return FileResponse(
        path=file_path,
        media_type="image/webp",
        filename=filename,
    )


@app.get("/api/download-zip/{session_id}")
async def download_zip(session_id: str):
    """Package and download all converted images in session as a ZIP archive."""
    output_dir = TEMP_SESSION_DIR / session_id / "output"
    if not output_dir.exists():
        raise HTTPException(status_code=404, detail="Sesión no encontrada")

    converted_files = list(output_dir.glob("*.webp"))
    if not converted_files:
        raise HTTPException(
            status_code=404, detail="No hay imágenes convertidas para descargar"
        )

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for file in converted_files:
            zip_file.write(file, arcname=file.name)

    zip_buffer.seek(0)

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition": f"attachment; filename=optimizer_img_{session_id[:8]}.zip"
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
