"""Scan assets/ and write assets/catalog.json without launching Blender.

Usage:
  py -3.14 scripts/index_assets.py
  py -3.14 scripts/index_assets.py --assets-dir assets --out assets/catalog.json
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from blender_cinema.asset_catalog import write_asset_catalog  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Index GLB/FBX/texture/audio assets into assets/catalog.json.")
    parser.add_argument("--assets-dir", default=str(ROOT / "assets"), help="Root assets folder to scan")
    parser.add_argument("--out", default=None, help="Output JSON path (defaults to <assets-dir>/catalog.json)")
    args = parser.parse_args()

    dest, catalog = write_asset_catalog(args.assets_dir, out_path=args.out)
    warnings = [aid for aid, meta in catalog.items() if meta.get("vram_warning")]
    print(f"CATALOG_INDEXED path={dest} total={len(catalog)} warnings={len(warnings)}")
    for aid in warnings:
        print(f"  WARN {aid}: {catalog[aid]['vram_warning']}")


if __name__ == "__main__":
    main()
