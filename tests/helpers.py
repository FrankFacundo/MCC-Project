from __future__ import annotations

import io
import zipfile


def make_zip_bytes(files: dict[str, str]) -> bytes:
    """Build an in-memory ZIP archive from a mapping of paths to file content."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()
