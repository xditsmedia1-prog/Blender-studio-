"""Generate crisp 512x512 Pillow texture maps for TWO SUNS v3 (Cinema & Autonomy Upgrade).

Produces:
- 512x512 faces: Mayor (`yawn`, `blink`), Max (`determined`, `shocked`, `crying`, `blink`), NPC (`neutral`)
- `mayor_sash.png`: Properly oriented top-left -> bottom-right readable MAYOR with gold trim borders
- `jersey_max_10.png`: Subtle fabric seam folds + crisp bold #10 baseball jersey
- `baseball_tex.png`: Tactile stitched leather baseball
- `window_blinds_warm.png` & `window_night_dim.png`: Venetian blinds, curtain silhouettes, glass mullions
- `road_asphalt_512.png`: Aggregate grain, longitudinal tire-track wear, hairline cracks, darker gutters

Run with Python 3.14:
  py -3.14 projects/roblox_town_twosuns_10s/make_textures.py
"""

from __future__ import annotations

import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = pathlib.Path(__file__).resolve().parent / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _new_rgba(size: int = 1024) -> Image.Image:
    return Image.new("RGBA", (size, size), (0, 0, 0, 0))


def _save(img: Image.Image, name: str, size: int = 512) -> None:
    img.resize((size, size), Image.Resampling.LANCZOS).save(OUT_DIR / name)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
    ):
        p = pathlib.Path(path)
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _draw_round_eye(
    d: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    r: int,
    pupil_r: int,
    brow_y_offset: int = 0,
    tear: bool = False,
) -> None:
    d.ellipse((cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8), fill=(26, 22, 24, 255))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(250, 250, 252, 255))
    d.chord((cx - r, cy - r, cx + r, cy + r), 195, 345, fill=(224, 228, 238, 255))
    ir = int(r * 0.56)
    d.ellipse((cx - ir, cy - ir + 8, cx + ir, cy + ir + 8), fill=(58, 38, 28, 255))
    d.ellipse((cx - pupil_r, cy - pupil_r + 8, cx + pupil_r, cy + pupil_r + 8), fill=(16, 16, 20, 255))
    d.ellipse((cx - int(r * 0.36), cy - int(r * 0.38), cx - int(r * 0.08), cy - int(r * 0.10)), fill=(255, 255, 255, 255))
    d.ellipse((cx + int(r * 0.10), cy + int(r * 0.18), cx + int(r * 0.28), cy + int(r * 0.34)), fill=(255, 255, 255, 235))
    if tear:
        d.polygon(
            [(cx - 18, cy + r - 10), (cx + 18, cy + r - 10), (cx + 26, cy + r + 150), (cx, cy + r + 195), (cx - 26, cy + r + 150)],
            fill=(110, 208, 255, 235),
        )
        d.ellipse((cx - 14, cy + r + 40, cx - 2, cy + r + 95), fill=(226, 250, 255, 245))
    by = cy - r - 54 + brow_y_offset
    d.arc((cx - r + 4, by, cx + r - 4, by + 76), 195, 345, fill=(68, 36, 18, 255), width=22)


def _add_freckles(d: ImageDraw.ImageDraw) -> None:
    for fx, fy in ((250, 560), (288, 578), (324, 562), (700, 562), (736, 578), (774, 560)):
        d.ellipse((fx - 7, fy - 7, fx + 7, fy + 7), fill=(196, 128, 86, 210))


