"""Reusable Blender `bpy` PBR material, volumetric fog, and GPU render setup helpers."""

from __future__ import annotations

import math
import pathlib
from typing import Any

import bpy

from .config import MoodPreset, MoodSpec, SceneRenderConfig, get_mood_spec


def set_action_interpolation(
    id_data: Any,
    data_paths: tuple[str, ...] | str,
    interp: str,
    frame: int | None = None,
) -> None:
    """Safely set keyframe interpolation across Blender 4.x legacy actions and 5.x slotted actions."""
    ad = getattr(id_data, "animation_data", None)
    action = getattr(ad, "action", None) if ad is not None else None
    if action is None:
        return
    targets = (data_paths,) if isinstance(data_paths, str) else tuple(data_paths)

    def _apply_fcurves(fcurves: Any) -> None:
        for fc in fcurves or ():
            dp = getattr(fc, "data_path", "")
            if any(dp == t or dp.endswith(t) for t in targets):
                for kp in getattr(fc, "keyframe_points", ()):
                    if frame is None or abs(kp.co.x - frame) < 0.05:
                        kp.interpolation = interp

    # 1. Preferred Blender 4.4+/5.x slot channelbag API (guarded for shape-key/unassigned slots)
    slot = getattr(ad, "action_slot", None)
    if slot is not None:
        try:
            from bpy_extras import anim_utils

            cb = anim_utils.action_get_channelbag_for_slot(action, slot)
            if cb is not None and hasattr(cb, "fcurves"):
                _apply_fcurves(cb.fcurves)
                return
        except Exception:
            pass

    # 2. Fallback: iterate layered/slotted action channelbags
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", ()):
                for bag in getattr(strip, "channelbags", ()):
                    _apply_fcurves(getattr(bag, "fcurves", ()))
        return

    # 3. Legacy Blender 3.x / early 4.x action.fcurves
    if hasattr(action, "fcurves"):
        _apply_fcurves(action.fcurves)


def load_image_packed(path: pathlib.Path, colorspace: str = "sRGB") -> Any | None:
    """Load an image once, assign colorspace, and pack into blend data safely."""
    if not path.exists():
        return None
    img = bpy.data.images.get(path.name)
    if img is None:
        img = bpy.data.images.load(str(path))
    if hasattr(img, "colorspace_settings"):
        img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    return img


def set_bsdf_input(bsdf: Any, candidates: tuple[str, ...], value: Any) -> bool:
    """Safely assign a Principled BSDF input across Blender 3.x and 4.x socket renames."""
    for name in candidates:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return True
    return False


def _enable_cycles_optix(scene: Any, cfg: SceneRenderConfig) -> None:
    """Configure fast animation Cycles OptiX + OpenImageDenoise settings for 8 GB RTX GPUs."""
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = cfg.cycles_noise_threshold if cfg.stage == "hybrid" else cfg.adaptive_threshold
    scene.cycles.max_bounces = cfg.cycles_max_bounces
    scene.cycles.diffuse_bounces = cfg.cycles_diffuse_bounces
    scene.cycles.glossy_bounces = cfg.cycles_glossy_bounces
    scene.cycles.volume_bounces = 2 if cfg.volumetric_density > 0.0 else 0
    if hasattr(scene.cycles, "caustics_reflective"):
        scene.cycles.caustics_reflective = False
    if hasattr(scene.cycles, "caustics_refractive"):
        scene.cycles.caustics_refractive = False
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


