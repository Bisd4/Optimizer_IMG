"""
converter.py – Core image conversion logic.
Handles PNG / JPG / JPEG and professional camera RAW formats → WebP.
Supports smart size targeting: binary-search on quality + resolution scaling
to guarantee the output stays under a configurable file-size limit.
"""

from __future__ import annotations

import io
import math
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from PIL import Image

try:
    import rawpy
    _RAWPY_AVAILABLE = True
except ImportError:
    _RAWPY_AVAILABLE = False

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    _HEIF_AVAILABLE = True
except ImportError:
    _HEIF_AVAILABLE = False


# ── Supported formats ─────────────────────────────────────────────────────────

# Standard web / raster formats (handled by Pillow)
STANDARD_FORMATS: set[str] = {
    ".png", ".jpg", ".jpeg",
    ".tif", ".tiff",
    ".bmp", ".gif", ".webp",
    ".heic", ".heif",
}

# Professional camera RAW formats (handled by rawpy / LibRaw)
RAW_FORMATS: dict[str, list[str]] = {
    "Canon":      [".cr2", ".cr3", ".crw"],
    "Nikon":      [".nef", ".nrw"],
    "Sony":       [".arw", ".srf", ".sr2"],
    "Fujifilm":   [".raf"],
    "Olympus":    [".orf"],
    "Panasonic":  [".rw2", ".raw"],
    "Pentax":     [".pef", ".ptx"],
    "Minolta":    [".mrw"],
    "Leica":      [".rwl", ".dng"],
    "Adobe DNG":  [".dng"],
    "Sigma":      [".x3f"],
    "Hasselblad": [".3fr", ".fff"],
    "Phase One":  [".iiq"],
    "Generic":    [".raw"],
}

# Flat set of all RAW extensions
_RAW_EXTS: set[str] = {ext for exts in RAW_FORMATS.values() for ext in exts}

# All supported extensions combined
SUPPORTED_FORMATS: set[str] = STANDARD_FORMATS | _RAW_EXTS

# Minimum quality floor used during binary search (never go below this)
_MIN_QUALITY = 10

# Scale step when resolution must be reduced (each pass reduces by this factor)
_SCALE_STEP = 0.80


# ── Size presets (bytes) ──────────────────────────────────────────────────────

