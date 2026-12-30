"""Configuration dataclasses and CLI argument helpers for headless Blender renders."""

from dataclasses import dataclass
from typing import Literal

RenderStage = Literal["preview", "eevee_raytraced", "hybrid", "final"]
AspectPreset = Literal["16:9", "9:16"]
MoodPreset = Literal[
    "moody_hangar",
    "vibrant_daylight",
    "bright_studio",
    "pastel_explainer",
    "golden_sunset",
    "neon_rooftop",
    "two_suns_pastel",
    "midnight_headlights",
]
StylePreset = Literal["cycles_pbr", "vibrant_lowpoly", "ps1_retro", "ps2_faceted", "roblox_3d"]
CaptionPreset = Literal["bold_reels", "ps2_pixel", "roblox_cinematic", "roblox_word_pop"]
AssetMaterialMode = Literal["adapt", "preserve", "override"]
ExpressionPreset = Literal["neutral", "curious", "stern", "confident", "shocked", "smirk"]

ASPECT_DIMENSIONS: dict[AspectPreset, tuple[int, int]] = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
}


def resolve_aspect_dimensions(aspect: AspectPreset) -> tuple[int, int]:
    """Return pixel (width, height) for supported cinema and vertical Reels presets."""
    if aspect not in ASPECT_DIMENSIONS:
        raise ValueError(f"aspect must be '16:9' or '9:16', got {aspect!r}")
    return ASPECT_DIMENSIONS[aspect]


@dataclass(frozen=True)
class SceneRenderConfig:
    """Validated render parameters tuned for 16:9 or 9:16 production on an 8 GB RTX GPU."""

    stage: RenderStage = "preview"
    aspect: AspectPreset = "16:9"
    width: int | None = None
    height: int | None = None
    fps: int = 30
    start_frame: int = 1
    end_frame: int = 150
    samples_preview: int = 24
    samples_eevee: int = 20
    samples_final: int = 128
    samples_cycles_hero: int = 56
    cycles_noise_threshold: float = 0.03
    cycles_max_bounces: int = 6
    cycles_diffuse_bounces: int = 2
    cycles_glossy_bounces: int = 2
    use_persistent_data: bool = True
    adaptive_threshold: float = 0.02
    max_bounces: int = 8
    use_optix: bool = True
    volumetric_density: float = 0.018

    def __post_init__(self) -> None:
        default_w, default_h = resolve_aspect_dimensions(self.aspect)
        resolved_w = default_w if self.width is None else self.width
        resolved_h = default_h if self.height is None else self.height
        object.__setattr__(self, "width", resolved_w)
        object.__setattr__(self, "height", resolved_h)

        if self.stage not in ("preview", "eevee_raytraced", "hybrid", "final"):
            raise ValueError(
                f"stage must be 'preview', 'eevee_raytraced', 'hybrid', or 'final', got {self.stage!r}"
            )
        if resolved_w <= 0 or resolved_h <= 0:
            raise ValueError("width and height must be positive integers")
        if self.fps <= 0:
            raise ValueError("fps must be positive")
        if self.end_frame < self.start_frame:
            raise ValueError("end_frame must be >= start_frame")
        if not (0.0 <= self.volumetric_density <= 0.08):
            raise ValueError("volumetric_density should stay within [0.0, 0.08] for clean visibility")

    @property
    def active_samples(self) -> int:
        if self.stage == "preview":
            return self.samples_preview
        if self.stage in ("eevee_raytraced", "hybrid"):
            return self.samples_eevee
        return self.samples_final


@dataclass(frozen=True)
class RetroRenderSpec:
    """PS1/PS2 Hybrid compositor and lo-fi texture quantization settings."""

    pixel_scale: float = 0.38
    color_levels: int = 48
    scanline_strength: float = 0.10
    scanline_density: float = 240.0
    chromatic_dispersion: float = 0.003
    bloom_mix: float = 0.14
    texture_pixel_res: float = 256.0

    def __post_init__(self) -> None:
        if not (0.08 <= self.pixel_scale <= 1.0):
            raise ValueError("pixel_scale must be within [0.08, 1.0]")
        if self.color_levels < 4:
            raise ValueError("color_levels must be >= 4")
        if not (0.0 <= self.scanline_strength <= 0.6):
            raise ValueError("scanline_strength must be within [0.0, 0.6]")
        if self.scanline_density <= 0.0:
            raise ValueError("scanline_density must be positive")
        if self.texture_pixel_res < 16.0:
            raise ValueError("texture_pixel_res must be >= 16")


RobloxSurfacePreset = Literal["soft_matte", "toy_gloss"]