def build_faces() -> None:
    # 1. Mayor mid-yawn
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    d.arc((252, 415, 420, 485), 188, 352, fill=(28, 26, 30, 255), width=24)
    d.arc((604, 415, 772, 485), 188, 352, fill=(28, 26, 30, 255), width=24)
    d.chord((352, 510, 512, 598), 180, 360, fill=(242, 242, 246, 255), outline=(170, 172, 182, 255), width=6)
    d.chord((512, 510, 672, 598), 180, 360, fill=(242, 242, 246, 255), outline=(170, 172, 182, 255), width=6)
    d.ellipse((430, 582, 594, 768), fill=(52, 18, 24, 255), outline=(24, 18, 22, 255), width=18)
    d.chord((450, 690, 574, 756), 0, 180, fill=(214, 78, 88, 255))
    _save(im, "face_mayor_yawn.png")

    # 2. Mayor blink (neutral closed eyes + relaxed mustache)
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    d.line([(260, 456), (412, 456)], fill=(28, 26, 30, 255), width=24)
    d.line([(612, 456), (764, 456)], fill=(28, 26, 30, 255), width=24)
    d.chord((352, 510, 512, 598), 180, 360, fill=(242, 242, 246, 255), outline=(170, 172, 182, 255), width=6)
    d.chord((512, 510, 672, 598), 180, 360, fill=(242, 242, 246, 255), outline=(170, 172, 182, 255), width=6)
    d.arc((448, 616, 576, 672), 18, 162, fill=(36, 22, 24, 255), width=18)
    _save(im, "face_mayor_blink.png")

    # 3. Max determined
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 448, 88, 30, brow_y_offset=12)
    _draw_round_eye(d, 674, 448, 88, 30, brow_y_offset=12)
    _add_freckles(d)
    d.line([(452, 668), (572, 662)], fill=(30, 20, 22, 255), width=20)
    _save(im, "face_max_determined.png")

    # 4. Max blink
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    d.arc((262, 438, 438, 498), 12, 168, fill=(28, 22, 24, 255), width=24)
    d.arc((586, 438, 762, 498), 12, 168, fill=(28, 22, 24, 255), width=24)
    d.arc((268, 330, 432, 396), 195, 345, fill=(68, 36, 18, 255), width=20)
    d.arc((592, 330, 756, 396), 195, 345, fill=(68, 36, 18, 255), width=20)
    _add_freckles(d)
    d.line([(452, 668), (572, 662)], fill=(30, 20, 22, 255), width=20)
    _save(im, "face_max_blink.png")

    # 5. Max shocked
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 440, 102, 18, brow_y_offset=-28)
    _draw_round_eye(d, 674, 440, 102, 18, brow_y_offset=-28)
    _add_freckles(d)
    d.ellipse((436, 616, 588, 742), fill=(48, 18, 24, 255), outline=(24, 18, 22, 255), width=18)
    d.rounded_rectangle((462, 626, 562, 656), radius=10, fill=(248, 248, 252, 255))
    _save(im, "face_max_shocked.png")

    # 6. Max crying
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 440, 98, 24, brow_y_offset=-12, tear=True)
    _draw_round_eye(d, 674, 440, 98, 24, brow_y_offset=-12, tear=True)
    _add_freckles(d)
    d.arc((412, 646, 612, 748), 200, 340, fill=(32, 18, 22, 255), width=22)
    _save(im, "face_max_crying.png")

    # 7. NPC neutral
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 450, 74, 24)
    _draw_round_eye(d, 674, 450, 74, 24)
    d.arc((448, 608, 576, 676), 16, 164, fill=(30, 22, 24, 255), width=18)
    _save(im, "face_npc_neutral.png")


