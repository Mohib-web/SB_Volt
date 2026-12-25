"""
make_logos.py - builds the web logo files from the real SB Services logo.

The logo is NOT redrawn: we only crop the original image and turn its black
background transparent, so the gold artwork sits cleanly on the navy sidebar.

Run from the project root:   python tools/make_logos.py
Outputs (frontend/static/img/):
    logo.png      - icon only (tools + house), transparent background
    logo_full.png - icon + "SB SERVICES" + tagline, transparent background
    favicon.ico   - browser tab icon made from the icon
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "frontend" / "static" / "img" / "logo_original.jpg"
OUT = ROOT / "frontend" / "static" / "img"

# Bounding boxes measured from the original 1064x1120 image (left, top, right, bottom).
# A small padding is kept around the artwork.
ICON_BOX = (224, 227, 874, 670)   # tools + house (no text)
FULL_BOX = (224, 227, 874, 800)   # tools + house + "SB SERVICES" + tagline


def black_to_transparent(img: Image.Image) -> Image.Image:
    """Use each pixel's brightness as its opacity.

    Pure black becomes fully transparent; gold stays opaque. Using a smooth
    ramp (instead of a hard cut-off) keeps the anti-aliased edges soft.
    """
    img = img.convert("RGB")
    out = Image.new("RGBA", img.size)
    src = img.load()
    dst = out.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b = src[x, y]
            brightness = max(r, g, b)
            # Anything darker than 25 is JPEG noise on the black background.
            alpha = 0 if brightness < 25 else min(255, int((brightness - 25) * 255 / 120))
            if alpha == 0:
                dst[x, y] = (0, 0, 0, 0)
            else:
                # "Un-premultiply" so the faded edges keep their gold colour
                # instead of looking grey/dark on the navy background.
                scale = 255 / max(brightness, 1)
                dst[x, y] = (min(255, int(r * scale * 0.85)),
                             min(255, int(g * scale * 0.85)),
                             min(255, int(b * scale * 0.85)),
                             alpha)
    return out


def main() -> None:
    original = Image.open(SRC)

    icon = black_to_transparent(original.crop(ICON_BOX))
    icon.save(OUT / "logo.png")

    full = black_to_transparent(original.crop(FULL_BOX))
    full.save(OUT / "logo_full.png")

    # Favicon: put the icon on a square transparent canvas so it is not squashed.
    side = max(icon.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(icon, ((side - icon.width) // 2, (side - icon.height) // 2))
    square.save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])

    print("Created logo.png", icon.size, "logo_full.png", full.size, "favicon.ico")


if __name__ == "__main__":
    main()