@dataclass(frozen=True)
class RobloxRenderSpec:
    """Cinematic Roblox R6/R15 lookdev, unified surface presets, DoF, and motion-blur settings."""

    surface_preset: RobloxSurfacePreset = "soft_matte"
    bevel_width: float = 0.015
    plastic_roughness: float = 0.68
    coat_weight: float = 0.0
    coat_roughness: float = 0.45
    specular_ior_level: float = 0.22
    dof_fstop: float = 2.6
    motion_blur_shutter: float = 0.25
    bloom_strength: float = 0.16
    ao_compositor_factor: float = 0.20

    def __post_init__(self) -> None:
        if self.surface_preset not in ("soft_matte", "toy_gloss"):
            raise ValueError(f"surface_preset must be 'soft_matte' or 'toy_gloss', got {self.surface_preset!r}")
        if self.bevel_width < 0.0:
            raise ValueError("bevel_width must be >= 0")
        if not (0.04 <= self.plastic_roughness <= 1.0):
            raise ValueError("plastic_roughness must be within [0.04, 1.0]")
        if not (0.0 <= self.coat_weight <= 1.0):
            raise ValueError("coat_weight must be within [0.0, 1.0]")
        if self.dof_fstop <= 0.0:
            raise ValueError("dof_fstop must be positive")
        if not (0.0 <= self.motion_blur_shutter <= 1.0):
            raise ValueError("motion_blur_shutter must be within [0.0, 1.0]")
        if not (0.0 <= self.ao_compositor_factor <= 0.8):
            raise ValueError("ao_compositor_factor must be within [0.0, 0.8]")

    @classmethod
    def for_preset(cls, preset: RobloxSurfacePreset = "soft_matte", **overrides: float) -> "RobloxRenderSpec":
        if preset == "toy_gloss":
            base = dict(
                surface_preset="toy_gloss",
                bevel_width=0.014,
                plastic_roughness=0.26,
                coat_weight=0.45,
                coat_roughness=0.14,
                specular_ior_level=0.55,
                dof_fstop=2.2,
                motion_blur_shutter=0.35,
                bloom_strength=0.28,
            )
        else:
            base = dict(surface_preset="soft_matte")
        base.update(overrides)
        return cls(**base)  # type: ignore[arg-type]


@dataclass(frozen=True)
class CameraRigSpec:
    """Cinema lens and dolly arc defaults for hero machine framing."""

    focal_start_mm: float = 38.0
    focal_end_mm: float = 58.0
    fstop: float = 2.8
    sensor_width_mm: float = 36.0


@dataclass(frozen=True)
class LightingSpec:
    """Key spotlight, cool hangar rim, and warm plasma core intensities."""

    key_spot_watts: float = 2400.0
    rim_area_watts: float = 950.0
    core_point_watts: float = 420.0
    world_ambient_strength: float = 0.06


@dataclass(frozen=True)
class MoodSpec:
    """World sky/studio, directional/softbox lighting, and tone presets."""

    mood: MoodPreset = "bright_studio"
    world_type: Literal["color", "sky"] = "color"
    sky_color_rgba: tuple[float, float, float, float] = (0.72, 0.84, 0.98, 1.0)
    world_strength: float = 0.85
    sun_elevation_deg: float = 42.0
    sun_rotation_deg: float = 35.0
    sun_angle_deg: float = 2.2
    key_type: Literal["SUN", "AREA", "SPOT"] = "AREA"
    key_energy: float = 1400.0
    key_color: tuple[float, float, float] = (1.0, 0.97, 0.92)
    fill_energy: float = 550.0
    fill_color: tuple[float, float, float] = (0.74, 0.88, 1.0)
    rim_energy: float = 650.0
    rim_color: tuple[float, float, float] = (1.0, 0.94, 0.86)
    backdrop_rgba: tuple[float, float, float, float] = (0.90, 0.93, 0.97, 1.0)
    exposure: float = 0.0
    agx_look: str = "AgX - Medium Contrast"


