# -*- coding: utf-8 -*-
"""Extract the full-page scan image from every page of a scanned PDF."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image


def extract_pages(pdf_path: str | Path, out_dir: str | Path,
                  min_width: int = 1000, quality: int = 88) -> list[Path]:
    """Save one JPEG per page (largest embedded image on the page). Returns page paths sorted."""
    from pypdf import PdfReader
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = PdfReader(str(pdf_path))
    paths = []
    for i, page in enumerate(doc.pages):
        best = None
        for im in page.images:
            pil = Image.open(io.BytesIO(im.data))
            if pil.width >= min_width and (best is None or pil.width > best.width):
                best = pil
        if best is None:
            raise RuntimeError(f"{pdf_path} page {i + 1}: no page-scan image found")
        if best.mode != "RGB":
            best = best.convert("RGB")
        p = out_dir / f"page_{i + 1:02d}.jpg"
        best.save(p, "JPEG", quality=quality)
        paths.append(p)
    return paths
