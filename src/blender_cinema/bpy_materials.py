"""Reusable Blender `bpy` PBR material, volumetric fog, and GPU render setup helpers."""

from __future__ import annotations

import math
from typing import Any

import bpy

from .config import MoodPreset, MoodSpec, SceneRenderConfig, get_mood_spec


def set_bsdf_input(bsdf: Any, candidates: tuple[str, ...], value: Any) -> bool:
    """Safely assign a Principled BSDF input across Blender 3.x and 4.x socket renames."""
    for name in candidates:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return True
    return False


def configure_render_engine(scene: Any, cfg: SceneRenderConfig) -> str:
    """Configure EEVEE draft or Cycles OptiX + OpenImageDenoise + AgX color management."""
    scene.render.resolution_x = cfg.width
    scene.render.resolution_y = cfg.height
    scene.render.resolution_percentage = 100
    scene.render.fps = cfg.fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"

    # Prefer AgX filmic tone mapping cleanly; fall back to Filmic if older Blender build.
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.15

    engine_items = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}

    if cfg.stage == "preview":
        engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engine_items else "BLENDER_EEVEE"
        scene.render.engine = engine
        eevee = getattr(scene, "eevee", None)
        if eevee is not None:
            if hasattr(eevee, "taa_render_samples"):
                eevee.taa_render_samples = cfg.samples_preview
            if hasattr(eevee, "use_raytracing"):
                eevee.use_raytracing = True
            if hasattr(eevee, "use_ssr"):
                eevee.use_ssr = True
        return engine

    scene.render.engine = "CYCLES"
    scene.cycles.samples = cfg.samples_final
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = cfg.adaptive_threshold
    scene.cycles.max_bounces = cfg.max_bounces
    scene.cycles.volume_bounces = 2
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass

    if cfg.use_optix:
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            gpu_enabled = False
            for dev in prefs.devices:
                if dev.type in ("OPTIX", "CUDA"):
                    dev.use = True
                    gpu_enabled = True
            if gpu_enabled:
                scene.cycles.device = "GPU"
        except Exception:
            pass
    return "CYCLES"


def _new_principled_material(name: str) -> tuple[Any, Any, Any]:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def create_wet_concrete_puddle_material(name: str = "WetConcreteBay") -> Any:
    """Create dark industrial concrete with organic mirror-like rainwater puddles."""
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Metallic",), 0.0)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.55)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-780, 0)

    # Large-scale puddle mask
    noise_puddle = nt.nodes.new("ShaderNodeTexNoise")
    noise_puddle.location = (-540, 120)
    noise_puddle.inputs["Scale"].default_value = 1.65
    noise_puddle.inputs["Detail"].default_value = 6.0
    noise_puddle.inputs["Roughness"].default_value = 0.58

    ramp_rough = nt.nodes.new("ShaderNodeValToRGB")
    ramp_rough.location = (-280, 120)
    ramp_rough.color_ramp.elements[0].position = 0.44
    ramp_rough.color_ramp.elements[0].color = (0.04, 0.04, 0.04, 1.0)  # wet puddle mirror
    ramp_rough.color_ramp.elements[1].position = 0.56
    ramp_rough.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1.0)  # damp stone

    ramp_base = nt.nodes.new("ShaderNodeValToRGB")
    ramp_base.location = (-280, 340)
    ramp_base.color_ramp.elements[0].position = 0.44
    ramp_base.color_ramp.elements[0].color = (0.025, 0.03, 0.038, 1.0)
    ramp_base.color_ramp.elements[1].position = 0.56
    ramp_base.color_ramp.elements[1].color = (0.075, 0.082, 0.092, 1.0)

    # Fine aggregate surface bump damped inside puddles
    noise_grain = nt.nodes.new("ShaderNodeTexNoise")
    noise_grain.location = (-540, -180)
    noise_grain.inputs["Scale"].default_value = 28.0
    noise_grain.inputs["Detail"].default_value = 8.0

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-160, -180)
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.015

    nt.links.new(tex_coord.outputs["Object"], noise_puddle.inputs["Vector"])
    nt.links.new(tex_coord.outputs["Object"], noise_grain.inputs["Vector"])
    nt.links.new(noise_puddle.outputs["Fac"], ramp_rough.inputs["Fac"])
    nt.links.new(noise_puddle.outputs["Fac"], ramp_base.inputs["Fac"])
    nt.links.new(ramp_base.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ramp_rough.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(noise_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def create_brushed_metal_material(
    name: str,
    base_rgba: tuple[float, float, float, float] = (0.42, 0.46, 0.52, 1.0),
    roughness: float = 0.28,
    anisotropic: float = 0.45,
) -> Any:
    """Create machined anisotropic brushed metal with subtle micro-wear roughness variation."""
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), base_rgba)
    set_bsdf_input(bsdf, ("Metallic",), 1.0)
    set_bsdf_input(bsdf, ("Anisotropic",), anisotropic)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-680, -80)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-480, -80)
    mapping.inputs["Scale"].default_value = (1.0, 26.0, 1.0)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-280, -80)
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 6.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-90, -80)
    ramp.color_ramp.elements[0].color = (max(0.06, roughness - 0.08),) * 3 + (1.0,)
    ramp.color_ramp.elements[1].color = (min(0.85, roughness + 0.12),) * 3 + (1.0,)

    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Roughness"])
    return mat


