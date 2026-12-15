"""Configuration dataclasses and CLI argument helpers for headless Blender renders."""

from dataclasses import dataclass
from typing import Literal

RenderStage = Literal["preview", "final"]
AspectPreset = Literal["16:9", "9:16"]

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
