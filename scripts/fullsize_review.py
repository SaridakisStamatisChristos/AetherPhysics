"""Emit original-resolution review previews; retain original PNGs in CI artifacts."""

import base64
import hashlib
import io
import json
from pathlib import Path

from PIL import Image

root = Path("release-evidence")
paths = sorted(root.glob("desktop-*.png")) + sorted(root.glob("*-plate.png"))
assert len(paths) == 16
for path in paths:
    with Image.open(path) as source:
        original = source.convert("RGB")
        data = io.BytesIO()
        original.save(data, format="JPEG", quality=94, subsampling=0)
        encoded = base64.b64encode(data.getvalue()).decode("ascii")
        info = {
            "file": path.name,
            "dimensions": list(original.size),
            "original_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "preview_encoding": "JPEG, original resolution, no chroma subsampling",
        }
        print("AETHER_FULLSIZE_INFO=" + json.dumps(info), flush=True)
        for offset in range(0, len(encoded), 6000):
            record = {"tag": path.name, "offset": offset, "data": encoded[offset : offset + 6000]}
            print("AETHER_FULLSIZE=" + json.dumps(record), flush=True)
