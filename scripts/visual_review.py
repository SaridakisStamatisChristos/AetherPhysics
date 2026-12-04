"""Create small actual screenshot/plate contact sheets for review via text-only logs."""

import base64
import io
import json
from pathlib import Path

from PIL import Image, ImageDraw

root = Path("release-evidence")
groups = [
    ("desktop", sorted(root.glob("desktop-*.png"))),
    ("plate", sorted(root.glob("*-plate.png"))),
]
for group, paths in groups:
    for first in range(0, len(paths), 4):
        selected = paths[first : first + 4]
        sheet = Image.new("RGB", (1200, 820), "#101b2c")
        draw = ImageDraw.Draw(sheet)
        for i, path in enumerate(selected):
            im = Image.open(path).convert("RGB")
            im.thumbnail((590, 380))
            x = (i % 2) * 600 + (600 - im.width) // 2
            y = (i // 2) * 410 + 22
            sheet.paste(im, (x, y))
            draw.text(((i % 2) * 600 + 10, (i // 2) * 410 + 5), path.name, fill="white")
        data = io.BytesIO()
        sheet.save(data, format="JPEG", quality=82)
        encoded = base64.b64encode(data.getvalue()).decode("ascii")
        tag = f"{group}-{first // 4}"
        for offset in range(0, len(encoded), 6000):
            print(
                "AETHER_VISUAL="
                + json.dumps(
                    {"tag": tag, "offset": offset, "data": encoded[offset : offset + 6000]}
                ),
                flush=True,
            )
