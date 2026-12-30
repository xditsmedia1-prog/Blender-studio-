"""PS1/PS2 Hybrid Retro `bpy` material builders, CRT scanlines, and compositor helpers."""

from __future__ import annotations

from typing import Any

import bpy

from .bpy_materials import _new_principled_material, set_bsdf_input
from .config import RetroRenderSpec


def apply_ps1_vertex_jitter(obj: Any, grid_size: float = 0.008) -> None:
    """Snap mesh vertices to a coarse fixed-point grid for authentic PS1/PSX geometry wobble."""
    if grid_size <= 0.0:
        return
    mesh = getattr(obj, "data", None)
    if mesh is None or not hasattr(mesh, "vertices"):
        return
    for vert in mesh.vertices:
        vert.co.x = round(vert.co.x / grid_size) * grid_size
        vert.co.y = round(vert.co.y / grid_size) * grid_size
        vert.co.z = round(vert.co.z / grid_size) * grid_size
    if hasattr(mesh, "update"):
        mesh.update()


def shade_flat(obj: Any) -> None:
    """Force crisp faceted PS1/PS2 polygons without smooth normal interpolation."""
    mesh = getattr(obj, "data", None)
    if mesh is not None and hasattr(mesh, "polygons"):
        for poly in mesh.polygons:
            poly.use_smooth = False


def _add_quantized_uv_chain(nt: Any, pixel_res: float, x_start: int = -960, y_pos: int = 0) -> Any:
    """Snap Object/UV coordinates to a coarse pixel grid for authentic 128-256px crunchy textures."""
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (x_start, y_pos)

    scale_up = nt.nodes.new("ShaderNodeVectorMath")
    scale_up.operation = "SCALE"
    scale_up.location = (x_start + 200, y_pos)
    scale_up.inputs["Scale"].default_value = pixel_res

    floor_node = nt.nodes.new("ShaderNodeVectorMath")
    floor_node.operation = "FLOOR"
    floor_node.location = (x_start + 380, y_pos)

    scale_down = nt.nodes.new("ShaderNodeVectorMath")
    scale_down.operation = "SCALE"
    scale_down.location = (x_start + 560, y_pos)
    scale_down.inputs["Scale"].default_value = 1.0 / pixel_res

    nt.links.new(tex_coord.outputs["Object"], scale_up.inputs[0])
    nt.links.new(scale_up.outputs["Vector"], floor_node.inputs[0])
    nt.links.new(floor_node.outputs["Vector"], scale_down.inputs[0])
    return scale_down.outputs["Vector"]


def _attach_grain_and_ao(
    nt: Any,
    quant_vec: Any,
    color_socket: Any,
    bsdf: Any,
    dark_rgba: tuple[float, float, float, float],
    light_rgba: tuple[float, float, float, float],
    noise_scale: float,
) -> None:
    """Blend high-frequency quantized surface grain and subtle crevice AO into Base Color."""
    grain_noise = nt.nodes.new("ShaderNodeTexNoise")
    grain_noise.location = (-360, -180)
    grain_noise.inputs["Scale"].default_value = max(12.0, noise_scale * 6.5)
    grain_noise.inputs["Detail"].default_value = 2.0
    grain_noise.inputs["Roughness"].default_value = 0.75

    grain_ramp = nt.nodes.new("ShaderNodeValToRGB")
    grain_ramp.location = (-160, -180)
    grain_ramp.color_ramp.interpolation = "CONSTANT"
    grain_ramp.color_ramp.elements[0].position = 0.45
    grain_ramp.color_ramp.elements[0].color = (
        max(0.0, dark_rgba[0] * 0.85),
        max(0.0, dark_rgba[1] * 0.85),
        max(0.0, dark_rgba[2] * 0.85),
        1.0,
    )
    grain_ramp.color_ramp.elements[1].position = 0.65
    grain_ramp.color_ramp.elements[1].color = (
        min(1.0, light_rgba[0] * 1.05),
        min(1.0, light_rgba[1] * 1.05),
        min(1.0, light_rgba[2] * 1.05),
        1.0,
    )

    mix_grain = nt.nodes.new("ShaderNodeMix")
    mix_grain.data_type = "RGBA"
    mix_grain.blend_type = "OVERLAY"
    mix_grain.location = (20, 20)
    mix_grain.inputs[0].default_value = 0.16

    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = 4
    ao_node.location = (20, -180)
    if "Distance" in ao_node.inputs:
        ao_node.inputs["Distance"].default_value = 0.28

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (200, 20)
    mix_ao.inputs[0].default_value = 0.34

    nt.links.new(quant_vec, grain_noise.inputs["Vector"])
    nt.links.new(grain_noise.outputs["Fac"], grain_ramp.inputs["Fac"])
    nt.links.new(color_socket, mix_grain.inputs[6])
    nt.links.new(grain_ramp.outputs["Color"], mix_grain.inputs[7])
    nt.links.new(mix_grain.outputs[2], mix_ao.inputs[6])
    nt.links.new(ao_node.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])