def switch_scene_render_engine(
    scene: Any,
    target_engine: str,
    cfg: SceneRenderConfig,
) -> str:
    """Switch cleanly between BLENDER_EEVEE and CYCLES (OptiX) for hybrid per-beat segments."""
    engine_items = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    if hasattr(scene.render, "use_persistent_data"):
        scene.render.use_persistent_data = cfg.use_persistent_data

    if target_engine in ("preview", "eevee_raytraced", "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engine_items else "BLENDER_EEVEE"
        scene.render.engine = engine
        eevee = getattr(scene, "eevee", None)
        if eevee is not None:
            if hasattr(eevee, "taa_render_samples"):
                eevee.taa_render_samples = cfg.samples_preview if target_engine == "preview" else cfg.samples_eevee
            if hasattr(eevee, "use_raytracing"):
                eevee.use_raytracing = True
            if hasattr(eevee, "use_ssr"):
                eevee.use_ssr = True
            if hasattr(eevee, "use_shadows"):
                eevee.use_shadows = True
            if hasattr(eevee, "use_fast_gi"):
                eevee.use_fast_gi = True
            if target_engine != "preview":
                if hasattr(eevee, "shadow_ray_count"):
                    eevee.shadow_ray_count = 2
                if hasattr(eevee, "shadow_step_count"):
                    eevee.shadow_step_count = 8
        view_layers = getattr(scene, "view_layers", ())
        if len(view_layers) > 0 and hasattr(view_layers[0], "use_pass_ambient_occlusion"):
            view_layers[0].use_pass_ambient_occlusion = True
        return engine

    scene.render.engine = "CYCLES"
    scene.cycles.samples = cfg.samples_cycles_hero if cfg.stage == "hybrid" else cfg.samples_final
    _enable_cycles_optix(scene, cfg)
    return "CYCLES"


def configure_render_engine(scene: Any, cfg: SceneRenderConfig) -> str:
    """Configure EEVEE draft, Hybrid EEVEE/Cycles, or Cycles OptiX + OpenImageDenoise + AgX."""
    scene.render.resolution_x = cfg.width
    scene.render.resolution_y = cfg.height
    scene.render.resolution_percentage = 100
    scene.render.fps = cfg.fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    if hasattr(scene.render, "use_persistent_data"):
        scene.render.use_persistent_data = cfg.use_persistent_data

    # Prefer AgX filmic tone mapping cleanly; fall back to Filmic if older Blender build.
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.15

    if cfg.stage in ("preview", "eevee_raytraced", "hybrid"):
        return switch_scene_render_engine(scene, "preview" if cfg.stage == "preview" else "eevee_raytraced", cfg)

    return switch_scene_render_engine(scene, "cycles_optix", cfg)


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
        key_data.angle = math.radians(spec.sun_angle_deg)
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
        "bg_node": bg,
    }


