"""Pure-Python GLB/asset catalog scanner and resolver (zero Blender startup required)."""

from __future__ import annotations

import json
import pathlib
import struct
from dataclasses import dataclass
from typing import Any

ASSET_CATEGORIES: tuple[str, ...] = (
    "cities",
    "rooms",
    "characters",
    "hair_wardrobe",
    "props",
    "vehicles",
    "textures",
    "bgm",
    "sfx",
)

SUPPORTED_EXTENSIONS: dict[str, tuple[str, ...]] = {
    "cities": (".glb", ".gltf", ".fbx"),
    "rooms": (".glb", ".gltf", ".fbx"),
    "characters": (".glb", ".gltf", ".fbx"),
    "hair_wardrobe": (".glb", ".gltf", ".fbx"),
    "props": (".glb", ".gltf", ".fbx"),
    "vehicles": (".glb", ".gltf", ".fbx"),
    "textures": (".png", ".jpg", ".jpeg", ".webp", ".hdr", ".exr"),
    "bgm": (".mp3", ".wav", ".ogg"),
    "sfx": (".wav", ".mp3", ".ogg"),
}

GLB_MAGIC = 0x46546C67  # b"glTF"
GLB_CHUNK_JSON = 0x4E4F534A  # b"JSON"

DEFAULT_ASSETS_ROOT = pathlib.Path(__file__).resolve().parents[2] / "assets"


@dataclass(frozen=True)
class GlbHeaderStats:
    """Lightweight geometry & image metadata parsed directly from a GLB binary JSON chunk."""

    mesh_count: int
    tris: int
    image_count: int
    dims_m: tuple[float, float, float] | None
    bbox_min: tuple[float, float, float] | None = None
    bbox_max: tuple[float, float, float] | None = None


def _mat4_identity() -> list[float]:
    return [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def _mat4_mul(a: list[float], b: list[float]) -> list[float]:
    """Column-major 4x4 matrix multiplication (glTF convention)."""
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4))
    return out


def _mat4_from_node(node: dict[str, Any]) -> list[float]:
    raw_mat = node.get("matrix")
    if isinstance(raw_mat, list) and len(raw_mat) == 16:
        return [float(v) for v in raw_mat]
    tx, ty, tz = (float(v) for v in (node.get("translation") or (0.0, 0.0, 0.0)))
    qx, qy, qz, qw = (float(v) for v in (node.get("rotation") or (0.0, 0.0, 0.0, 1.0)))
    sx, sy, sz = (float(v) for v in (node.get("scale") or (1.0, 1.0, 1.0)))
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    # Column-major TRS
    return [
        (1.0 - 2.0 * (yy + zz)) * sx, (2.0 * (xy + wz)) * sx, (2.0 * (xz - wy)) * sx, 0.0,
        (2.0 * (xy - wz)) * sy, (1.0 - 2.0 * (xx + zz)) * sy, (2.0 * (yz + wx)) * sy, 0.0,
        (2.0 * (xz + wy)) * sz, (2.0 * (yz - wx)) * sz, (1.0 - 2.0 * (xx + yy)) * sz, 0.0,
        tx, ty, tz, 1.0,
    ]