def create_retro_pixel_material(
    name: str,
    dark_rgba: tuple[float, float, float, float],
    light_rgba: tuple[float, float, float, float],
    pixel_res: float = 256.0,
    noise_scale: float = 4.5,
    roughness: float = 0.82,
    metallic: float = 0.0,
    pattern: str = "noise",
) -> Any:
    """Create a quantized low-res procedural material with grain and crevice AO for PS1/PS2 textures."""
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Metallic",), metallic)
    set_bsdf_input(bsdf, ("Roughness",), roughness)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.28)

    quant_vec = _add_quantized_uv_chain(nt, pixel_res=pixel_res)

    if pattern == "checker":
        tex = nt.nodes.new("ShaderNodeTexChecker")
        tex.location = (-260, 40)
        tex.inputs["Scale"].default_value = noise_scale
        tex.inputs["Color1"].default_value = dark_rgba
        tex.inputs["Color2"].default_value = light_rgba
        nt.links.new(quant_vec, tex.inputs["Vector"])
        _attach_grain_and_ao(nt, quant_vec, tex.outputs["Color"], bsdf, dark_rgba, light_rgba, noise_scale)
        return mat

    if pattern == "planks":
        tex = nt.nodes.new("ShaderNodeTexBrick")
        tex.location = (-280, 40)
        tex.offset = 0.5
        tex.inputs["Scale"].default_value = noise_scale
        tex.inputs["Mortar Size"].default_value = 0.025
        tex.inputs["Brick Width"].default_value = 0.85
        tex.inputs["Row Height"].default_value = 0.18
        tex.inputs["Color1"].default_value = dark_rgba
        tex.inputs["Color2"].default_value = light_rgba
        tex.inputs["Mortar"].default_value = (
            dark_rgba[0] * 0.45,
            dark_rgba[1] * 0.45,
            dark_rgba[2] * 0.45,
            1.0,
        )
        nt.links.new(quant_vec, tex.inputs["Vector"])
        _attach_grain_and_ao(nt, quant_vec, tex.outputs["Color"], bsdf, dark_rgba, light_rgba, noise_scale)
        return mat

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-360, 40)
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.65

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-160, 40)
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = dark_rgba
    mid = ramp.color_ramp.elements.new(0.42)
    mid.color = (
        0.5 * (dark_rgba[0] + light_rgba[0]),
        0.5 * (dark_rgba[1] + light_rgba[1]),
        0.5 * (dark_rgba[2] + light_rgba[2]),
        1.0,
    )
    ramp.color_ramp.elements[2].position = 0.68
    ramp.color_ramp.elements[2].color = light_rgba

    nt.links.new(quant_vec, noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    _attach_grain_and_ao(nt, quant_vec, ramp.outputs["Color"], bsdf, dark_rgba, light_rgba, noise_scale)
    return mat


def create_crt_screen_material(
    name: str = "CRTScreenGlow",
    strength: float = 1.35,
) -> Any:
    """Create an animated retro CRT footage shader with colorful synth-era bands, pixels, and scanlines."""
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.12)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.85)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1040, 0)

    # Pixelate screen UVs to 48x36 retro footage cells
    scale_up = nt.nodes.new("ShaderNodeVectorMath")
    scale_up.operation = "SCALE"
    scale_up.location = (-840, 80)
    scale_up.inputs["Scale"].default_value = 36.0

    floor_uv = nt.nodes.new("ShaderNodeVectorMath")
    floor_uv.operation = "FLOOR"
    floor_uv.location = (-660, 80)

    scale_down = nt.nodes.new("ShaderNodeVectorMath")
    scale_down.operation = "SCALE"
    scale_down.location = (-480, 80)
    scale_down.inputs["Scale"].default_value = 1.0 / 36.0

    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-480, -140)
    drv = mapping.inputs["Location"].driver_add("default_value", 2).driver
    drv.expression = "frame * 0.055"

    # Retro game-scene color blocks (deep midnight -> royal blue -> neon magenta -> cyan -> gold accent)
    wave_h = nt.nodes.new("ShaderNodeTexWave")
    wave_h.location = (-280, 120)
    wave_h.wave_type = "BANDS"
    wave_h.bands_direction = "Z"
    wave_h.inputs["Scale"].default_value = 3.2
    wave_h.inputs["Distortion"].default_value = 2.8

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-280, -120)
    noise.inputs["Scale"].default_value = 4.8
    noise.inputs["Detail"].default_value = 2.0

    mix_sig = nt.nodes.new("ShaderNodeMath")
    mix_sig.operation = "MULTIPLY_ADD"
    mix_sig.location = (-80, 40)
    mix_sig.inputs[1].default_value = 0.58

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (110, 100)
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.015, 0.02, 0.09, 1.0)
    e1 = ramp.color_ramp.elements.new(0.28)
    e1.color = (0.06, 0.18, 0.68, 1.0)
    e2 = ramp.color_ramp.elements.new(0.54)
    e2.color = (0.68, 0.12, 0.56, 1.0)
    e3 = ramp.color_ramp.elements.new(0.76)
    e3.color = (0.08, 0.76, 0.92, 1.0)
    ramp.color_ramp.elements[4].position = 0.90
    ramp.color_ramp.elements[4].color = (0.98, 0.72, 0.22, 1.0)

    # Dark horizontal phosphor scanlines directly on the tube glass
    scan_wave = nt.nodes.new("ShaderNodeTexWave")
    scan_wave.location = (-80, -180)
    scan_wave.wave_type = "BANDS"
    scan_wave.bands_direction = "Z"
    scan_wave.inputs["Scale"].default_value = 22.0

    scan_ramp = nt.nodes.new("ShaderNodeValToRGB")
    scan_ramp.location = (110, -180)
    scan_ramp.color_ramp.elements[0].position = 0.35
    scan_ramp.color_ramp.elements[0].color = (0.35, 0.35, 0.35, 1.0)
    scan_ramp.color_ramp.elements[1].position = 0.65
    scan_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    mul_scan = nt.nodes.new("ShaderNodeMix")
    mul_scan.data_type = "RGBA"
    mul_scan.blend_type = "MULTIPLY"
    mul_scan.location = (350, 20)
    mul_scan.inputs["Factor"].default_value = 0.78

    nt.links.new(tex_coord.outputs["Generated"], scale_up.inputs[0])
    nt.links.new(scale_up.outputs["Vector"], floor_uv.inputs[0])
    nt.links.new(floor_uv.outputs["Vector"], scale_down.inputs[0])
    nt.links.new(scale_down.outputs["Vector"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], wave_h.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(wave_h.outputs["Fac"], mix_sig.inputs[0])
    nt.links.new(noise.outputs["Fac"], mix_sig.inputs[2])
    nt.links.new(mix_sig.outputs["Value"], ramp.inputs["Fac"])

    nt.links.new(tex_coord.outputs["Generated"], scan_wave.inputs["Vector"])
    nt.links.new(scan_wave.outputs["Fac"], scan_ramp.inputs["Fac"])

    nt.links.new(ramp.outputs["Color"], mul_scan.inputs[6])
    nt.links.new(scan_ramp.outputs["Color"], mul_scan.inputs[7])

    nt.links.new(mul_scan.outputs[2], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(mul_scan.outputs[2], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(mul_scan.outputs[2], bsdf.inputs["Emission"])
    set_bsdf_input(bsdf, ("Emission Strength",), strength)
    return mat


def create_rainy_night_window_material(name: str = "RainyNightWindow") -> Any:
    """Create a deep indigo night window pane with falling pixelated rain streaks."""
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.35)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.12)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-860, 0)

    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-660, 0)
    mapping.inputs["Scale"].default_value = (24.0, 24.0, 2.0)
    drv = mapping.inputs["Location"].driver_add("default_value", 2).driver
    drv.expression = "frame * 0.08"

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-440, 0)
    noise.inputs["Scale"].default_value = 3.6
    noise.inputs["Detail"].default_value = 2.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-220, 0)
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.015, 0.025, 0.085, 1.0)
    mid = ramp.color_ramp.elements.new(0.55)
    mid.color = (0.04, 0.09, 0.26, 1.0)
    ramp.color_ramp.elements[2].position = 0.74
    ramp.color_ramp.elements[2].color = (0.22, 0.46, 0.88, 1.0)

    nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission"])
    set_bsdf_input(bsdf, ("Emission Strength",), 1.35)
    return mat


