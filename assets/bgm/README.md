# Drop-In BGM Library (`assets/bgm/`)

Drop any `.mp3`, `.wav`, or `.ogg` background music track here to use in `blender-cinema-studio` videos:

- Reference it directly in a project's `story.json` via `"audio_path": "../../assets/bgm/my_track.mp3"` or pass `--bgm assets/bgm/my_track.mp3` to `build_audio.py` / `finish_video.py`.
- When `assets/bgm/` is empty, project audio builders automatically fall back to procedural mood synth beds (`anti-slop-studio`'s `bgm_director.py`) with automatic vocal-pocket EQ and twist silence drops.
- Keep audio files royalty-free / CC0; binary media files are gitignored while this folder stays tracked.
