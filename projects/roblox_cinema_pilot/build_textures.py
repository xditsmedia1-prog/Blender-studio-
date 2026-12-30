"""Generate crisp supersampled 512px Roblox 2D HD face decals, clothing, studs, and neon city textures."""
from __future__ import annotations

import math
import pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = pathlib.Path(__file__).resolve().parent / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _new_canvas(size: int = 1024, rgba: tuple[int, int, int, int] = (0, 0, 0, 0)) -> Image.Image:
    return Image.new("RGBA", (size, size), rgba)


def _save_down(img: Image.Image, name: str, out_size: int = 512) -> None:
    resized = img.resize((out_size, out_size), Image.Resampling.LANCZOS)
    resized.save(OUT_DIR / name)


def _draw_eye(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    w: int,
    h: int,
    iris_rgb: tuple[int, int, int],
    iris_bright: tuple[int, int, int],
    pupil_scale: float = 0.48,
    lid_drop: float = 0.0,
    glow: bool = False,
) -> None:
    x0, y0, x1, y1 = cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2
    if glow:
        draw.rounded_rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 8), radius=w // 3, fill=(*iris_bright, 110))
        draw.rounded_rectangle((x0, y0, x1, y1), radius=w // 3, fill=(*iris_rgb, 255))
        inner = max(12, int(w * 0.45))
        draw.ellipse((cx - inner // 2, cy - inner // 3, cx + inner // 2, cy + inner // 3), fill=(225, 255, 255, 255))
        return

    # Crisp dark outline + bright sclera
    draw.rounded_rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 8), radius=int(h * 0.36), fill=(18, 20, 28, 255))
    draw.rounded_rectangle((x0, y0, x1, y1), radius=int(h * 0.32), fill=(246, 248, 252, 255))

    # Subtle upper sclera shadow
    draw.rounded_rectangle((x0, y0, x1, y0 + int(h * 0.28)), radius=int(h * 0.16), fill=(208, 218, 235, 255))

    # Layered vibrant iris
    ir_w = int(w * 0.62)
    ir_h = int(h * 0.78)
    ix0, iy0 = cx - ir_w // 2, cy - ir_h // 2 + int(h * 0.04)
    ix1, iy1 = cx + ir_w // 2, cy + ir_h // 2 + int(h * 0.04)
    draw.ellipse((ix0, iy0, ix1, iy1), fill=(14, 24, 48, 255))
    draw.ellipse((ix0 + 8, iy0 + 8, ix1 - 8, iy1 - 8), fill=(*iris_rgb, 255))
    draw.ellipse(
        (ix0 + int(ir_w * 0.18), cy + int(h * 0.02), ix1 - int(ir_w * 0.18), iy1 - 10),
        fill=(*iris_bright, 255),
    )

    # Crisp pupil
    pw = max(14, int(ir_w * pupil_scale))
    ph = max(14, int(ir_h * pupil_scale))
    draw.ellipse((cx - pw // 2, cy - ph // 2 + int(h * 0.02), cx + pw // 2, cy + ph // 2 + int(h * 0.02)), fill=(12, 14, 22, 255))

    # Twin anime/Roblox catchlights
    draw.ellipse((cx - int(ir_w * 0.30), cy - int(ir_h * 0.26), cx - int(ir_w * 0.04), cy - int(ir_h * 0.02)), fill=(255, 255, 255, 255))
    draw.ellipse((cx + int(ir_w * 0.12), cy + int(ir_h * 0.14), cx + int(ir_w * 0.26), cy + int(ir_h * 0.28)), fill=(255, 255, 255, 235))

    # Heavy stylized upper lash
    lash_y = y0 + int(h * lid_drop)
    draw.rounded_rectangle((x0 - 12, y0 - 16, x1 + 12, lash_y + 20), radius=14, fill=(18, 20, 28, 255))


def build_face_decals() -> None:
    # Hero eyes coordinates on 1024x1024 decal plane
    lx, rx, ey = 330, 694, 460
    iris_main = (46, 134, 240)
    iris_glow = (128, 220, 255)

    # 1. Neutral
    im = _new_canvas()
    d = ImageDraw.Draw(im)
    _draw_eye(d, lx, ey, 162, 178, iris_main, iris_glow, 0.50, 0.04)
    _draw_eye(d, rx, ey, 162, 178, iris_main, iris_glow, 0.50, 0.04)
    d.polygon([(235, 315), (425, 305), (425, 336), (235, 344)], fill=(24, 24, 34, 255))
    d.polygon([(599, 305), (789, 315), (789, 344), (599, 336)], fill=(24, 24, 34, 255))
    d.arc((430, 600, 594, 675), 18, 162, fill=(24, 20, 26, 255), width=20)
    _save_down(im, "face_hero_neutral.png")

    # 2. Determined (angled brows + confident tight smirk)
    im = _new_canvas()
    d = ImageDraw.Draw(im)
    _draw_eye(d, lx, ey, 166, 152, iris_main, iris_glow, 0.46, 0.14)
    _draw_eye(d, rx, ey, 166, 152, iris_main, iris_glow, 0.46, 0.14)
    d.polygon([(220, 286), (432, 340), (424, 376), (218, 326)], fill=(22, 22, 32, 255))
    d.polygon([(804, 286), (592, 340), (600, 376), (806, 326)], fill=(22, 22, 32, 255))
    d.line([(425, 650), (545, 656), (620, 622)], fill=(24, 20, 28, 255), width=22, joint="curve")
    _save_down(im, "face_hero_determined.png")

    # 3. Curious (one raised brow, slightly wider eyes)
    im = _new_canvas()
    d = ImageDraw.Draw(im)
    _draw_eye(d, lx, ey, 170, 192, iris_main, iris_glow, 0.44, 0.0)
    _draw_eye(d, rx, ey, 170, 192, iris_main, iris_glow, 0.44, 0.0)
    d.polygon([(235, 315), (425, 290), (425, 324), (235, 346)], fill=(22, 22, 32, 255))
    d.polygon([(599, 255), (789, 282), (789, 314), (599, 292)], fill=(22, 22, 32, 255))
    d.ellipse((468, 616, 556, 682), outline=(24, 20, 28, 255), width=20)
    _save_down(im, "face_hero_curious.png")

    # 4. Shocked (giant wide eyes, tiny pupils, high brows, open gasp with teeth!)
    im = _new_canvas()
    d = ImageDraw.Draw(im)
    _draw_eye(d, lx, ey - 10, 192, 228, (60, 175, 255), (190, 244, 255), 0.24, 0.0)
    _draw_eye(d, rx, ey - 10, 192, 228, (60, 175, 255), (190, 244, 255), 0.24, 0.0)
    # Sweat drop accent for expressive Roblox anime panic
    d.polygon([(830, 310), (866, 392), (830, 422), (794, 392)], fill=(120, 215, 255, 240))
    d.polygon([(220, 255), (415, 215), (420, 248), (225, 288)], fill=(22, 22, 32, 255))
    d.polygon([(804, 255), (609, 215), (604, 248), (799, 288)], fill=(22, 22, 32, 255))
    d.rounded_rectangle((420, 610, 604, 756), radius=54, fill=(44, 18, 26, 255), outline=(20, 16, 22, 255), width=20)
    d.rounded_rectangle((444, 624, 580, 662), radius=12, fill=(246, 248, 252, 255))
    d.ellipse((456, 706, 568, 748), fill=(215, 76, 90, 255))
    _save_down(im, "face_hero_shocked.png")

    # 5. Blink
    im = _new_canvas()
    d = ImageDraw.Draw(im)
    d.arc((245, 440, 415, 510), 10, 170, fill=(20, 20, 28, 255), width=28)
    d.arc((609, 440, 779, 510), 10, 170, fill=(20, 20, 28, 255), width=28)
    d.polygon([(235, 345), (425, 355), (425, 384), (235, 376)], fill=(22, 22, 32, 255))
    d.polygon([(599, 355), (789, 345), (789, 376), (599, 384)], fill=(22, 22, 32, 255))
    d.line([(445, 650), (579, 646)], fill=(24, 20, 28, 255), width=20)
    _save_down(im, "face_hero_blink.png")

    # 6. Shadow Boss Menacing (glowing emerald-cyan slit eyes + eerie grin)
    im = _new_canvas()
    d = ImageDraw.Draw(im)
    _draw_eye(d, lx, ey + 10, 150, 66, (16, 245, 195), (160, 255, 240), glow=True)
    _draw_eye(d, rx, ey + 10, 150, 66, (16, 245, 195), (160, 255, 240), glow=True)
    d.polygon([(225, 330), (432, 396), (422, 424), (218, 366)], fill=(8, 14, 20, 255))
    d.polygon([(799, 330), (592, 396), (602, 424), (806, 366)], fill=(8, 14, 20, 255))
    d.arc((368, 560, 656, 704), 12, 168, fill=(14, 245, 195, 245), width=24)
    _save_down(im, "face_boss_menacing.png")


def build_clothing_textures() -> None:
    # Hero techwear jacket/hoodie
    im = Image.new("RGB", (512, 512), (42, 48, 64))
    arr = np.array(im, dtype=np.int16)
    rng = np.random.default_rng(7)
    weave = rng.integers(-6, 7, size=(512, 512, 1))
    arr = np.clip(arr + weave, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr)
    d = ImageDraw.Draw(im)
    # Bright cobalt chest panel + racing stripe + amber accents
    d.rectangle((0, 0, 512, 125), fill=(32, 108, 224))
    d.rectangle((0, 118, 512, 134), fill=(255, 178, 56))
    d.rectangle((246, 0, 266, 512), fill=(28, 32, 42))
    d.line([(256, 0), (256, 512)], fill=(185, 196, 214), width=4)
    # Zipper pull & collar
    d.rectangle((246, 48, 266, 86), fill=(255, 190, 72))
    d.polygon([(180, 0), (256, 94), (332, 0)], fill=(235, 238, 244))
    # Side pockets & stitching
    d.rounded_rectangle((66, 300, 198, 412), radius=14, outline=(74, 86, 112), width=6)
    d.rounded_rectangle((314, 300, 446, 412), radius=14, outline=(74, 86, 112), width=6)
    d.rectangle((0, 466, 512, 512), fill=(28, 32, 44))
    d.rectangle((0, 460, 512, 468), fill=(52, 148, 245))
    im.save(OUT_DIR / "shirt_hero_front.png")

    # Boss pinstripe suit
    im = Image.new("RGB", (512, 512), (20, 24, 34))
    d = ImageDraw.Draw(im)
    for x in range(0, 512, 24):
        d.line([(x, 0), (x, 512)], fill=(34, 42, 58), width=2)
    # Crisp white shirt V + glowing emerald-cyan tie
    d.polygon([(176, 0), (256, 275), (336, 0)], fill=(232, 238, 246))
    d.polygon([(236, 12), (276, 12), (266, 62), (246, 62)], fill=(20, 224, 178))
    d.polygon([(244, 62), (268, 62), (284, 245), (256, 278), (228, 245)], fill=(18, 212, 168))
    # Lapels + glowing pocket square
    d.polygon([(136, 0), (192, 0), (256, 290), (156, 200)], fill=(32, 38, 52), outline=(64, 78, 102), width=4)
    d.polygon([(376, 0), (320, 0), (256, 290), (356, 200)], fill=(32, 38, 52), outline=(64, 78, 102), width=4)
    d.polygon([(328, 176), (398, 176), (382, 140), (344, 152)], fill=(22, 235, 190))
    d.ellipse((248, 340, 264, 356), fill=(110, 126, 152))
    d.ellipse((248, 405, 264, 421), fill=(110, 126, 152))
    im.save(OUT_DIR / "shirt_boss_front.png")

    # Dark pants with seam & belt
    im = Image.new("RGB", (512, 512), (28, 32, 42))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 512, 44), fill=(16, 18, 24))
    d.rectangle((220, 6, 292, 38), fill=(195, 170, 96))
    d.line([(256, 44), (256, 512)], fill=(18, 20, 28), width=10)
    d.rectangle((0, 468, 512, 512), fill=(22, 24, 32))
    im.save(OUT_DIR / "pants_dark.png")


def build_rooftop_textures() -> None:
    size = 512
    cells = 8
    step = size // cells
    albedo = Image.new("RGB", (size, size), (42, 48, 62))
    bump = Image.new("L", (size, size), 110)
    da = ImageDraw.Draw(albedo)
    db = ImageDraw.Draw(bump)

    # Tile seams + iconic raised beveled Roblox studs
    for gy in range(cells):
        for gx in range(cells):
            x0, y0 = gx * step, gy * step
            x1, y1 = x0 + step, y0 + step
            tone = 40 + ((gx + gy) % 2) * 5
            da.rectangle((x0, y0, x1, y1), fill=(tone, tone + 6, tone + 18), outline=(24, 28, 38), width=3)
            cx, cy = x0 + step // 2, y0 + step // 2
            r = step // 4
            db.ellipse((cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4), fill=150)
            db.ellipse((cx - r, cy - r, cx + r, cy + r), fill=235)
            da.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(tone + 10, tone + 16, tone + 28), outline=(26, 32, 46), width=2)

    bump = bump.filter(ImageFilter.GaussianBlur(radius=1.5))

    # Puddle roughness variation (low roughness wet puddles reflect neon lights!)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    wave = (
        np.sin(xx * math.pi * 2.0 * 1.0 + 0.4) * np.cos(yy * math.pi * 2.0 * 1.0 - 0.6)
        + 0.45 * np.sin((xx + yy) * math.pi * 4.0)
        + 0.25 * np.cos((xx * 3.0 - yy * 2.0) * math.pi * 2.0)
    )
    rough = np.clip(0.36 + 0.34 * wave, 0.05, 0.62)
    rough_img = Image.fromarray((rough * 255).astype(np.uint8), mode="L")

    albedo.save(OUT_DIR / "rooftop_studs_albedo.png")
    bump.save(OUT_DIR / "rooftop_studs_bump.png")
    rough_img.save(OUT_DIR / "rooftop_studs_rough.png")

    # Glowing neon sign: SECTOR 07 / LOCKED (centered inside frame)
    sign = Image.new("RGB", (512, 256), (12, 16, 26))
    ds = ImageDraw.Draw(sign)
    for sx in range(14, 496, 48):
        ds.polygon([(sx, 204), (sx + 24, 204), (min(498, sx + 40), 236), (sx + 16, 236)], fill=(255, 186, 40))
    ds.rectangle((10, 10, 502, 246), outline=(255, 58, 72), width=10)
    try:
        font_lg = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 72)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 44)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()
    ds.text((256, 78), "SECTOR 07", fill=(255, 92, 96), font=font_lg, anchor="mm")
    ds.text((256, 152), "LOCKED", fill=(92, 242, 255), font=font_sm, anchor="mm")
    sign.save(OUT_DIR / "neon_sign_vault.png")

    # Distant skyscraper window grid
    win = Image.new("RGB", (512, 512), (8, 12, 24))
    dw = ImageDraw.Draw(win)
    rng = np.random.default_rng(42)
    palette = [(255, 198, 106), (72, 218, 255), (140, 184, 255), (255, 96, 120)]
    for row in range(16):
        for col in range(10):
            if rng.random() < 0.34:
                c = palette[int(rng.integers(0, len(palette)))]
                x0 = col * 50 + 10
                y0 = row * 31 + 8
                dw.rectangle((x0, y0, x0 + 30, y0 + 18), fill=c)
    win.save(OUT_DIR / "city_windows.png")


if __name__ == "__main__":
    build_face_decals()
    build_clothing_textures()
    build_rooftop_textures()
    print(f"ROBLOX_TEXTURES_DONE dir={OUT_DIR}")