MOOD_PRESETS: dict[MoodPreset, MoodSpec] = {
    "moody_hangar": MoodSpec(
        mood="moody_hangar",
        world_type="color",
        sky_color_rgba=(0.015, 0.024, 0.04, 1.0),
        world_strength=0.06,
        key_type="SPOT",
        key_energy=2400.0,
        key_color=(1.0, 0.92, 0.80),
        fill_energy=120.0,
        fill_color=(0.25, 0.42, 0.72),
        rim_energy=950.0,
        rim_color=(0.35, 0.72, 1.0),
        backdrop_rgba=(0.05, 0.06, 0.08, 1.0),
        exposure=0.15,
        agx_look="AgX - Medium High Contrast",
    ),
    "vibrant_daylight": MoodSpec(
        mood="vibrant_daylight",
        world_type="sky",
        sky_color_rgba=(0.28, 0.62, 0.98, 1.0),
        world_strength=0.22,
        sun_elevation_deg=34.0,
        sun_rotation_deg=42.0,
        key_type="SUN",
        key_energy=2.2,
        key_color=(1.0, 0.96, 0.86),
        fill_energy=240.0,
        fill_color=(0.54, 0.80, 1.0),
        rim_energy=280.0,
        rim_color=(1.0, 0.94, 0.78),
        backdrop_rgba=(0.24, 0.42, 0.28, 1.0),
        exposure=-0.35,
        agx_look="AgX - Medium High Contrast",
    ),
    "bright_studio": MoodSpec(
        mood="bright_studio",
        world_type="color",
        sky_color_rgba=(0.74, 0.80, 0.90, 1.0),
        world_strength=0.58,
        key_type="AREA",
        key_energy=680.0,
        key_color=(1.0, 0.98, 0.95),
        fill_energy=340.0,
        fill_color=(0.78, 0.88, 1.0),
        rim_energy=380.0,
        rim_color=(1.0, 0.95, 0.86),
        backdrop_rgba=(0.62, 0.68, 0.78, 1.0),
        exposure=-0.10,
        agx_look="AgX - Medium High Contrast",
    ),
    "pastel_explainer": MoodSpec(
        mood="pastel_explainer",
        world_type="color",
        sky_color_rgba=(0.86, 0.76, 0.72, 1.0),
        world_strength=0.60,
        key_type="AREA",
        key_energy=620.0,
        key_color=(1.0, 0.96, 0.90),
        fill_energy=340.0,
        fill_color=(0.84, 0.90, 1.0),
        rim_energy=320.0,
        rim_color=(1.0, 0.86, 0.76),
        backdrop_rgba=(0.78, 0.66, 0.60, 1.0),
        exposure=-0.05,
        agx_look="AgX - Medium Contrast",
    ),
    "golden_sunset": MoodSpec(
        mood="golden_sunset",
        world_type="sky",
        sky_color_rgba=(0.96, 0.60, 0.38, 1.0),
        world_strength=0.34,
        sun_elevation_deg=13.0,
        sun_rotation_deg=65.0,
        key_type="SUN",
        key_energy=3.4,
        key_color=(1.0, 0.76, 0.48),
        fill_energy=240.0,
        fill_color=(0.62, 0.74, 0.96),
        rim_energy=320.0,
        rim_color=(1.0, 0.82, 0.56),
        backdrop_rgba=(0.52, 0.46, 0.40, 1.0),
        exposure=-0.35,
        agx_look="AgX - Medium Contrast",
    ),
    "neon_rooftop": MoodSpec(
        mood="neon_rooftop",
        world_type="color",
        sky_color_rgba=(0.035, 0.055, 0.12, 1.0),
        world_strength=0.42,
        key_type="AREA",
        key_energy=380.0,
        key_color=(1.0, 0.80, 0.54),
        fill_energy=130.0,
        fill_color=(0.24, 0.52, 0.98),
        rim_energy=540.0,
        rim_color=(0.18, 0.88, 1.0),
        backdrop_rgba=(0.07, 0.09, 0.15, 1.0),
        exposure=0.10,
        agx_look="AgX - Medium High Contrast",
    ),
    "two_suns_pastel": MoodSpec(
        mood="two_suns_pastel",
        world_type="color",
        sky_color_rgba=(0.24, 0.50, 0.88, 1.0),
        world_strength=0.72,
        sun_elevation_deg=26.0,
        sun_rotation_deg=18.0,
        sun_angle_deg=10.0,
        key_type="SUN",
        key_energy=2.7,
        key_color=(1.0, 0.89, 0.68),
        fill_energy=185.0,
        fill_color=(0.68, 0.82, 0.98),
        rim_energy=190.0,
        rim_color=(1.0, 0.82, 0.54),
        backdrop_rgba=(0.20, 0.48, 0.16, 1.0),
        exposure=-0.42,
        agx_look="AgX - Medium Contrast",
    ),
    "midnight_headlights": MoodSpec(
        mood="midnight_headlights",
        world_type="color",
        sky_color_rgba=(0.015, 0.022, 0.072, 1.0),
        world_strength=0.22,
        key_type="AREA",
        key_energy=26.0,
        key_color=(0.66, 0.78, 1.0),
        fill_energy=18.0,
        fill_color=(0.18, 0.30, 0.72),
        rim_energy=110.0,
        rim_color=(0.30, 0.52, 0.98),
        backdrop_rgba=(0.04, 0.05, 0.10, 1.0),
        exposure=-0.36,
        agx_look="AgX - Medium Contrast",
    ),
}


