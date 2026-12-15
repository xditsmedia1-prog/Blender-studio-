"""Reusable Blender `bpy` PBR material, volumetric fog, and GPU render setup helpers."""

from __future__ import annotations

from typing import Any

import bpy

from .config import SceneRenderConfig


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
