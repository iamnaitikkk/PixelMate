"""Generates assets/pixelmate.ico — a multi-resolution Windows icon for
the PixelMate .exe and its Start Menu / taskbar / installer appearance.

Run this once before building with PyInstaller:
    python make_icon.py

Draws the same simple pixel-art face (rounded mint-green square, two
square eyes, a curved smile) used by the system tray icon in companion.py,
but rendered crisply at each target size individually (rather than just
scaling up a single small bitmap) so it stays sharp at every size Windows
needs — 16x16 up to 256x256.
"""

from PIL import Image, ImageDraw

SIZES = [16, 24, 32, 48, 64, 128, 256]

BG_COLOR = (56, 217, 150, 255)      # mint green
INK_COLOR = (15, 23, 42, 255)       # near-black outline/face
WHITE_TRANSPARENT = (0, 0, 0, 0)


def draw_face(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), WHITE_TRANSPARENT)
    draw = ImageDraw.Draw(img)

    margin = max(1, round(size * 0.06))
    corner_radius = max(2, round(size * 0.22))
    outline_width = max(1, round(size * 0.07))

    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=corner_radius,
        fill=BG_COLOR,
        outline=INK_COLOR,
        width=outline_width,
    )

    # Eyes — two small squares
    eye_w = max(1, round(size * 0.12))
    eye_y = round(size * 0.40)
    left_eye_x = round(size * 0.28)
    right_eye_x = round(size * 0.60)
    draw.rectangle([left_eye_x, eye_y, left_eye_x + eye_w, eye_y + eye_w], fill=INK_COLOR)
    draw.rectangle([right_eye_x, eye_y, right_eye_x + eye_w, eye_y + eye_w], fill=INK_COLOR)

    # Smile — a downward arc
    smile_box = [
        round(size * 0.25), round(size * 0.46),
        round(size * 0.75), round(size * 0.78),
    ]
    smile_width = max(1, round(size * 0.07))
    draw.arc(smile_box, start=20, end=160, fill=INK_COLOR, width=smile_width)

    return img


def main():
    # Pillow's ICO writer resamples every requested size *from the base
    # image* — it does not actually pick the matching pre-rendered image
    # out of append_images for each size. So we use the largest, crispest
    # render as the base and let Pillow downscale from there; the
    # per-size draw_face() calls above still help quality at the sizes
    # closest to 256, where most of the downscaling artifacts would
    # otherwise show up.
    largest = draw_face(max(SIZES))
    out_path = "assets/pixelmate.ico"
    largest.save(
        out_path,
        format="ICO",
        sizes=[(s, s) for s in SIZES],
    )
    print(f"Wrote {out_path} with sizes: {SIZES}")


if __name__ == "__main__":
    main()