def build_clothing_and_props() -> None:
    # Max #10 jersey with subtle cloth seams & chest folds
    im = Image.new("RGB", (512, 512), (242, 240, 236))
    arr = np.array(im, dtype=np.int16)
    rng = np.random.default_rng(10)
    arr = np.clip(arr + rng.integers(-4, 5, size=(512, 512, 1)), 0, 255).astype(np.uint8)
    im = Image.fromarray(arr)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 512, 54), fill=(32, 92, 212))
    d.rectangle((0, 54, 512, 64), fill=(18, 58, 152))
    d.rectangle((0, 464, 512, 512), fill=(32, 92, 212))
    # Subtle side jersey crease/stitch lines
    d.line([(46, 64), (46, 464)], fill=(212, 212, 218), width=4)
    d.line([(466, 64), (466, 464)], fill=(212, 212, 218), width=4)
    d.arc((110, 320, 402, 460), 190, 350, fill=(216, 216, 224), width=5)
    font = _load_font(225)
    bbox = d.textbbox((0, 0), "10", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    # Push "10" slightly higher so it reads clearly above relaxed seated legs!
    d.text(((512 - tw) // 2, 118), "10", font=font, fill=(24, 78, 204))
    im.save(OUT_DIR / "jersey_max_10.png")

    # Mayor yellow sash — rotated -90 deg (clockwise) so diagonal sash reads naturally top-left -> bottom-right!
    im = Image.new("RGB", (512, 512), (246, 204, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 36, 512), fill=(198, 146, 12))
    d.rectangle((476, 0, 512, 512), fill=(198, 146, 12))
    d.rectangle((36, 0, 48, 512), fill=(255, 232, 110))
    d.rectangle((464, 0, 476, 512), fill=(255, 232, 110))
    txt_img = Image.new("RGBA", (512, 160), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt_img)
    mfont = _load_font(104)
    mb = td.textbbox((0, 0), "MAYOR", font=mfont)
    td.text(((512 - (mb[2] - mb[0])) // 2, 22), "MAYOR", font=mfont, fill=(18, 18, 22, 255))
    rot = txt_img.rotate(-90, expand=True).resize((260, 420), Image.Resampling.LANCZOS)
    im.paste(rot, (126, 46), rot)
    im.save(OUT_DIR / "mayor_sash.png")

    # Stitched baseball
    im = Image.new("RGB", (512, 512), (244, 240, 234))
    d = ImageDraw.Draw(im)
    for y in range(20, 492, 34):
        d.line([(160, y), (186, y + 18)], fill=(206, 38, 36), width=10)
        d.line([(352, y), (326, y + 18)], fill=(206, 38, 36), width=10)
    d.arc((60, -100, 260, 612), -65, 65, fill=(200, 34, 34), width=10)
    d.arc((252, -100, 452, 612), 115, 245, fill=(200, 34, 34), width=10)
    im.save(OUT_DIR / "baseball_tex.png")


def build_environment_textures() -> None:
    # 1. Warm interior window with Venetian blinds, soft curtain drapes & subtle mullion shadow
    yy = np.linspace(0.0, 1.0, 512)[:, None]
    xx = np.linspace(0.0, 1.0, 512)[None, :]
    r = np.clip(248 - 72 * yy - 24 * np.abs(xx - 0.5), 120, 255)
    g = np.clip(206 - 92 * yy - 22 * np.abs(xx - 0.5), 88, 235)
    b = np.clip(118 - 54 * yy + 0.0 * xx, 42, 165)
    rgb = np.stack([r, g, b], axis=-1).astype(np.uint8)
    im = Image.fromarray(rgb)
    d = ImageDraw.Draw(im)
    # Horizontal Venetian blind slats across top 55%
    for by in range(18, 286, 26):
        d.rectangle((0, by, 512, by + 9), fill=(214, 174, 104))
        d.rectangle((0, by + 9, 512, by + 13), fill=(154, 114, 58))
    # Soft side curtains
    d.polygon([(0, 0), (110, 0), (74, 300), (118, 512), (0, 512)], fill=(192, 148, 106))
    d.polygon([(512, 0), (402, 0), (438, 300), (394, 512), (512, 512)], fill=(192, 148, 106))
    # Warm lamp silhouette hint bottom center
    d.polygon([(222, 344), (290, 344), (314, 412), (198, 412)], fill=(255, 232, 162))
    d.rectangle((248, 412, 264, 512), fill=(118, 86, 54))
    im.save(OUT_DIR / "window_blinds_warm.png")

    # 2. Night dim window (soft slate glass + faint blinds + subtle lamp silhouette)
    rn = np.clip(48 + 38 * (1.0 - yy) * np.exp(-((xx - 0.5) ** 2) * 8.0), 18, 120)
    gn = np.clip(58 + 36 * (1.0 - yy) * np.exp(-((xx - 0.5) ** 2) * 8.0), 22, 118)
    bn = np.clip(98 + 20 * (1.0 - yy) + 0.0 * xx, 48, 142)
    im_n = Image.fromarray(np.stack([rn, gn, bn], axis=-1).astype(np.uint8))
    dn = ImageDraw.Draw(im_n)
    for by in range(18, 286, 26):
        dn.rectangle((0, by, 512, by + 8), fill=(36, 44, 72))
    dn.polygon([(0, 0), (96, 0), (66, 300), (104, 512), (0, 512)], fill=(28, 32, 56))
    dn.polygon([(512, 0), (416, 0), (446, 300), (408, 512), (512, 512)], fill=(28, 32, 56))
    im_n.save(OUT_DIR / "window_night_dim.png")

    # 3. Weathered asphalt texture (aggregate speckle, tire-track wear, hairline cracks, darker gutters)
    rng = np.random.default_rng(77)
    base = np.full((512, 512), 92.0, dtype=np.float32)
    # Darker curb gutters on left/right edges
    gutter = np.clip((np.abs(xx - 0.5) - 0.34) * 5.2, 0.0, 1.0)
    base -= gutter * 28.0
    # Faint longitudinal darker tire tracks
    track = np.exp(-((xx - 0.28) ** 2) * 190.0) + np.exp(-((xx - 0.72) ** 2) * 190.0)
    base -= track * 16.0
    # Multi-scale aggregate speckle
    coarse = rng.normal(0.0, 7.5, (128, 128)).astype(np.float32)
    coarse_up = np.array(Image.fromarray(np.clip(coarse + 128, 0, 255).astype(np.uint8)).resize((512, 512), Image.Resampling.BILINEAR), dtype=np.float32) - 128.0
    fine = rng.normal(0.0, 5.2, (512, 512)).astype(np.float32)
    gray = np.clip(base + coarse_up * 0.65 + fine, 36, 148).astype(np.uint8)
    rgb_road = np.stack([gray, gray, np.clip(gray.astype(np.int16) + 5, 0, 255).astype(np.uint8)], axis=-1)
    road_im = Image.fromarray(rgb_road)
    rd = ImageDraw.Draw(road_im)
    # Subtle hairline asphalt cracks
    rd.line([(120, 40), (144, 118), (132, 184), (158, 260)], fill=(52, 52, 58), width=2)
    rd.line([(368, 260), (352, 340), (384, 412), (370, 488)], fill=(50, 50, 56), width=2)
    road_im.save(OUT_DIR / "road_asphalt_512.png")


if __name__ == "__main__":
    build_faces()
    build_clothing_and_props()
    build_environment_textures()
    print(f"GENERATED_V3_TEXTURES dir={OUT_DIR}")