def get_mood_spec(mood: MoodPreset) -> MoodSpec:
    """Resolve a validated lighting & color mood preset."""
    if mood not in MOOD_PRESETS:
        raise ValueError(f"mood must be one of {tuple(MOOD_PRESETS)}, got {mood!r}")
    return MOOD_PRESETS[mood]


@dataclass(frozen=True)
class ActionClipSpec:
    """Single skeletal/object NLA action clip placed along the scene timeline."""

    action_name: str
    start_sec: float = 0.0
    end_sec: float | None = None
    loop: bool = True
    blend_frames: int = 6

    def __post_init__(self) -> None:
        if not self.action_name:
            raise ValueError("action_name cannot be empty")
        if self.start_sec < 0.0:
            raise ValueError("start_sec must be >= 0")
        if self.end_sec is not None and self.end_sec <= self.start_sec:
            raise ValueError("end_sec must be > start_sec")
        if self.blend_frames < 0:
            raise ValueError("blend_frames must be >= 0")


@dataclass(frozen=True)
class ExpressionCueSpec:
    """Facial expression cue mapped to ARKit/Blender shape keys or procedural facial controls."""

    at_sec: float = 0.0
    expression: ExpressionPreset = "neutral"
    intensity: float = 1.0

    def __post_init__(self) -> None:
        if self.at_sec < 0.0:
            raise ValueError("at_sec must be >= 0")
        if self.expression not in ("neutral", "curious", "stern", "confident", "shocked", "smirk"):
            raise ValueError(f"Unsupported expression preset: {self.expression!r}")
        if not (0.0 <= self.intensity <= 1.5):
            raise ValueError("intensity must be within [0.0, 1.5]")


@dataclass(frozen=True)
class LookCueSpec:
    """Character head/eye gaze target cue at a specific timestamp."""

    at_sec: float
    target_xyz: tuple[float, float, float]
    duration_sec: float = 0.35

    def __post_init__(self) -> None:
        if self.at_sec < 0.0:
            raise ValueError("at_sec must be >= 0")
        if self.duration_sec <= 0.0:
            raise ValueError("duration_sec must be positive")


@dataclass(frozen=True)
class AssetPlacementSpec:
    """Reusable placement, scaling, animation, and style-adaptation spec for .glb/.fbx assets."""

    path: str = ""
    catalog_id: str | None = None
    name: str = "HeroAsset"
    target_height: float = 1.75
    location: tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation_deg: tuple[float, float, float] = (0.0, 0.0, 0.0)
    ground_z: float = 0.0
    anim_start_frame: int = 1
    loop_animation: bool = True
    material_mode: AssetMaterialMode = "adapt"
    override_rgba: tuple[float, float, float, float] | None = None
    add_accent_lights: bool = True
    posture: Literal["standing", "seated"] = "standing"
    dialogue_beats: tuple[tuple[float, float], ...] = ()
    decimate_ratio: float | None = None
    shirt_graphic_path: str | None = None
    action_clips: tuple[ActionClipSpec, ...] = ()
    expression_cues: tuple[ExpressionCueSpec, ...] = ()
    look_cues: tuple[LookCueSpec, ...] = ()

    def __post_init__(self) -> None:
        if not self.path and not self.catalog_id:
            raise ValueError("AssetPlacementSpec requires either path or catalog_id")
        if self.target_height <= 0.0:
            raise ValueError("target_height must be positive")
        if self.anim_start_frame < 1:
            raise ValueError("anim_start_frame must be >= 1")
        if self.material_mode not in ("adapt", "preserve", "override"):
            raise ValueError(f"material_mode must be 'adapt', 'preserve', or 'override', got {self.material_mode!r}")
        if self.decimate_ratio is not None and not (0.02 <= self.decimate_ratio <= 1.0):
            raise ValueError("decimate_ratio must be within [0.02, 1.0]")


def build_blender_render_command(
    script_path: str,
    stage: RenderStage,
    out_dir: str,
    still_frame: int | None = None,
    start_frame: int = 1,
    end_frame: int = 150,
    glb_hero: str | None = None,
    aspect: AspectPreset | None = None,
    blender_bin: str = "blender",
) -> list[str]:
    """Build a deterministic headless Blender CLI invocation with Python driver auto-execution."""
    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--enable-autoexec",
        "--python",
        script_path,
        "--",
        "--stage",
        stage,
        "--out-dir",
        out_dir,
    ]
    if aspect is not None:
        resolve_aspect_dimensions(aspect)
        cmd.extend(["--aspect", aspect])
    if still_frame is not None:
        cmd.extend(["--still", str(still_frame)])
    else:
        cmd.extend(["--start", str(start_frame), "--end", str(end_frame)])
    if glb_hero:
        cmd.extend(["--glb-hero", glb_hero])
    return cmd
