---
name: story-script-director
description: >-
  Dual-mode Storytelling, Viral Hooks & ElevenLabs Script Skill for anti-slop-studio.
  Blends H:\viral radar (last30days gap finder, ig-reel 26 hooks + hookscore.py + beats.py,
  ig-human slop stripper) with long-form YouTube emotional storytelling, retention re-hooks,
  visual/stickman/B-roll cue tagging, and clean ElevenLabs web-app voiceover preparation.
version: 1.0.0
---

# Story Script Director (YouTube + Future Instagram + ElevenLabs)

Use this skill whenever writing a script for a **YouTube animated/documentary video** OR a **future Instagram Reel / Short** inside `anti-slop-studio`.

---

## Step 0: Find Underserved Viral Topics (`H:\viral radar`)

Before guessing a topic, find high-demand, low-supply angles with `last30days`:

```powershell
& "H:\viral radar\.venv\Scripts\python.exe" "H:\viral radar\repos\last30days-skill\skills\last30days\scripts\last30days.py" "<niche or question>"
```

For Instagram outlier tracking & weekly planning later, use `H:\viral radar\repos\instagram-agent-skill\skills\ig-viral\swipe.py` and `ig-plan\SKILL.md`.

---

## Step 1: Choose Script Mode

### Mode A — YouTube Storytelling / Animated Documentary (3–15 min)
Built for **emotional depth, tension, and high retention**:
1. **0:00–0:30 Cold Open (No Greeting / No Preamble):**
   - Pay off the title/thumbnail in line 1 (never `"Hey guys, welcome back"` or `"In this video"`).
   - Establish **stakes** (a human, financial, or emotional cost) and open a **curiosity loop** whose answer only arrives after Act 2.
2. **Emotional Depth Rules:**
   - **Specificity over generalities:** Use real names, exact dates, exact dollar/time costs, and small sensory details instead of vague adjectives.
   - **Character perspective:** Anchor big ideas in one person's struggle, mistake, or secret motive (`stickman/character host`).
   - **Varied sentence cadence:** Mix 12–16 word narrative setups with punchy 3–5 word reveals (`[PAUSE 0.4s]`).
3. **Retention Pacing & Visual Sync:**
   - Insert a **re-hook or perspective twist every 45–90 seconds** to beat mid-video drop-offs.
   - Tag visual changes every **1.6–2.5 seconds** using inline cue brackets so Remotion stays dynamic:
     `[SCENE: ...]`, `[STICKMAN: shocked / pointing / writing]`, `[BROLL: ...]`, `[3D: ...]`, `[TEXT: 3-WORD POP]`, `[SFX: whoosh / impact / tick]`, `[PAUSE 0.5s]`.

### Mode B — Instagram Reels / Shorts (`15–45s`, Future Growth)
Follow `H:\viral radar\repos\instagram-agent-skill\skills\ig-reel\SKILL.md`:
1. Pick 3 distinct hook formulas from `H:\viral radar\repos\instagram-agent-skill\skills\ig-reel\hooks.json` (26 formulas).
2. Write the **spoken hook** (`<=2s`) and **on-screen hook** (`<=6 words`, frame 1, safe zone) separately.
3. Structure: `Hook (0-2s)` -> `Stake (2-7s)` -> `Body (1 idea/beat, frame change every beat)` -> `Payoff + Loop (echo a hook word)`.
4. Verify beat timings with:
   ```powershell
   & "H:\viral radar\.venv\Scripts\python.exe" "H:\viral radar\repos\instagram-agent-skill\skills\ig-reel\beats.py" "script\my_reel.txt" --target 30
   ```

---

## Step 2: Humanize & Prep for ElevenLabs Web App

Save your drafted script with inline `[CUE: ...]` tags into `script/<slug>_draft.md`, then run:

```powershell
py -3.14 pipeline/prep_voiceover.py --script "script/<slug>_draft.md"
```

This automatically:
1. Strips `[SCENE]` / `[BROLL]` / `[SFX]` tags and converts `[PAUSE Xs]` into natural `...` breath pauses.
2. Runs `H:\viral radar`'s **`ig-human` (`humanize.py` + `detect.py`)** to remove AI slop words, em-dashes, and robotic phrasing.
3. Scores the opening hook via **`hookscore.py`** (aim for `>= 50`).
4. Writes:
   - `script/<slug>_voiceover.txt` → Paste directly into the **ElevenLabs web app** and download the `.mp3` into `assets/`.
   - `script/<slug>_storyboard.md` → Reference cue table for building the Remotion timeline (`remotion-engine/`) and SFX triggers (`audio_master.py`).

If `detect.py` flags structural tells (`"It's not just X, it's Y"`, rule-of-three triads, `"The result?"`), rewrite those lines by hand before generating ElevenLabs audio.