def create_soft_matte_pbr(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float = 0.72,
    specular: float = 0.22,
    metallic: float = 0.0,
    coat: float = 0.0,
    sss_weight: float = 0.0,
    bump_type: str = "micro",
    bump_strength: float = 0.08,
    weather_amount: float = 0.14,
) -> Any:
    """Velvety soft-matte PBR shader with dual-scale weathering and bump (AO handled cleanly in compositor)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Metallic",), metallic)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), specular)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), coat)
    set_bsdf_input(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.42 if coat < 0.2 else 0.14)
    if sss_weight > 0.0:
        set_bsdf_input(bsdf, ("Subsurface Weight", "Subsurface"), sss_weight)
        set_bsdf_input(bsdf, ("Subsurface Scale",), 0.025)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1040, 0)

    macro_noise = nt.nodes.new("ShaderNodeTexNoise")
    macro_noise.location = (-800, 180)
    macro_noise.inputs["Scale"].default_value = 3.2 if bump_type not in ("asphalt", "grass") else 1.15
    macro_noise.inputs["Detail"].default_value = 6.0
    macro_noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], macro_noise.inputs["Vector"])

    dark_rgba = (
        max(0.0, rgba[0] * (1.0 - weather_amount)),
        max(0.0, rgba[1] * (1.0 - weather_amount)),
        max(0.0, rgba[2] * (1.0 - weather_amount * 0.92)),
        1.0,
    )
    light_rgba = (
        min(1.0, rgba[0] * (1.0 + weather_amount * 0.48)),
        min(1.0, rgba[1] * (1.0 + weather_amount * 0.48)),
        min(1.0, rgba[2] * (1.0 + weather_amount * 0.45)),
        1.0,
    )

    ramp_col = nt.nodes.new("ShaderNodeValToRGB")
    ramp_col.location = (-520, 200)
    ramp_col.color_ramp.elements[0].position = 0.30
    ramp_col.color_ramp.elements[0].color = dark_rgba
    ramp_col.color_ramp.elements[1].position = 0.72
    ramp_col.color_ramp.elements[1].color = light_rgba
    nt.links.new(macro_noise.outputs["Fac"], ramp_col.inputs["Fac"])
    nt.links.new(ramp_col.outputs["Color"], bsdf.inputs["Base Color"])

    ramp_r = nt.nodes.new("ShaderNodeValToRGB")
    ramp_r.location = (-360, -10)
    ramp_r.color_ramp.elements[0].position = 0.28
    ramp_r.color_ramp.elements[0].color = (max(0.18, roughness - 0.11),) * 3 + (1.0,)
    ramp_r.color_ramp.elements[1].position = 0.74
    ramp_r.color_ramp.elements[1].color = (min(0.98, roughness + 0.10),) * 3 + (1.0,)
    nt.links.new(macro_noise.outputs["Fac"], ramp_r.inputs["Fac"])
    nt.links.new(ramp_r.outputs["Color"], bsdf.inputs["Roughness"])

    if bump_strength > 0.0:
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.location = (-800, -180)
        nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

        if bump_type == "siding":
            wave = nt.nodes.new("ShaderNodeTexWave")
            wave.location = (-560, -180)
            wave.wave_type = "BANDS"
            wave.bands_direction = "Z"
            wave.wave_profile = "SAW"
            wave.inputs["Scale"].default_value = 4.6
            wave.inputs["Distortion"].default_value = 0.22
            nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
            height_out = wave.outputs["Fac"]
        elif bump_type == "shingle":
            brick = nt.nodes.new("ShaderNodeTexBrick")
            brick.location = (-560, -180)
            brick.inputs["Scale"].default_value = 6.0
            brick.inputs["Mortar Size"].default_value = 0.04
            brick.inputs["Mortar Smooth"].default_value = 0.25
            brick.inputs["Color1"].default_value = (0.35, 0.35, 0.35, 1.0)
            brick.inputs["Color2"].default_value = (0.85, 0.85, 0.85, 1.0)
            nt.links.new(mapping.outputs["Vector"], brick.inputs["Vector"])
            height_out = brick.outputs["Fac"]
        elif bump_type == "fabric":
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.location = (-560, -180)
            noise.inputs["Scale"].default_value = 72.0
            noise.inputs["Detail"].default_value = 5.0
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            height_out = noise.outputs["Fac"]
        elif bump_type == "hair":
            mapping.inputs["Scale"].default_value = (8.0, 8.0, 1.6)
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.location = (-560, -180)
            noise.inputs["Scale"].default_value = 18.0
            noise.inputs["Detail"].default_value = 4.0
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            height_out = noise.outputs["Fac"]
        elif bump_type == "bark":
            mapping.inputs["Scale"].default_value = (6.0, 6.0, 0.85)
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.location = (-560, -180)
            noise.inputs["Scale"].default_value = 12.0
            noise.inputs["Detail"].default_value = 7.0
            noise.inputs["Roughness"].default_value = 0.72
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            height_out = noise.outputs["Fac"]
        elif bump_type == "asphalt":
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.location = (-560, -180)
            noise.inputs["Scale"].default_value = 54.0
            noise.inputs["Detail"].default_value = 10.0
            noise.inputs["Roughness"].default_value = 0.74
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            height_out = noise.outputs["Fac"]
        elif bump_type == "grass":
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.location = (-560, -180)
            noise.inputs["Scale"].default_value = 32.0
            noise.inputs["Detail"].default_value = 8.0
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            height_out = noise.outputs["Fac"]
        else:
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.location = (-560, -180)
            noise.inputs["Scale"].default_value = 26.0
            noise.inputs["Detail"].default_value = 5.0
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            height_out = noise.outputs["Fac"]

        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-180, -180)
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.015
        nt.links.new(height_out, bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def create_textured_matte_pbr(
    name: str,
    img_path: pathlib.Path,
    fallback_rgba: tuple[float, float, float, float],
    roughness: float = 0.72,
    specular: float = 0.20,
    coat: float = 0.0,
    bump_strength: float = 0.06,
    vertical_plane: str = "XZ",
    emission_strength: float = 0.0,
    use_uv: bool = False,
    uv_scale: tuple[float, float, float] | None = None,
) -> Any:
    """Textured matte/satin PBR shader (jerseys, MAYOR sash, blinds windows, road asphalt) without per-shader AO."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), roughness)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), specular)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), coat)
    set_bsdf_input(bsdf, ("Base Color",), fallback_rgba)

    img = load_image_packed(img_path, "sRGB")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-980, 0)
    if img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-360, 120)
        tex.image = img
        tex.interpolation = "Linear"
        if use_uv:
            vec_sock = tc.outputs["UV"]
            if uv_scale is not None:
                mp = nt.nodes.new("ShaderNodeMapping")
                mp.location = (-640, 120)
                mp.inputs["Scale"].default_value = uv_scale
                nt.links.new(vec_sock, mp.inputs["Vector"])
                vec_sock = mp.outputs["Vector"]
            nt.links.new(vec_sock, tex.inputs["Vector"])
        else:
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            sep.location = (-780, 120)
            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            comb.location = (-580, 120)
            nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
            if vertical_plane == "XZ":
                nt.links.new(sep.outputs["X"], comb.inputs["X"])
                nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
            elif vertical_plane == "YZ":
                nt.links.new(sep.outputs["Y"], comb.inputs["X"])
                nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
            else:
                nt.links.new(sep.outputs["X"], comb.inputs["X"])
                nt.links.new(sep.outputs["Y"], comb.inputs["Y"])
            nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0:
            set_bsdf_input(bsdf, ("Emission Strength",), emission_strength)
            if "Emission Color" in bsdf.inputs:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            elif "Emission" in bsdf.inputs:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission"])

    if bump_strength > 0.0:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.location = (-520, -160)
        n.inputs["Scale"].default_value = 68.0
        n.inputs["Detail"].default_value = 5.0
        b = nt.nodes.new("ShaderNodeBump")
        b.location = (-200, -160)
        b.inputs["Strength"].default_value = bump_strength
        b.inputs["Distance"].default_value = 0.01
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nt.links.new(n.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def create_face_decal_material(
    name: str,
    img_path: pathlib.Path,
    emission_fill: float = 0.09,
) -> Any:
    """Crisp matte transparent RGBA face-decal shader with gentle emission fill for dark twist legibility."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.72)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.08)
    set_bsdf_input(bsdf, ("Subsurface Weight", "Subsurface"), 0.0)
    set_bsdf_input(bsdf, ("Base Color",), (1.0, 1.0, 1.0, 1.0))

    img = load_image_packed(img_path, "sRGB")
    if img is None:
        set_bsdf_input(bsdf, ("Alpha",), 0.0)
        return mat

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-280, 40)
    tex.image = img
    tex.extension = "CLIP"
    tex.interpolation = "Linear"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if emission_fill > 0.0:
        set_bsdf_input(bsdf, ("Emission Strength",), emission_fill)
        if "Emission Color" in bsdf.inputs:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        elif "Emission" in bsdf.inputs:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission"])
    return mat


def create_glowing_sun_material(
    name: str,
    core_rgba: tuple[float, float, float, float],
    strength: float = 3.8,
) -> Any:
    """Soft mottled orange-gold emissive solar orb shader."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), core_rgba)
    set_bsdf_input(bsdf, ("Roughness",), 0.72)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-740, 0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-500, 0)
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-260, 0)
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (1.0, 0.42, 0.05, 1.0)
    ramp.color_ramp.elements[-1].position = 0.78
    ramp.color_ramp.elements[-1].color = (1.0, 0.84, 0.26, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission"])
    set_bsdf_input(bsdf, ("Emission Strength",), strength)
    return mat


def create_sky_gradient_backdrop_mat(
    name: str,
    bottom_rgba: tuple[float, float, float, float],
    mid_rgba: tuple[float, float, float, float],
    top_rgba: tuple[float, float, float, float],
    strength: float = 1.0,
) -> Any:
    """Pure emission horizon-to-zenith sky dome shader (zero sunlight glare or seam bands)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (360, 0)
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (100, 0)
    em.inputs["Strength"].default_value = strength
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-740, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-540, 0)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-280, 0)
    el0 = ramp.color_ramp.elements[0]
    el0.position = 0.14
    el0.color = bottom_rgba
    el_mid = ramp.color_ramp.elements.new(0.28)
    el_mid.color = mid_rgba
    el1 = ramp.color_ramp.elements[-1]
    el1.position = 0.48
    el1.color = top_rgba
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    # Plane is rotated +90 deg on X, so local Y points vertically upward in world space!
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


DARK_MOOD_SOFT_FILL_WATTS: dict[str, float] = {
    "midnight_headlights": 16.0,
    "neon_rooftop": 14.0,
    "moody_hangar": 18.0,
}


def attach_camera_soft_fill(
    camera_obj: Any,
    name: str = "CameraSoftFill",
    initial_energy: float = 0.0,
    color: tuple[float, float, float] = (0.86, 0.92, 1.0),
) -> Any:
    """Attach a shadowless POINT fill light to the camera so faces read cleanly in dark twists."""
    existing = bpy.data.objects.get(name)
    if existing is not None:
        return existing
    ldata = bpy.data.lights.new(name=name, type="POINT")
    ldata.color = color
    ldata.energy = initial_energy
    if hasattr(ldata, "shadow_soft_size"):
        ldata.shadow_soft_size = 0.45
    if hasattr(ldata, "use_shadow"):
        ldata.use_shadow = False
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    lobj.parent = camera_obj
    lobj.location = (0.0, 0.0, 0.25)
    bpy.context.collection.objects.link(lobj)
    return lobj


def create_tactile_fabric_material(
    name: str,
    rgba: tuple[float, float, float, float],
    texture_dir: pathlib.Path | None = None,
    sheen_weight: float = 0.88,
    roughness: float = 0.86,
) -> Any:
    """Felt/wool microfiber shader with zero clearcoat, strong sheen, and optional 1K maps."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), rgba)
    set_bsdf_input(bsdf, ("Roughness",), roughness)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.14)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), 0.0)
    set_bsdf_input(bsdf, ("Sheen Weight", "Sheen"), sheen_weight)
    set_bsdf_input(bsdf, ("Sheen Roughness",), 0.45)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-920, 0)

    loaded_map = False
    if texture_dir is not None and texture_dir.is_dir():
        albedo_p = texture_dir / "albedo.png"
        rough_p = texture_dir / "roughness.png"
        norm_p = texture_dir / "normal.png"
        if albedo_p.exists():
            img = load_image_packed(albedo_p, "sRGB")
            if img is not None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.location = (-480, 200)
                tex.image = img
                nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
                loaded_map = True
        if rough_p.exists():
            img_r = load_image_packed(rough_p, "Non-Color")
            if img_r is not None:
                tex_r = nt.nodes.new("ShaderNodeTexImage")
                tex_r.location = (-480, -40)
                tex_r.image = img_r
                nt.links.new(tc.outputs["UV"], tex_r.inputs["Vector"])
                nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
        if norm_p.exists():
            img_n = load_image_packed(norm_p, "Non-Color")
            if img_n is not None:
                tex_n = nt.nodes.new("ShaderNodeTexImage")
                tex_n.location = (-480, -280)
                tex_n.image = img_n
                nmap = nt.nodes.new("ShaderNodeNormalMap")
                nmap.location = (-180, -280)
                nmap.inputs["Strength"].default_value = 0.65
                nt.links.new(tc.outputs["UV"], tex_n.inputs["Vector"])
                nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
                nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
                loaded_map = True

    if not loaded_map:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-520, -180)
        noise.inputs["Scale"].default_value = 84.0
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.68
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-200, -180)
        bump.inputs["Strength"].default_value = 0.11
        bump.inputs["Distance"].default_value = 0.008
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def create_pixar_skin_material(
    name: str,
    rgba: tuple[float, float, float, float],
    engine: str | None = None,
) -> Any:
    """Soft matte-satin stylized skin (EEVEE-safe SSS 0.14 / Cycles 0.22, Scale 0.012)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    active_engine = engine
    if active_engine is None:
        scn = getattr(getattr(bpy, "context", None), "scene", None)
        active_engine = getattr(getattr(scn, "render", None), "engine", "BLENDER_EEVEE")
    is_cycles = str(active_engine).upper() == "CYCLES"
    sss_weight = 0.22 if is_cycles else 0.14

    mat, _nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), rgba)
    set_bsdf_input(bsdf, ("Roughness",), 0.58)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.20)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), 0.0)
    set_bsdf_input(bsdf, ("Subsurface Weight", "Subsurface"), sss_weight)
    set_bsdf_input(bsdf, ("Subsurface Scale",), 0.012)
    set_bsdf_input(bsdf, ("Subsurface Radius",), (1.0, 0.35, 0.18))
    return mat


def create_frost_wipe_glass_material(
    name: str,
    mask_image_path: pathlib.Path | None = None,
) -> Any:
    """Refractive glass with roughness driven by a grayscale wipe mask (0.02 clear / 0.48 frost)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), (0.94, 0.97, 1.0, 1.0))
    set_bsdf_input(bsdf, ("Transmission Weight", "Transmission"), 1.0)
    set_bsdf_input(bsdf, ("IOR",), 1.50)
    set_bsdf_input(bsdf, ("Roughness",), 0.48)

    if mask_image_path is not None and mask_image_path.exists():
        img = load_image_packed(mask_image_path, "Non-Color")
        if img is not None:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            tc.location = (-720, -100)
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.location = (-460, -100)
            tex.image = img
            ramp = nt.nodes.new("ShaderNodeMapRange")
            ramp.location = (-180, -100)
            ramp.inputs["From Min"].default_value = 0.0
            ramp.inputs["From Max"].default_value = 1.0
            ramp.inputs["To Min"].default_value = 0.02
            ramp.inputs["To Max"].default_value = 0.48
            nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
            nt.links.new(tex.outputs["Color"], ramp.inputs["Value"])
            nt.links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def create_steam_ribbon_material(name: str = "SteamRibbonMat") -> Any:
    """Lightweight alpha-faded noise ribbon shader for mug/chimney steam (zero volumetric cost)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), (0.96, 0.97, 1.0, 1.0))
    set_bsdf_input(bsdf, ("Roughness",), 0.92)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.0)
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.95, 0.96, 1.0, 1.0)
    set_bsdf_input(bsdf, ("Emission Strength",), 0.35)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-860, -120)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-660, -240)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-660, -40)
    noise.inputs["Scale"].default_value = 4.2
    noise.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])

    # Soft vertical fade: opaque mid-ribbon, fading cleanly at bottom/top
    fade_ramp = nt.nodes.new("ShaderNodeValToRGB")
    fade_ramp.location = (-400, -240)
    fade_ramp.color_ramp.elements[0].position = 0.0
    fade_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    el_mid = fade_ramp.color_ramp.elements.new(0.35)
    el_mid.color = (0.45, 0.45, 0.45, 1.0)
    fade_ramp.color_ramp.elements[-1].position = 1.0
    fade_ramp.color_ramp.elements[-1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(sep.outputs["Y"], fade_ramp.inputs["Fac"])

    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"
    mult.location = (-160, -120)
    nt.links.new(noise.outputs["Fac"], mult.inputs[0])
    nt.links.new(fade_ramp.outputs["Color"], mult.inputs[1])
    nt.links.new(mult.outputs["Value"], bsdf.inputs["Alpha"])
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = "BLEND"
        except Exception:
            pass
    return mat


def apply_mood_timeline_switches(
    scene: Any,
    mood_rig: dict[str, Any],
    switches: list[tuple[int, MoodPreset]],
    camera_soft_fill: Any | None = None,
) -> None:
    """Keyframe instant CONSTANT sky, exposure, key/fill/rim, and CameraSoftFill switches."""
    if not switches:
        return
    bg = mood_rig.get("bg_node")
    key_obj = mood_rig.get("key")
    fill_obj = mood_rig.get("fill")
    rim_obj = mood_rig.get("rim")
    soft_fill = camera_soft_fill if camera_soft_fill is not None else mood_rig.get("camera_soft_fill")
    world_nt = scene.world.node_tree if scene.world and scene.world.use_nodes else None

    for frame, mood_name in switches:
        spec = get_mood_spec(mood_name)
        if bg is not None:
            if world_nt is not None and bg.inputs["Color"].is_linked:
                for lnk in list(bg.inputs["Color"].links):
                    world_nt.links.remove(lnk)
            bg.inputs["Color"].default_value = spec.sky_color_rgba
            bg.inputs["Color"].keyframe_insert(data_path="default_value", frame=frame)
            bg.inputs["Strength"].default_value = spec.world_strength
            bg.inputs["Strength"].keyframe_insert(data_path="default_value", frame=frame)
        scene.view_settings.exposure = spec.exposure
        scene.view_settings.keyframe_insert(data_path="exposure", frame=frame)
        for obj, energy, col in (
            (key_obj, spec.key_energy, spec.key_color),
            (fill_obj, spec.fill_energy, spec.fill_color),
            (rim_obj, spec.rim_energy, spec.rim_color),
        ):
            if obj is not None and getattr(obj, "data", None) is not None:
                obj.data.energy = energy
                obj.data.color = col
                obj.data.keyframe_insert(data_path="energy", frame=frame)
                obj.data.keyframe_insert(data_path="color", frame=frame)
                if obj is key_obj and hasattr(obj.data, "use_shadow"):
                    obj.data.use_shadow = spec.mood != "midnight_headlights"
                    obj.data.keyframe_insert(data_path="use_shadow", frame=frame)
        if soft_fill is not None and getattr(soft_fill, "data", None) is not None:
            soft_fill.data.energy = DARK_MOOD_SOFT_FILL_WATTS.get(spec.mood, 0.0)
            soft_fill.data.keyframe_insert(data_path="energy", frame=frame)

    if world_nt is not None:
        set_action_interpolation(world_nt, ("default_value",), "CONSTANT")
    set_action_interpolation(scene, ("view_settings.exposure",), "CONSTANT")
    for obj in (key_obj, fill_obj, rim_obj):
        if obj is not None and getattr(obj, "data", None) is not None:
            set_action_interpolation(obj.data, ("energy", "color", "use_shadow"), "CONSTANT")
    if soft_fill is not None and getattr(soft_fill, "data", None) is not None:
        set_action_interpolation(soft_fill.data, ("energy",), "CONSTANT")
