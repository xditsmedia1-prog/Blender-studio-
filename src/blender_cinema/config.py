"""Configuration dataclasses and CLI argument helpers for headless Blender renders."""

from dataclasses import dataclass
from typing import Literal

RenderStage = Literal["preview", "final"]
AspectPreset = Literal["16:9", "9:16"]
MoodPreset = Literal["moody_hangar", "vibrant_daylight", "bright_studio", "pastel_explainer", "golden_sunset"]
StylePreset = Literal["cycles_pbr", "vibrant_lowpoly", "ps1_retro", "ps2_faceted"]
CaptionPreset = Literal["bold_reels", "ps2_pixel"]
AssetMaterialMode = Literal["adapt", "preserve", "override"]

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
    samples_final: int = 128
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

        if self.stage not in ("preview", "final"):
            raise ValueError(f"stage must be 'preview' or 'final', got {self.stage!r}")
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
        return self.samples_preview if self.stage == "preview" else self.samples_final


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
        sky_color_rgba=(0.24, 0.56, 0.96, 1.0),
        world_strength=0.22,
        sun_elevation_deg=34.0,
        sun_rotation_deg=42.0,
        key_type="SUN",
        key_energy=2.6,
        key_color=(1.0, 0.96, 0.86),
        fill_energy=140.0,
        fill_color=(0.48, 0.76, 1.0),
        rim_energy=220.0,
        rim_color=(1.0, 0.92, 0.74),
        backdrop_rgba=(0.26, 0.54, 0.28, 1.0),
        exposure=-0.55,
        agx_look="AgX - Medium High Contrast",
    ),
    "bright_studio": MoodSpec(
        mood="bright_studio",
        world_type="color",
        sky_color_rgba=(0.68, 0.74, 0.84, 1.0),
        world_strength=0.45,
        key_type="AREA",
        key_energy=520.0,
        key_color=(1.0, 0.98, 0.94),
        fill_energy=220.0,
        fill_color=(0.76, 0.86, 1.0),
        rim_energy=320.0,
        rim_color=(1.0, 0.94, 0.84),
        backdrop_rgba=(0.56, 0.62, 0.72, 1.0),
        exposure=-0.35,
        agx_look="AgX - Medium High Contrast",
    ),
    "pastel_explainer": MoodSpec(
        mood="pastel_explainer",
        world_type="color",
        sky_color_rgba=(0.82, 0.70, 0.66, 1.0),
        world_strength=0.50,
        key_type="AREA",
        key_energy=480.0,
        key_color=(1.0, 0.95, 0.88),
        fill_energy=240.0,
        fill_color=(0.82, 0.88, 1.0),
        rim_energy=260.0,
        rim_color=(1.0, 0.84, 0.74),
        backdrop_rgba=(0.74, 0.60, 0.54, 1.0),
        exposure=-0.25,
        agx_look="AgX - Medium Contrast",
    ),
    "golden_sunset": MoodSpec(
        mood="golden_sunset",
        world_type="sky",
        sky_color_rgba=(0.94, 0.56, 0.34, 1.0),
        world_strength=0.28,
        sun_elevation_deg=11.0,
        sun_rotation_deg=65.0,
        key_type="SUN",
        key_energy=3.2,
        key_color=(1.0, 0.72, 0.44),
        fill_energy=180.0,
        fill_color=(0.56, 0.68, 0.92),
        rim_energy=240.0,
        rim_color=(1.0, 0.80, 0.54),
        backdrop_rgba=(0.48, 0.42, 0.36, 1.0),
        exposure=-0.20,
        agx_look="AgX - Medium Contrast",
    ),
}


def get_mood_spec(mood: MoodPreset) -> MoodSpec:
    """Resolve a validated lighting & color mood preset."""
    if mood not in MOOD_PRESETS:
        raise ValueError(f"mood must be one of {tuple(MOOD_PRESETS)}, got {mood!r}")
    return MOOD_PRESETS[mood]


@dataclass(frozen=True)
class AssetPlacementSpec:
    """Reusable placement, scaling, animation, and style-adaptation spec for .glb/.fbx assets."""

    path: str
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

    def __post_init__(self) -> None:
        if not self.path:
            raise ValueError("AssetPlacementSpec.path cannot be empty")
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
    """Build a deterministic headless Blender CLI invocation."""
    cmd = [blender_bin, "--background", "--factory-startup", "--python", script_path, "--", "--stage", stage, "--out-dir", out_dir]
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
