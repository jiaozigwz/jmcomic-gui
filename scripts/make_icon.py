"""生成 Windows 图标 assets/app.ico（与运行时 make_icon 同款视觉：粉紫渐变圆角 + JM）。

只在需要重新生成图标时运行：

    .\\.venv\\Scripts\\python.exe scripts\\make_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 256
MARGIN = 10
RADIUS = 58
TOP = (229, 72, 122)  # #e5487a
BOTTOM = (124, 92, 255)  # #7c5cff
OUT = Path(__file__).resolve().parent.parent / "assets" / "app.ico"

FONT_CANDIDATES = (
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arial.ttf",
)


def gradient_image(size: int) -> Image.Image:
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    span = 2 * (size - 1)
    for y in range(size):
        for x in range(size):
            t = (x + y) / span
            pixels[x, y] = tuple(
                round(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3)
            )
    return image


def rounded_mask(size: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (MARGIN, MARGIN, size - MARGIN, size - MARGIN), radius=RADIUS, fill=255
    )
    return mask


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def build() -> Image.Image:
    base = gradient_image(SIZE).convert("RGBA")
    base.putalpha(rounded_mask(SIZE))
    draw = ImageDraw.Draw(base)
    draw.text((SIZE // 2, SIZE // 2 + 4), "JM", font=load_font(104), fill="white", anchor="mm")
    return base


def main() -> None:
    icon = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    icon.save(
        OUT,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"written {OUT} ({OUT.stat().st_size} bytes)")

    preview = OUT.parent / "app-icon-preview.png"
    icon.save(preview)
    print(f"written {preview}")


if __name__ == "__main__":
    main()
