"""Generate the synthetic camera frames used as M4 fixtures (issue #20).

No real photo of the household ever enters the repo (SPEC.md, fixture
protocol): these frames only reproduce what the light reading needs - the
measured resolution of ``camera.kamera_salon`` (1280x720), a plant zone at the
ROI recorded in SPEC.md, and the two camera modes:

- ``kamera_salon_frame_color.jpg``: day mode, colour image (green "plant"
  block inside the ROI, bright "window" next to it).
- ``kamera_salon_frame_ir.jpg``: night infrared mode, R == G == B everywhere,
  still encoded as a colour (YCbCr) JPEG like the real camera output.

Deterministic, no network. Pillow is not a project dependency in this PR, so
run it with::

    uv run --no-project --with pillow python scripts/make_synthetic_frames.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

WIDTH, HEIGHT = 1280, 720
# ROI recorded in SPEC.md (fractions of the frame): x, y, w, h.
ROI = (0.301, 0.431, 0.043, 0.139)
FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def _roi_box() -> tuple[int, int, int, int]:
    x, y, w, h = ROI
    left, top = round(x * WIDTH), round(y * HEIGHT)
    return left, top, left + round(w * WIDTH), top + round(h * HEIGHT)


def _scene(wall: tuple[int, int, int], window: tuple[int, int, int],
           plant: tuple[int, int, int], pot: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), wall)
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = _roi_box()
    # Window just right of the plant zone (the real frame has one there).
    draw.rectangle((right + 5, top - 60, right + 90, bottom + 120), fill=window)
    # Plant foliage on the upper part of the ROI, pot on the lower part.
    split = top + (bottom - top) * 6 // 10
    draw.rectangle((left, top, right, split), fill=plant)
    draw.rectangle((left + 5, split, right - 5, bottom), fill=pot)
    # Foreground furniture block, so the full frame differs from the ROI.
    draw.rectangle((0, 400, 330, HEIGHT), fill=pot)
    return image


def main() -> None:
    color = _scene(
        wall=(170, 175, 180), window=(245, 248, 250), plant=(60, 120, 50), pot=(50, 55, 60)
    )
    ir = _scene(
        wall=(90, 90, 90), window=(140, 140, 140), plant=(70, 70, 70), pot=(40, 40, 40)
    )
    color.save(FIXTURES / "kamera_salon_frame_color.jpg", quality=85)
    ir.save(FIXTURES / "kamera_salon_frame_ir.jpg", quality=85)


if __name__ == "__main__":
    main()