def create_sapphire_glass_material(name: str = "SapphireInspectionGlass") -> Any:
    """Refractive inspection glass collar engineered for Cycles transmission."""
    mat, _nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), (0.86, 0.95, 1.0, 1.0))
    set_bsdf_input(bsdf, ("Metallic",), 0.0)
    set_bsdf_input(bsdf, ("Roughness",), 0.03)
    set_bsdf_input(bsdf, ("IOR",), 1.76)
    set_bsdf_input(bsdf, ("Transmission Weight", "Transmission"), 1.0)
    return mat


def create_emissive_material(
    name: str,
    color_rgba: tuple[float, float, float, float],
    strength: float = 16.0,
) -> Any:
    """Clean HDR emissive material for turbine plasma core and hangar light strips."""
    mat, _nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), color_rgba)
    set_bsdf_input(bsdf, ("Emission Color", "Emission"), color_rgba)
    set_bsdf_input(bsdf, ("Emission Strength",), strength)
    return mat


def create_volumetric_hangar_domain(density: float = 0.018) -> Any:
    """Create a bounded volumetric mist cube enclosing the test bay for light shafts."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 3.2))
    vol_obj = bpy.context.active_object
    vol_obj.name = "HangarVolumetricDomain"
    vol_obj.scale = (20.0, 26.0, 9.0)
    vol_obj.display_type = "WIRE"

    mat = bpy.data.materials.new(name="HangarVolumetricMist")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (320, 0)
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.location = (40, 0)
    vol.inputs["Color"].default_value = (0.72, 0.84, 0.98, 1.0)
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = 0.56
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    vol_obj.data.materials.append(mat)
    return vol_obj


def create_stylized_diffuse_material(
    name: str,
    base_rgba: tuple[float, float, float, float],
    roughness: float = 0.72,
    specular: float = 0.25,
    subsurface_weight: float = 0.0,
) -> Any:
    """Create a vibrant matte/pastel or clay-like Principled material for explainer scenes."""
    mat, _nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), base_rgba)
    set_bsdf_input(bsdf, ("Metallic",), 0.0)
    set_bsdf_input(bsdf, ("Roughness",), roughness)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), specular)
    if subsurface_weight > 0.0:
        set_bsdf_input(bsdf, ("Subsurface Weight", "Subsurface"), subsurface_weight)
    return mat


def create_pixel_art_sky_image(
    name: str,
    width: int = 160,
    height: int = 120,
    palette: str = "sunset",
) -> Any:
    """Generate a crisp pixel-art sky & layered cloud image datablock for Closest sampling."""
    existing = bpy.data.images.get(name)
    if existing is not None:
        bpy.data.images.remove(existing)

    img = bpy.data.images.new(name=name, width=width, height=height, alpha=False)
    pixels: list[float] = [0.0] * (width * height * 4)

    if palette == "sunset":
        sky_top = (0.76, 0.34, 0.24)
        sky_bot = (0.98, 0.72, 0.42)
        cloud_lit = (1.0, 0.90, 0.74)
        cloud_mid = (0.96, 0.58, 0.38)
        cloud_shd = (0.72, 0.36, 0.30)
    else:
        sky_top = (0.06, 0.34, 0.88)
        sky_bot = (0.28, 0.68, 0.98)
        cloud_lit = (0.98, 0.99, 1.0)
        cloud_mid = (0.82, 0.90, 0.98)
        cloud_shd = (0.54, 0.72, 0.92)

    clouds = (
        (0.24, 0.42, 0.14, 0.07),
        (0.32, 0.45, 0.10, 0.06),
        (0.68, 0.56, 0.18, 0.08),
        (0.76, 0.59, 0.12, 0.06),
        (0.46, 0.76, 0.12, 0.05),
        (0.18, 0.22, 0.11, 0.05),
    )

    for y in range(height):
        v = y / max(1, height - 1)
        # Stepped sky gradient (quantized to 12 bands for pixel-art feel)
        qv = int(v * 12.0) / 12.0
        base_r = sky_bot[0] + (sky_top[0] - sky_bot[0]) * qv
        base_g = sky_bot[1] + (sky_top[1] - sky_bot[1]) * qv
        base_b = sky_bot[2] + (sky_top[2] - sky_bot[2]) * qv

        for x in range(width):
            u = x / max(1, width - 1)
            r, g, b = base_r, base_g, base_b
            for cx, cy, rx, ry in clouds:
                dx = (u - cx) / rx
                dy = (v - cy) / ry
                d2 = dx * dx + dy * dy
                if d2 < 1.0:
                    if dy > 0.18:
                        r, g, b = cloud_lit
                    elif dy > -0.25:
                        r, g, b = cloud_mid
                    else:
                        r, g, b = cloud_shd
                    break
            idx = (y * width + x) * 4
            pixels[idx : idx + 4] = [r, g, b, 1.0]

    img.pixels.foreach_set(pixels)
    img.pack()
    return img


def _new_uv_image_emissive_material(name: str, image: Any, strength: float = 1.65, vertical_plane: str = "XZ") -> Any:
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.16)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.08)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-820, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-640, 0)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    comb.location = (-460, 0)

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    if vertical_plane == "YZ":
        nt.links.new(sep.outputs["Y"], comb.inputs["X"])
        nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    else:
        nt.links.new(sep.outputs["X"], comb.inputs["X"])
        nt.links.new(sep.outputs["Z"], comb.inputs["Y"])

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-260, 40)
    tex.image = image
    tex.interpolation = "Closest"

    nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    set_bsdf_input(bsdf, ("Emission Strength",), strength)
    if "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission"])
    return mat


def create_sunset_cloud_window_material(name: str = "SunsetCloudsWindow") -> Any:
    """Create a crisp pixel-art sunset sky with warm layered clouds for narrative windows."""
    img = create_pixel_art_sky_image(f"{name}_Tex", width=180, height=140, palette="sunset")
    return _new_uv_image_emissive_material(name, img, strength=1.75, vertical_plane="XZ")


def create_desktop_crt_wallpaper_material(name: str = "ClassicCloudDesktopCRT") -> Any:
    """Create a crisp pixel-art classic blue sky + puffy white clouds monitor screen."""
    img = create_pixel_art_sky_image(f"{name}_Tex", width=128, height=96, palette="daylight")
    return _new_uv_image_emissive_material(name, img, strength=1.55, vertical_plane="YZ")


def create_mottled_carpet_material(name: str = "OfficeMottledCarpet") -> Any:
    """Create a worn brown-taupe mottled office carpet with subtle fiber grain bump."""
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.94)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.12)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-780, 0)

    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-520, 120)
    noise_macro.inputs["Scale"].default_value = 3.2
    noise_macro.inputs["Detail"].default_value = 6.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-240, 120)
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (0.14, 0.12, 0.10, 1.0)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (0.24, 0.20, 0.17, 1.0)

    noise_grain = nt.nodes.new("ShaderNodeTexNoise")
    noise_grain.location = (-520, -140)
    noise_grain.inputs["Scale"].default_value = 48.0
    noise_grain.inputs["Detail"].default_value = 4.0

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-220, -140)
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.01

    nt.links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])
    nt.links.new(tex_coord.outputs["Object"], noise_grain.inputs["Vector"])
    nt.links.new(noise_macro.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def create_brushed_desk_material(name: str = "OfficeBrushedDesk") -> Any:
    """Create cool slate-gray brushed steel/laminate desk surface that catches golden specular sheen."""
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Metallic",), 0.14)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.55)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-720, 0)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-460, 0)
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 5.0

    ramp_base = nt.nodes.new("ShaderNodeValToRGB")
    ramp_base.location = (-220, 120)
    ramp_base.color_ramp.elements[0].color = (0.24, 0.26, 0.28, 1.0)
    ramp_base.color_ramp.elements[1].color = (0.31, 0.33, 0.36, 1.0)

    ramp_rough = nt.nodes.new("ShaderNodeValToRGB")
    ramp_rough.location = (-220, -100)
    ramp_rough.color_ramp.elements[0].color = (0.32, 0.32, 0.32, 1.0)
    ramp_rough.color_ramp.elements[1].color = (0.48, 0.48, 0.48, 1.0)

    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp_base.inputs["Fac"])
    nt.links.new(noise.outputs["Fac"], ramp_rough.inputs["Fac"])
    nt.links.new(ramp_base.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ramp_rough.outputs["Color"], bsdf.inputs["Roughness"])
    return mat


def create_printed_clipboard_material(name: str = "ApprovedClipboardPaper") -> Any:
    """Generate a procedural printed form paper texture with a red APPROVED stamp."""
    img_name = f"{name}_Tex"
    existing = bpy.data.images.get(img_name)
    if existing is not None:
        bpy.data.images.remove(existing)

    w, h = 128, 160
    img = bpy.data.images.new(name=img_name, width=w, height=h, alpha=False)
    pixels: list[float] = [0.94, 0.92, 0.86, 1.0] * (w * h)

    def _fill_rect(x0: int, y0: int, x1: int, y1: int, rgb: tuple[float, float, float]) -> None:
        for yy in range(max(0, y0), min(h, y1)):
            for xx in range(max(0, x0), min(w, x1)):
                idx = (yy * w + xx) * 4
                pixels[idx : idx + 3] = rgb

    # Header bar + form grid lines
    _fill_rect(14, 134, 114, 144, (0.14, 0.16, 0.20))
    for row_y in range(52, 126, 12):
        _fill_rect(14, row_y, 114, row_y + 2, (0.62, 0.60, 0.56))
    for col_x in (14, 56, 112):
        _fill_rect(col_x, 52, col_x + 2, 126, (0.62, 0.60, 0.56))
    # Bold red APPROVED stamp box at bottom right
    _fill_rect(54, 18, 112, 42, (0.78, 0.16, 0.14))
    _fill_rect(58, 22, 108, 38, (0.94, 0.92, 0.86))
    _fill_rect(64, 27, 102, 33, (0.78, 0.16, 0.14))

    img.pixels.foreach_set(pixels)
    img.pack()

    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.86)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-520, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-260, 40)
    tex.image = img
    tex.interpolation = "Closest"
    nt.links.new(tex_coord.outputs["Generated"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def setup_mood_world_and_lighting(
    scene: Any,
    mood: MoodPreset | MoodSpec,
    focus_location: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> dict[str, Any]:
    """Configure bright sky/studio world and 3-point key/fill/rim lights for a MoodPreset."""
    spec = get_mood_spec(mood) if isinstance(mood, str) else mood

    world = scene.world
    if world is None:
        world = bpy.data.worlds.new(f"MoodWorld_{spec.mood}")
        scene.world = world
    if hasattr(world, "use_nodes"):
        world.use_nodes = True

    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (360, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (120, 0)
    bg.inputs["Strength"].default_value = spec.world_strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    if spec.world_type == "sky":
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.location = (-160, 0)
        sky_items = {e.identifier for e in bpy.types.ShaderNodeTexSky.bl_rna.properties["sky_type"].enum_items}
        if "MULTIPLE_SCATTERING" in sky_items:
            sky.sky_type = "MULTIPLE_SCATTERING"
        elif "PREETHAM" in sky_items:
            sky.sky_type = "PREETHAM"
        if hasattr(sky, "sun_elevation"):
            sky.sun_elevation = math.radians(spec.sun_elevation_deg)
        if hasattr(sky, "sun_rotation"):
            sky.sun_rotation = math.radians(spec.sun_rotation_deg)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = spec.sky_color_rgba

    # Apply tone mapping & exposure cleanly
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = spec.agx_look
    except Exception:
        pass
    scene.view_settings.exposure = spec.exposure

    # Clear target empty for aimed softboxes / directional lights
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=focus_location)
    aim_target = bpy.context.active_object
    aim_target.name = f"MoodLightTarget_{spec.mood}"

    def _aim_at_target(light_obj: Any) -> None:
        track = light_obj.constraints.new(type="TRACK_TO")
        track.target = aim_target
        track.track_axis = "TRACK_NEGATIVE_Z"
        track.up_axis = "UP_Y"

    # 1. Key Light (SUN for daylight, AREA softbox for studio/pastel, SPOT for moody)
    key_data = bpy.data.lights.new(name=f"MoodKey_{spec.mood}", type=spec.key_type)
    key_data.color = spec.key_color
    key_data.energy = spec.key_energy
    if spec.key_type == "AREA":
        key_data.size = 3.2
    elif spec.key_type == "SUN":
        key_data.angle = math.radians(2.2)
    elif spec.key_type == "SPOT":
        key_data.spot_size = math.radians(38.0)
        key_data.spot_blend = 0.45
    key_obj = bpy.data.objects.new(name=f"MoodKey_{spec.mood}", object_data=key_data)
    key_obj.location = (-3.6, -3.4, 4.4)
    bpy.context.collection.objects.link(key_obj)
    _aim_at_target(key_obj)

    # 2. Soft Fill Light
    fill_data = bpy.data.lights.new(name=f"MoodFill_{spec.mood}", type="AREA")
    fill_data.color = spec.fill_color
    fill_data.energy = spec.fill_energy
    fill_data.size = 4.5
    fill_obj = bpy.data.objects.new(name=f"MoodFill_{spec.mood}", object_data=fill_data)
    fill_obj.location = (3.8, -3.0, 2.8)
    bpy.context.collection.objects.link(fill_obj)
    _aim_at_target(fill_obj)

    # 3. Separation Rim Light
    rim_data = bpy.data.lights.new(name=f"MoodRim_{spec.mood}", type="AREA")
    rim_data.color = spec.rim_color
    rim_data.energy = spec.rim_energy
    rim_data.size = 2.8
    rim_obj = bpy.data.objects.new(name=f"MoodRim_{spec.mood}", object_data=rim_data)
    rim_obj.location = (2.4, 3.6, 3.2)
    bpy.context.collection.objects.link(rim_obj)
    _aim_at_target(rim_obj)

    return {
        "spec": spec,
        "target": aim_target,
        "key": key_obj,
        "fill": fill_obj,
        "rim": rim_obj,
    }
