# Assets Directory (v4 Scalable `.glb` Library)

Drop external 3D assets, textures, HDRIs, and audio stems here (all binary media files are gitignored; `.gitkeep`, `README.md`, and `assets/catalog.json` remain tracked).

## Canonical Subfolders

| Folder | Contents | Reference Budget (RTX 3050 8 GB) |
|---|---|---|
| `assets/cities/` | Modular streets, houses, shops, lampposts, sidewalks | Modular kits with shared textures; instanced via Collection Instancing |
| `assets/rooms/` | Interiors, furniture kits, cut-away rooms | Modular pieces, `512px–1K` shared textures |
| `assets/characters/` | Rigged `.glb`/`.fbx` hero & NPC characters | `5,000–20,000` tris (warn `>25,000`), `1K` max textures |
| `assets/hair_wardrobe/` | Sculpted `.glb` hair, caps, hoods, glasses, hats | Snaps onto `HeadPivot` via `attach_head_accessory_glb()` |
| `assets/props/` | Handheld & storytelling props | `500–4,000` tris (warn `>8,000`), `512px` textures |
| `assets/vehicles/` | Cars, trucks, buses | Low/mid-poly, shared glass/wheel materials |
| `assets/textures/` | Optional `1K` PBR maps (albedo/roughness/normal) & frost masks | Used by tactile fabric/glass shaders |
| `assets/bgm/` | Royalty-free background music tracks (`.mp3`/`.wav`/`.ogg`) | Passed via `--bgm` or `story.json` |
| `assets/sfx/` | Foley & impact cues (`.wav`/`.mp3`/`.ogg`) | Mixed into 4-stem `-14.0 LUFS` master |

## Indexing & Story References

After dropping new assets into any subfolder, refresh `assets/catalog.json` without launching Blender:

```powershell
py -3.14 scripts/index_assets.py
```

In `story.json`, reference assets by direct `path` **or** short `catalog_id`:

```json
{ "name": "BlueHouse", "catalog_id": "cities/house_blue", "location": [-8.0, 4.0, 0.0], "target_height": 5.5 }
```