def _build_scanline_image(height: int, strength: float) -> Any:
    """Create a 1xH procedural CRT scanline mask image datablock."""
    img_name = f"CRTScanlines_{height}"
    existing = bpy.data.images.get(img_name)
    if existing is not None:
        bpy.data.images.remove(existing)

    img = bpy.data.images.new(name=img_name, width=1, height=height, alpha=False)
    dark = max(0.25, 1.0 - strength)
    pixels: list[float] = []
    for row in range(height):
        val = dark if (row % 2 == 0) else 1.0
        pixels.extend((val, val, val, 1.0))
    img.pixels.foreach_set(pixels)
    img.pack()
    return img


def _set_socket(node: Any, socket_name: str, value: Any) -> None:
    if socket_name in node.inputs:
        node.inputs[socket_name].default_value = value


def configure_retro_compositor(scene: Any, spec: RetroRenderSpec) -> bool:
    """Wire pixelation, PS2 fog-glow bloom, color quantization, and CRT scanlines across Blender 4.x/5.x."""
    try:
        if hasattr(scene, "render") and hasattr(scene.render, "use_compositing"):
            scene.render.use_compositing = True

        # Blender 5.x uses compositing_node_group + NodeGroupOutput; 4.x uses scene.use_nodes + node_tree
        is_blender5 = hasattr(scene, "compositing_node_group")
        if is_blender5:
            nt = bpy.data.node_groups.new("RetroCompositor", "CompositorNodeTree")
            scene.compositing_node_group = nt
            nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            comp = nt.nodes.new("NodeGroupOutput")
        else:
            scene.use_nodes = True
            nt = scene.node_tree
            nt.nodes.clear()
            comp = nt.nodes.new("CompositorNodeComposite")

        rlayers = nt.nodes.new("CompositorNodeRLayers")
        rlayers.location = (-960, 0)
        comp.location = (960, 0)

        # 1. Downscale -> Pixelate -> Upscale Nearest for crisp chunky PS1/PS2 edges
        scale_down = nt.nodes.new("CompositorNodeScale")
        scale_down.location = (-720, 0)
        if hasattr(scale_down, "space"):
            scale_down.space = "RELATIVE"
        _set_socket(scale_down, "Type", "Relative")
        _set_socket(scale_down, "Interpolation", "Nearest")
        _set_socket(scale_down, "X", spec.pixel_scale)
        _set_socket(scale_down, "Y", spec.pixel_scale)

        pixelate = nt.nodes.new("CompositorNodePixelate")
        pixelate.location = (-500, 0)

        scale_up = nt.nodes.new("CompositorNodeScale")
        scale_up.location = (-280, 0)
        if hasattr(scale_up, "space"):
            scale_up.space = "RELATIVE"
        _set_socket(scale_up, "Type", "Relative")
        _set_socket(scale_up, "Interpolation", "Nearest")
        inv_scale = 1.0 / spec.pixel_scale
        _set_socket(scale_up, "X", inv_scale)
        _set_socket(scale_up, "Y", inv_scale)

        nt.links.new(rlayers.outputs["Image"], scale_down.inputs["Image"])
        nt.links.new(scale_down.outputs["Image"], pixelate.inputs["Color"])
        nt.links.new(pixelate.outputs["Color"], scale_up.inputs["Image"])
        last_socket = scale_up.outputs["Image"]

        # 2. Gentle gamma lift before posterize so dark PS2 shadows quantize smoothly without crushing to black
        gamma_type = "ShaderNodeGamma" if is_blender5 else "CompositorNodeGamma"
        gamma_in = nt.nodes.new(gamma_type)
        gamma_in.location = (-160, 0)
        _set_socket(gamma_in, "Gamma", 0.72)
        in_sock = gamma_in.inputs["Color"] if "Color" in gamma_in.inputs else gamma_in.inputs["Image"]
        out_sock = gamma_in.outputs["Color"] if "Color" in gamma_in.outputs else gamma_in.outputs["Image"]
        nt.links.new(last_socket, in_sock)

        posterize = nt.nodes.new("CompositorNodePosterize")
        posterize.location = (0, 0)
        _set_socket(posterize, "Steps", float(spec.color_levels))
        nt.links.new(out_sock, posterize.inputs["Image"])

        gamma_out = nt.nodes.new(gamma_type)
        gamma_out.location = (130, 0)
        _set_socket(gamma_out, "Gamma", 1.38)
        in_sock_2 = gamma_out.inputs["Color"] if "Color" in gamma_out.inputs else gamma_out.inputs["Image"]
        out_sock_2 = gamma_out.outputs["Color"] if "Color" in gamma_out.outputs else gamma_out.outputs["Image"]
        nt.links.new(posterize.outputs["Image"], in_sock_2)
        last_socket = out_sock_2

        # 3. Subtle PS2 Fog Glow around CRT & lamp highlights
        if spec.bloom_mix > 0.0:
            glare = nt.nodes.new("CompositorNodeGlare")
            glare.location = (280, 0)
            if is_blender5:
                _set_socket(glare, "Type", "Fog Glow")
                _set_socket(glare, "Quality", "Medium")
                _set_socket(glare, "Threshold", 0.75)
                _set_socket(glare, "Strength", min(1.0, spec.bloom_mix * 1.4))
            else:
                glare.glare_type = "FOG_GLOW"
                glare.quality = "MEDIUM"
                glare.threshold = 0.75
                glare.mix = -1.0 + (2.0 * min(0.5, spec.bloom_mix))
            nt.links.new(last_socket, glare.inputs["Image"])
            last_socket = glare.outputs["Image"]

        # 4. Mild lens dispersion for CRT/VHS edge separation
        if spec.chromatic_dispersion > 0.0:
            lens = nt.nodes.new("CompositorNodeLensdist")
            lens.location = (440, 0)
            _set_socket(lens, "Dispersion", spec.chromatic_dispersion)
            _set_socket(lens, "Fit", True)
            nt.links.new(last_socket, lens.inputs["Image"])
            last_socket = lens.outputs["Image"]

        # 5. CRT horizontal scanlines multiply pass (exact integer divisor of resolution_y prevents 16:9 moire)
        if spec.scanline_strength > 0.0:
            res_y = int(getattr(getattr(scene, "render", None), "resolution_y", 1080) or 1080)
            target_scan_h = max(120, res_y // 4)
            scan_h = target_scan_h
            if res_y >= 120 and res_y % target_scan_h != 0:
                divisors = [res_y // k for k in range(1, res_y + 1) if res_y % k == 0 and (res_y // k) >= 120]
                if divisors:
                    scan_h = min(divisors, key=lambda d: abs(d - target_scan_h))
            scan_img = _build_scanline_image(scan_h, spec.scanline_strength)
            img_node = nt.nodes.new("CompositorNodeImage")
            img_node.location = (160, -260)
            img_node.image = scan_img

            fit_scale = nt.nodes.new("CompositorNodeScale")
            fit_scale.location = (380, -260)
            if hasattr(fit_scale, "space"):
                fit_scale.space = "RENDER_SIZE"
                fit_scale.frame_method = "STRETCH"
            _set_socket(fit_scale, "Type", "Render Size")
            _set_socket(fit_scale, "Frame Type", "Stretch")
            _set_socket(fit_scale, "Interpolation", "Nearest")

            if is_blender5:
                mix_scan = nt.nodes.new("ShaderNodeMix")
                mix_scan.data_type = "RGBA"
                mix_scan.blend_type = "MULTIPLY"
                mix_scan.location = (640, 0)
                mix_scan.inputs[0].default_value = 0.72
                nt.links.new(img_node.outputs["Image"], fit_scale.inputs["Image"])
                nt.links.new(last_socket, mix_scan.inputs[6])
                nt.links.new(fit_scale.outputs["Image"], mix_scan.inputs[7])
                last_socket = mix_scan.outputs[2]
            else:
                mix_scan = nt.nodes.new("CompositorNodeMixRGB")
                mix_scan.blend_type = "MULTIPLY"
                mix_scan.location = (640, 0)
                mix_scan.inputs["Fac"].default_value = 0.72
                nt.links.new(img_node.outputs["Image"], fit_scale.inputs["Image"])
                nt.links.new(last_socket, mix_scan.inputs[1])
                nt.links.new(fit_scale.outputs["Image"], mix_scan.inputs[2])
                last_socket = mix_scan.outputs["Image"]

        comp_input = comp.inputs["Image"] if "Image" in comp.inputs else comp.inputs[0]
        nt.links.new(last_socket, comp_input)
        return True
    except Exception as exc:
        if hasattr(scene, "render") and hasattr(scene.render, "use_compositing"):
            scene.render.use_compositing = False
        print(f"COMPOSITOR_WARN err={exc}")
        return False


def configure_ps2_cinema_compositor(scene: Any, bloom_strength: float = 0.20) -> bool:
    """Apply soft PS2 Fog Glow bloom and subtle color warmth at full resolution (no scanlines/pixelation)."""
    try:
        if hasattr(scene, "render") and hasattr(scene.render, "use_compositing"):
            scene.render.use_compositing = True

        is_blender5 = hasattr(scene, "compositing_node_group")
        if is_blender5:
            nt = bpy.data.node_groups.new("PS2CinemaCompositor", "CompositorNodeTree")
            scene.compositing_node_group = nt
            nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            comp = nt.nodes.new("NodeGroupOutput")
        else:
            scene.use_nodes = True
            nt = scene.node_tree
            nt.nodes.clear()
            comp = nt.nodes.new("CompositorNodeComposite")

        rlayers = nt.nodes.new("CompositorNodeRLayers")
        rlayers.location = (-360, 0)
        comp.location = (360, 0)

        glare = nt.nodes.new("CompositorNodeGlare")
        glare.location = (0, 0)
        if is_blender5:
            _set_socket(glare, "Type", "Fog Glow")
            _set_socket(glare, "Quality", "Medium")
            _set_socket(glare, "Threshold", 0.90)
            _set_socket(glare, "Strength", bloom_strength)
        else:
            glare.glare_type = "FOG_GLOW"
            glare.quality = "MEDIUM"
            glare.threshold = 0.90
            glare.mix = -0.6

        nt.links.new(rlayers.outputs["Image"], glare.inputs["Image"])
        comp_input = comp.inputs["Image"] if "Image" in comp.inputs else comp.inputs[0]
        nt.links.new(glare.outputs["Image"], comp_input)
        return True
    except Exception as exc:
        if hasattr(scene, "render") and hasattr(scene.render, "use_compositing"):
            scene.render.use_compositing = False
        print(f"COMPOSITOR_WARN err={exc}")
        return False


def configure_roblox_cinema_compositor(
    scene: Any,
    bloom_strength: float = 0.16,
    ao_factor: float = 0.20,
) -> bool:
    """Multiply gamma-lifted AO render pass gently (zero skin stipple) before subtle Fog Glow bloom."""
    try:
        if hasattr(scene, "render") and hasattr(scene.render, "use_compositing"):
            scene.render.use_compositing = True

        view_layers = getattr(scene, "view_layers", ())
        if len(view_layers) > 0 and hasattr(view_layers[0], "use_pass_ambient_occlusion"):
            view_layers[0].use_pass_ambient_occlusion = True

        is_blender5 = hasattr(scene, "compositing_node_group")
        if is_blender5:
            nt = bpy.data.node_groups.new("RobloxCinemaCompositor", "CompositorNodeTree")
            scene.compositing_node_group = nt
            nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            comp = nt.nodes.new("NodeGroupOutput")
        else:
            scene.use_nodes = True
            nt = scene.node_tree
            nt.nodes.clear()
            comp = nt.nodes.new("CompositorNodeComposite")

        rlayers = nt.nodes.new("CompositorNodeRLayers")
        rlayers.location = (-640, 0)
        comp.location = (620, 0)
        last_socket = rlayers.outputs["Image"]

        # Gentle gamma-lifted AO multiply only when AO pass socket is exposed
        if ao_factor > 0.0 and "AO" in rlayers.outputs:
            gamma_type = "ShaderNodeGamma" if is_blender5 else "CompositorNodeGamma"
            gamma_ao = nt.nodes.new(gamma_type)
            gamma_ao.location = (-360, -220)
            _set_socket(gamma_ao, "Gamma", 0.58)
            in_g = gamma_ao.inputs["Color"] if "Color" in gamma_ao.inputs else gamma_ao.inputs["Image"]
            out_g = gamma_ao.outputs["Color"] if "Color" in gamma_ao.outputs else gamma_ao.outputs["Image"]
            nt.links.new(rlayers.outputs["AO"], in_g)

            if is_blender5:
                mix_ao = nt.nodes.new("ShaderNodeMix")
                mix_ao.data_type = "RGBA"
                mix_ao.blend_type = "MULTIPLY"
                mix_ao.location = (-140, 0)
                mix_ao.inputs[0].default_value = ao_factor
                nt.links.new(last_socket, mix_ao.inputs[6])
                nt.links.new(out_g, mix_ao.inputs[7])
                last_socket = mix_ao.outputs[2]
            else:
                mix_ao = nt.nodes.new("CompositorNodeMixRGB")
                mix_ao.blend_type = "MULTIPLY"
                mix_ao.location = (-140, 0)
                mix_ao.inputs["Fac"].default_value = ao_factor
                nt.links.new(last_socket, mix_ao.inputs[1])
                nt.links.new(out_g, mix_ao.inputs[2])
                last_socket = mix_ao.outputs["Image"]

        glare = nt.nodes.new("CompositorNodeGlare")
        glare.location = (220, 0)
        if is_blender5:
            _set_socket(glare, "Type", "Fog Glow")
            _set_socket(glare, "Quality", "Medium")
            _set_socket(glare, "Threshold", 0.92)
            _set_socket(glare, "Strength", bloom_strength)
        else:
            glare.glare_type = "FOG_GLOW"
            glare.quality = "MEDIUM"
            glare.threshold = 0.92
            glare.mix = -0.64

        nt.links.new(last_socket, glare.inputs["Image"])
        comp_input = comp.inputs["Image"] if "Image" in comp.inputs else comp.inputs[0]
        nt.links.new(glare.outputs["Image"], comp_input)
        return True
    except Exception as exc:
        if hasattr(scene, "render") and hasattr(scene.render, "use_compositing"):
            scene.render.use_compositing = False
        print(f"COMPOSITOR_WARN err={exc}")
        return False
