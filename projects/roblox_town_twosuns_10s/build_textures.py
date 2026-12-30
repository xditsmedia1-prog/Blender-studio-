"""Generate supersampled 512px 2D HD face decals, #10 jersey, MAYOR sash, and baseball textures."""

from __future__ import annotations

import pathlib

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
    # Subtle warm upper lid shade
    d.chord((cx - r, cy - r, cx + r, cy + r), 195, 345, fill=(224, 226, 236, 255))
    # Iris + pupil
    ir = int(r * 0.56)
    d.ellipse((cx - ir, cy - ir + 8, cx + ir, cy + ir + 8), fill=(58, 38, 28, 255))
    d.ellipse((cx - pupil_r, cy - pupil_r + 8, cx + pupil_r, cy + pupil_r + 8), fill=(16, 16, 20, 255))
    # Glossy catchlights
    d.ellipse((cx - int(r * 0.36), cy - int(r * 0.38), cx - int(r * 0.08), cy - int(r * 0.10)), fill=(255, 255, 255, 255))
    d.ellipse((cx + int(r * 0.10), cy + int(r * 0.18), cx + int(r * 0.28), cy + int(r * 0.34)), fill=(255, 255, 255, 235))
    if tear:
        # Glossy blue teardrop streak streaming down cheek
        d.polygon(
            [(cx - 18, cy + r - 10), (cx + 18, cy + r - 10), (cx + 26, cy + r + 150), (cx, cy + r + 195), (cx - 26, cy + r + 150)],
            fill=(110, 206, 255, 225),
        )
        d.ellipse((cx - 14, cy + r + 40, cx - 2, cy + r + 95), fill=(220, 248, 255, 240))
    # Soft arched eyebrow
    by = cy - r - 54 + brow_y_offset
    d.arc((cx - r + 4, by, cx + r - 4, by + 76), 195, 345, fill=(68, 36, 18, 255), width=22)


def _add_freckles(d: ImageDraw.ImageDraw) -> None:
    for fx, fy in ((250, 560), (288, 578), (324, 562), (700, 562), (736, 578), (774, 560)):
        d.ellipse((fx - 7, fy - 7, fx + 7, fy + 7), fill=(196, 128, 86, 210))


def build_faces() -> None:
    # 1. Mayor mid-yawn (closed happy-tired arcs, white mustache, open O mouth!)
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    d.arc((252, 415, 420, 485), 188, 352, fill=(28, 26, 30, 255), width=24)
    d.arc((604, 415, 772, 485), 188, 352, fill=(28, 26, 30, 255), width=24)
    # Mustache
    d.chord((352, 510, 512, 598), 180, 360, fill=(242, 242, 246, 255), outline=(170, 172, 182, 255), width=6)
    d.chord((512, 510, 672, 598), 180, 360, fill=(242, 242, 246, 255), outline=(170, 172, 182, 255), width=6)
    # Open yawn oval + tongue
    d.ellipse((430, 582, 594, 768), fill=(52, 18, 24, 255), outline=(24, 18, 22, 255), width=18)
    d.chord((450, 690, 574, 756), 0, 180, fill=(214, 78, 88, 255))
    _save(im, "face_mayor_yawn.png")

    # 2. Max determined / focused on baseball
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 448, 88, 30, brow_y_offset=12)
    _draw_round_eye(d, 674, 448, 88, 30, brow_y_offset=12)
    _add_freckles(d)
    d.line([(452, 668), (572, 662)], fill=(30, 20, 22, 255), width=20)
    _save(im, "face_max_determined.png")

    # 3. Max shocked (headlight reveal!)
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 440, 102, 18, brow_y_offset=-28)
    _draw_round_eye(d, 674, 440, 102, 18, brow_y_offset=-28)
    _add_freckles(d)
    d.ellipse((436, 616, 588, 742), fill=(48, 18, 24, 255), outline=(24, 18, 22, 255), width=18)
    d.rounded_rectangle((462, 626, 562, 656), radius=10, fill=(248, 248, 252, 255))
    _save(im, "face_max_shocked.png")

    # 4. Max crying (heartbreaking ending close-up matching wa_02!)
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 440, 98, 24, brow_y_offset=-12, tear=True)
    _draw_round_eye(d, 674, 440, 98, 24, brow_y_offset=-12, tear=True)
    _add_freckles(d)
    # Sad downturned trembling mouth
    d.arc((412, 646, 612, 748), 200, 340, fill=(32, 18, 22, 255), width=22)
    _save(im, "face_max_crying.png")

    # 5. Townsfolk NPC neutral amazed
    im = _new_rgba()
    d = ImageDraw.Draw(im)
    _draw_round_eye(d, 350, 450, 74, 24)
    _draw_round_eye(d, 674, 450, 74, 24)
    d.arc((448, 608, 576, 676), 16, 164, fill=(30, 22, 24, 255), width=18)
    _save(im, "face_npc_neutral.png")


def build_clothing_and_props() -> None:
    # Max #10 jersey (white base, cobalt shoulders/trim, bold "10")
    im = Image.new("RGB", (512, 512), (242, 244, 248))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 512, 52), fill=(36, 98, 222))
    d.rectangle((0, 466, 512, 512), fill=(36, 98, 222))
    font = _load_font(225)
    bbox = d.textbbox((0, 0), "10", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((512 - tw) // 2, (512 - th) // 2 - 18), "10", font=font, fill=(28, 86, 214))
    im.save(OUT_DIR / "jersey_max_10.png")

    # Mayor yellow sash with vertical bold "MAYOR"
    im = Image.new("RGB", (512, 512), (248, 206, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 36, 512), fill=(214, 162, 14))
    d.rectangle((476, 0, 512, 512), fill=(214, 162, 14))
    txt_img = Image.new("RGBA", (512, 160), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt_img)
    mfont = _load_font(96)
    mb = td.textbbox((0, 0), "MAYOR", font=mfont)
    td.text(((512 - (mb[2] - mb[0])) // 2, 24), "MAYOR", font=mfont, fill=(20, 20, 24, 255))
    rot = txt_img.rotate(90, expand=True).resize((260, 420), Image.Resampling.LANCZOS)
    im.paste(rot, (126, 46), rot)
    im.save(OUT_DIR / "mayor_sash.png")

    # Stitched baseball texture
    im = Image.new("RGB", (512, 512), (246, 244, 238))
    d = ImageDraw.Draw(im)
    for y in range(20, 492, 34):
        d.line([(160, y), (186, y + 18)], fill=(214, 42, 40), width=10)
        d.line([(352, y), (326, y + 18)], fill=(214, 42, 40), width=10)
    d.arc((60, -100, 260, 612), -65, 65, fill=(208, 38, 36), width=10)
    d.arc((252, -100, 452, 612), 115, 245, fill=(208, 38, 36), width=10)
    im.save(OUT_DIR / "baseball_tex.png")


if __name__ == "__main__":
    build_faces()
    build_clothing_and_props()
    print(f"GENERATED_TEXTURES dir={OUT_DIR}")