def _transform_point(m: list[float], p: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = p
    return (
        m[0] * x + m[4] * y + m[8] * z + m[12],
        m[1] * x + m[5] * y + m[9] * z + m[13],
        m[2] * x + m[6] * y + m[10] * z + m[14],
    )


def _mesh_local_bounds(mesh: dict[str, Any], accessors: list[Any]) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
    lmin = [float("inf"), float("inf"), float("inf")]
    lmax = [float("-inf"), float("-inf"), float("-inf")]
    found = False
    for prim in mesh.get("primitives") or []:
        if not isinstance(prim, dict):
            continue
        pos_idx = (prim.get("attributes") or {}).get("POSITION")
        if isinstance(pos_idx, int) and 0 <= pos_idx < len(accessors):
            pos_acc = accessors[pos_idx]
            if isinstance(pos_acc, dict):
                pmin = pos_acc.get("min")
                pmax = pos_acc.get("max")
                if isinstance(pmin, list) and isinstance(pmax, list) and len(pmin) == 3 and len(pmax) == 3:
                    found = True
                    for axis in range(3):
                        lmin[axis] = min(lmin[axis], float(pmin[axis]))
                        lmax[axis] = max(lmax[axis], float(pmax[axis]))
    if not found:
        return None
    return (lmin[0], lmin[1], lmin[2]), (lmax[0], lmax[1], lmax[2])


def _parse_gltf_json_stats(doc: dict[str, Any]) -> GlbHeaderStats:
    meshes = doc.get("meshes") or []
    accessors = doc.get("accessors") or []
    images = doc.get("images") or []
    nodes = doc.get("nodes") or []
    scenes = doc.get("scenes") or []

    total_tris = 0
    for mesh in meshes:
        if not isinstance(mesh, dict):
            continue
        for prim in mesh.get("primitives") or []:
            if not isinstance(prim, dict):
                continue
            mode = int(prim.get("mode", 4))  # 4 == TRIANGLES
            attrs = prim.get("attributes") or {}
            pos_idx = attrs.get("POSITION")
            if mode == 4:  # TRIANGLES
                idx_acc_i = prim.get("indices")
                if isinstance(idx_acc_i, int) and 0 <= idx_acc_i < len(accessors):
                    total_tris += int(accessors[idx_acc_i].get("count", 0)) // 3
                elif isinstance(pos_idx, int) and 0 <= pos_idx < len(accessors):
                    total_tris += int(accessors[pos_idx].get("count", 0)) // 3
            elif mode in (5, 6):  # TRIANGLE_STRIP / TRIANGLE_FAN
                idx_acc_i = prim.get("indices")
                src_i = idx_acc_i if isinstance(idx_acc_i, int) else pos_idx
                if isinstance(src_i, int) and 0 <= src_i < len(accessors):
                    count = int(accessors[src_i].get("count", 0))
                    if count >= 3:
                        total_tris += count - 2

    gmin = [float("inf"), float("inf"), float("inf")]
    gmax = [float("-inf"), float("-inf"), float("-inf")]
    has_bounds = False

    def _expand_world_box(lmin: tuple[float, float, float], lmax: tuple[float, float, float], wm: list[float]) -> None:
        nonlocal has_bounds
        has_bounds = True
        for x in (lmin[0], lmax[0]):
            for y in (lmin[1], lmax[1]):
                for z in (lmin[2], lmax[2]):
                    tx, ty, tz = _transform_point(wm, (x, y, z))
                    gmin[0] = min(gmin[0], tx)
                    gmin[1] = min(gmin[1], ty)
                    gmin[2] = min(gmin[2], tz)
                    gmax[0] = max(gmax[0], tx)
                    gmax[1] = max(gmax[1], ty)
                    gmax[2] = max(gmax[2], tz)

    def _walk_node(node_idx: int, parent_mat: list[float], stack: set[int]) -> None:
        if not (0 <= node_idx < len(nodes)) or node_idx in stack:
            return
        node = nodes[node_idx]
        if not isinstance(node, dict):
            return
        stack.add(node_idx)
        world_mat = _mat4_mul(parent_mat, _mat4_from_node(node))
        mesh_idx = node.get("mesh")
        if isinstance(mesh_idx, int) and 0 <= mesh_idx < len(meshes) and isinstance(meshes[mesh_idx], dict):
            lb = _mesh_local_bounds(meshes[mesh_idx], accessors)
            if lb is not None:
                _expand_world_box(lb[0], lb[1], world_mat)
        for child_idx in node.get("children") or []:
            if isinstance(child_idx, int):
                _walk_node(child_idx, world_mat, stack)
        stack.discard(node_idx)

    # Traverse scenes -> nodes TRS/matrix hierarchy so cm-to-m root scales (e.g. 0.01) apply accurately
    if scenes and nodes:
        scene_idx = int(doc.get("scene", 0))
        scene_list = [scenes[scene_idx]] if 0 <= scene_idx < len(scenes) else scenes
        for sc in scene_list:
            if not isinstance(sc, dict):
                continue
            for root_idx in sc.get("nodes") or []:
                if isinstance(root_idx, int):
                    _walk_node(root_idx, _mat4_identity(), set())

    # Fallback: raw mesh bounds if file has meshes without scene node references
    if not has_bounds:
        ident = _mat4_identity()
        for mesh in meshes:
            if isinstance(mesh, dict):
                lb = _mesh_local_bounds(mesh, accessors)
                if lb is not None:
                    _expand_world_box(lb[0], lb[1], ident)

    if has_bounds:
        bbox_min = (round(gmin[0], 4), round(gmin[1], 4), round(gmin[2], 4))
        bbox_max = (round(gmax[0], 4), round(gmax[1], 4), round(gmax[2], 4))
        dims = (
            round(max(0.0, gmax[0] - gmin[0]), 4),
            round(max(0.0, gmax[1] - gmin[1]), 4),
            round(max(0.0, gmax[2] - gmin[2]), 4),
        )
    else:
        bbox_min = None
        bbox_max = None
        dims = None

    return GlbHeaderStats(
        mesh_count=len(meshes),
        tris=total_tris,
        image_count=len(images),
        dims_m=dims,
        bbox_min=bbox_min,
        bbox_max=bbox_max,
    )


def parse_glb_header(path: str | pathlib.Path) -> GlbHeaderStats:
    """Read a GLB binary JSON chunk header without invoking Blender."""
    p = pathlib.Path(path)
    with p.open("rb") as fh:
        header = fh.read(12)
        if len(header) < 12:
            raise ValueError(f"Invalid GLB header (truncated): {p}")
        magic, version, _total_length = struct.unpack("<III", header)
        if magic != GLB_MAGIC:
            raise ValueError(f"Not a valid GLB file (magic={magic:#x}): {p}")
        if version != 2:
            raise ValueError(f"Unsupported GLB version {version} in {p}")
        chunk_hdr = fh.read(8)
        if len(chunk_hdr) < 8:
            raise ValueError(f"Missing GLB JSON chunk header: {p}")
        chunk_len, chunk_type = struct.unpack("<II", chunk_hdr)
        if chunk_type != GLB_CHUNK_JSON:
            raise ValueError(f"First GLB chunk is not JSON (type={chunk_type:#x}): {p}")
        raw_json = fh.read(chunk_len)
        if len(raw_json) < chunk_len:
            raise ValueError(f"Truncated GLB JSON chunk in {p}")
    doc = json.loads(raw_json.decode("utf-8"))
    return _parse_gltf_json_stats(doc)


def compute_vram_warning(category: str, tris: int | None, size_kb: float) -> str | None:
    """Flag RTX 3050 8 GB VRAM triangle/size budget overages."""
    if tris is not None:
        if category == "characters" and tris > 25_000:
            return f"hero_tris>{25000} ({tris})"
        if category == "props" and tris > 8_000:
            return f"prop_tris>{8000} ({tris})"
        if category == "hair_wardrobe" and tris > 12_000:
            return f"wardrobe_tris>{12000} ({tris})"
        if category == "vehicles" and tris > 25_000:
            return f"vehicle_tris>{25000} ({tris})"
        if category in ("cities", "rooms") and tris > 80_000:
            return f"env_tris>{80000} ({tris})"
    if size_kb > 40_960.0:
        return f"file_size_mb>{40} ({size_kb / 1024.0:.1f} MB)"
    return None


def scan_assets_directory(assets_root: str | pathlib.Path | None = None) -> dict[str, dict[str, Any]]:
    """Scan canonical assets/ subfolders and return catalog mapping asset_id -> metadata."""
    root = pathlib.Path(assets_root or DEFAULT_ASSETS_ROOT).resolve()
    catalog: dict[str, dict[str, Any]] = {}

    for category in ASSET_CATEGORIES:
        cat_dir = root / category
        if not cat_dir.is_dir():
            continue
        allowed = SUPPORTED_EXTENSIONS[category]
        for fp in sorted(cat_dir.rglob("*")):
            if not fp.is_file():
                continue
            ext = fp.suffix.lower()
            if ext not in allowed:
                continue
            rel = fp.relative_to(root).as_posix()
            sub_stem = fp.relative_to(cat_dir).with_suffix("").as_posix()
            asset_id = f"{category}/{sub_stem}"
            size_kb = round(fp.stat().st_size / 1024.0, 2)

            tris: int | None = None
            dims_m: list[float] | None = None
            mesh_count: int | None = None
            image_count: int | None = None

            if ext == ".glb":
                try:
                    stats = parse_glb_header(fp)
                    tris = stats.tris
                    dims_m = list(stats.dims_m) if stats.dims_m is not None else None
                    mesh_count = stats.mesh_count
                    image_count = stats.image_count
                except Exception as exc:
                    entry: dict[str, Any] = {
                        "category": category,
                        "rel_path": f"assets/{rel}",
                        "size_kb": size_kb,
                        "tris": None,
                        "dims_m": None,
                        "vram_warning": f"glb_parse_error: {exc}",
                    }
                    catalog[asset_id] = entry
                    continue
            elif ext == ".gltf":
                try:
                    doc = json.loads(fp.read_text(encoding="utf-8"))
                    stats = _parse_gltf_json_stats(doc)
                    tris = stats.tris
                    dims_m = list(stats.dims_m) if stats.dims_m is not None else None
                    mesh_count = stats.mesh_count
                    image_count = stats.image_count
                except Exception as exc:
                    catalog[asset_id] = {
                        "category": category,
                        "rel_path": f"assets/{rel}",
                        "size_kb": size_kb,
                        "tris": None,
                        "dims_m": None,
                        "vram_warning": f"gltf_parse_error: {exc}",
                    }
                    continue

            warning = compute_vram_warning(category, tris, size_kb)
            entry = {
                "category": category,
                "rel_path": f"assets/{rel}",
                "size_kb": size_kb,
                "tris": tris,
                "dims_m": dims_m,
                "vram_warning": warning,
            }
            if mesh_count is not None:
                entry["mesh_count"] = mesh_count
            if image_count is not None:
                entry["image_count"] = image_count
            catalog[asset_id] = entry

    return catalog


def write_asset_catalog(
    assets_root: str | pathlib.Path | None = None,
    out_path: str | pathlib.Path | None = None,
) -> tuple[pathlib.Path, dict[str, dict[str, Any]]]:
    """Scan assets/ and write assets/catalog.json."""
    root = pathlib.Path(assets_root or DEFAULT_ASSETS_ROOT).resolve()
    dest = pathlib.Path(out_path).resolve() if out_path else (root / "catalog.json")
    catalog = scan_assets_directory(root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return dest, catalog


def load_asset_catalog(catalog_path: str | pathlib.Path | None = None) -> dict[str, dict[str, Any]]:
    """Load assets/catalog.json, returning an empty dict if it does not exist yet."""
    path = pathlib.Path(catalog_path) if catalog_path else (DEFAULT_ASSETS_ROOT / "catalog.json")
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def resolve_catalog_asset(
    asset_id: str,
    catalog_path: str | pathlib.Path | None = None,
    workspace_root: str | pathlib.Path | None = None,
) -> pathlib.Path | None:
    """Resolve a short catalog_id (e.g. 'cities/house_blue') to an existing Path, or None."""
    key = asset_id.strip().replace("\\", "/")
    if not key:
        return None
    catalog = load_asset_catalog(catalog_path)
    entry = catalog.get(key)
    if not isinstance(entry, dict):
        return None
    rel_path = entry.get("rel_path")
    if not isinstance(rel_path, str) or not rel_path:
        return None
    root = pathlib.Path(workspace_root).resolve() if workspace_root else DEFAULT_ASSETS_ROOT.parent.resolve()
    candidate = pathlib.Path(rel_path)
    if not candidate.is_absolute():
        candidate = (root / candidate).resolve()
    return candidate if candidate.exists() else None