SIZE_PRESETS: dict[str, Optional[int]] = {
    "< 300 KB":   300 * 1024,
    "< 500 KB":   500 * 1024,
    "< 1 MB":     1 * 1024 * 1024,
    "< 2 MB":     2 * 1024 * 1024,
    "Sin límite": None,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def is_raw(path: Path) -> bool:
    """Return True if the file is a camera RAW format."""
    return path.suffix.lower() in _RAW_EXTS


def format_bytes(size: int) -> str:
    """Return a human-readable byte size string."""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024  # type: ignore[assignment]
    return f"{size:.1f} TB"


def open_as_pillow_image(source: Path) -> Image.Image:
    """
    Open any supported image and return a PIL Image in RGB/RGBA mode.
    Uses rawpy for camera RAW files, Pillow for everything else.
    """
    suffix = source.suffix.lower()
    if is_raw(source):
        if not _RAWPY_AVAILABLE:
            raise RuntimeError(
                "rawpy no está instalado. Ejecuta: pip install rawpy numpy"
            )
        with rawpy.imread(str(source)) as raw:
            rgb = raw.postprocess(
                use_camera_wb=True,
                half_size=False,
                no_auto_bright=False,
                output_bps=8,
            )
        return Image.fromarray(rgb, mode="RGB")
    elif suffix in (".heic", ".heif"):
        if not _HEIF_AVAILABLE:
            raise RuntimeError(
                "pillow-heif no está instalado. Ejecuta: pip install pillow-heif"
            )
        img = Image.open(source)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            return img.convert("RGBA")
        return img.convert("RGB")
    else:
        img = Image.open(source)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            return img.convert("RGBA")
        return img.convert("RGB")


def _encode_webp(img: Image.Image, quality: int, method: int = 4) -> bytes:
    """Encode a PIL image to WebP bytes in memory (no disk I/O)."""
    buf = io.BytesIO()
    # method=0 is ultra fast for estimations, method=4 for final delivery
    img.save(buf, format="WEBP", quality=quality, method=method, lossless=False)
    return buf.getvalue()


def _binary_search_quality(
    img: Image.Image,
    target_bytes: int,
    quality_start: int,
) -> Tuple[int, bytes]:
    """
    Binary-search for the highest WebP quality whose encoded size ≤ target_bytes.
    Uses method=0 during search for 10x-20x faster processing, then encodes at method=4.
    """
    lo, hi = _MIN_QUALITY, quality_start
    best_q = _MIN_QUALITY

    # Fast estimation using method=0 (0-20ms per step)
    while lo <= hi:
        mid = (lo + hi) // 2
        data = _encode_webp(img, mid, method=0)
        if len(data) <= target_bytes:
            best_q = mid
            lo = mid + 1
        else:
            hi = mid - 1

    # Single final high-quality encode with method=4
    best_data = _encode_webp(img, best_q, method=4)
    return best_q, best_data


def _scale_image(img: Image.Image, factor: float) -> Image.Image:
    """Return a copy of img scaled by factor using high-quality Lanczos resampling."""
    new_w = max(1, int(img.width * factor))
    new_h = max(1, int(img.height * factor))
    return img.resize((new_w, new_h), Image.LANCZOS)


# ── Data classes ─────────────────────────────────────────────────────────────

@dataclass
class ConversionResult:
    source_path: Path
    output_path: Optional[Path] = None
    original_size: int = 0          # bytes on disk
    converted_size: int = 0         # bytes on disk
    success: bool = False
    error: str = ""
    final_quality: int = 0          # actual WebP quality used
    was_resized: bool = False        # True if resolution was scaled down
    original_dimensions: Tuple[int, int] = (0, 0)
    final_dimensions: Tuple[int, int] = (0, 0)

    @property
    def savings_bytes(self) -> int:
        return max(0, self.original_size - self.converted_size)

    @property
    def savings_percent(self) -> float:
        if self.original_size == 0:
            return 0.0
        return (self.savings_bytes / self.original_size) * 100


@dataclass
class ConversionStats:
    results: List[ConversionResult] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def successful(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def failed(self) -> int:
        return self.total - self.successful

    @property
    def total_original_bytes(self) -> int:
        return sum(r.original_size for r in self.results if r.success)

    @property
    def total_converted_bytes(self) -> int:
        return sum(r.converted_size for r in self.results if r.success)

    @property
    def total_savings_bytes(self) -> int:
        return max(0, self.total_original_bytes - self.total_converted_bytes)

    @property
    def total_savings_percent(self) -> float:
        if self.total_original_bytes == 0:
            return 0.0
        return (self.total_savings_bytes / self.total_original_bytes) * 100


# ── Core conversion ───────────────────────────────────────────────────────────

def convert_image(
    source: Path,
    output_dir: Path,
    quality: int = 80,
    max_size_bytes: Optional[int] = 1 * 1024 * 1024,  # 1 MB default
) -> ConversionResult:
    """
    Convert a single image to WebP, guaranteeing the output is ≤ max_size_bytes.

    Strategy (in order):
      1. Encode at the requested quality.
      2. If the result is too large, binary-search for the highest quality that fits.
      3. If even _MIN_QUALITY is too large, progressively scale the resolution down
         (by _SCALE_STEP each pass) until the file fits or reaches a tiny safe floor.

    Args:
        source:         Path to the source image.
        output_dir:     Directory where the .webp file will be saved.
        quality:        Desired starting WebP quality (0-100).
        max_size_bytes: Maximum allowed output file size in bytes.
                        Pass None to disable the size limit entirely.

    Returns:
        ConversionResult with all metadata filled in.
    """
    result = ConversionResult(source_path=source)
    result.original_size = source.stat().st_size

    try:
        output_path = output_dir / (source.stem + ".webp")
        result.output_path = output_path

        img = open_as_pillow_image(source)
        result.original_dimensions = (img.width, img.height)
        was_resized = False

        # Pre-scale gigantic images (> 4K UHD 3840px) if a size target is set
        if max_size_bytes is not None and max(img.width, img.height) > 3840:
            scale_factor = 3840.0 / float(max(img.width, img.height))
            img = _scale_image(img, scale_factor)
            was_resized = True

        # ── Step 1: encode at requested quality ───────────────────────────────
        data = _encode_webp(img, quality)
        used_quality = quality

        if max_size_bytes is not None and len(data) > max_size_bytes:

            # ── Step 2: binary-search on quality ──────────────────────────────
            used_quality, data = _binary_search_quality(img, max_size_bytes, quality)

            if len(data) > max_size_bytes:

                # ── Step 3: scale resolution down until it fits ───────────────
                working = img.copy()
                was_resized = True
                # Safety: stop if image becomes smaller than 100px on shortest side
                while len(data) > max_size_bytes and min(working.size) > 100:
                    working = _scale_image(working, _SCALE_STEP)
                    used_quality, data = _binary_search_quality(
                        working, max_size_bytes, quality
                    )
                img = working

        # Write the final encoded bytes to disk
        output_path.write_bytes(data)

        result.final_quality = used_quality
        result.was_resized = was_resized
        result.final_dimensions = (img.width, img.height)
        result.converted_size = len(data)
        result.success = True

        img.close()

    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)

    return result


def convert_batch(
    sources: List[Path],
    output_dir: Path,
    quality: int = 80,
    max_size_bytes: Optional[int] = 1 * 1024 * 1024,
    progress_callback: Optional[Callable[[int, int, "ConversionResult"], None]] = None,
    cancel_flag: Optional[Callable[[], bool]] = None,
    workers: int = 0,          # 0 = auto (os.cpu_count)
) -> "ConversionStats":
    """
    Convert a list of images to WebP in parallel.

    Args:
        sources:           List of source image paths.
        output_dir:        Directory where converted images are saved.
        quality:           Desired starting WebP quality (0-100).
        max_size_bytes:    Maximum output file size. None = no limit.
        progress_callback: Called after each completed image with (done, total, result).
        cancel_flag:       Callable that returns True to abort.
        workers:           Number of parallel threads. 0 = use CPU count (max 8).

    Returns:
        ConversionStats with aggregated results.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    stats = ConversionStats()
    lock = threading.Lock()

    n_workers = workers if workers > 0 else min(os.cpu_count() or 4, 8, len(sources))
    n_workers = max(1, n_workers)

    # Use a mutable container so the inner callback can update without nonlocal
    counter = [0]
    total = len(sources)

    def _process(source: Path) -> ConversionResult:
        """Worker function — runs in a thread pool."""
        return convert_image(source, output_dir, quality, max_size_bytes)

    with ThreadPoolExecutor(max_workers=n_workers) as executor:
        future_to_src = {executor.submit(_process, src): src for src in sources}

        for future in as_completed(future_to_src):
            # Check cancellation between completions
            if cancel_flag and cancel_flag():
                for f in future_to_src:
                    f.cancel()
                break

            result = future.result()

            with lock:
                counter[0] += 1
                done = counter[0]
                stats.results.append(result)

            if progress_callback:
                progress_callback(done, total, result)

    return stats
