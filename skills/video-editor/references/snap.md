# Snap template (grid background, cards above, speaker window below)

A short-form style for talks and explainers. Modelled on the team's second reference reel (measured from a 720x1280 reel, scaled to
1080x1920). The 4:5 `square` and `fill` layouts of `render_shorts.py` are not used here; this is its own renderer, `render_snap.py`.

## What it looks like
- **Background:** light grid. **Speaker:** in a rounded window (x 60..660, top 667, runs off the bottom edge), with the cap and hair rising
  over the top edge (a person cut-out, computed on every frame; `--no-popout` turns it off).
- **Cover (first ~2.5 s):** blue title pill, subtitle, tilted mono chips around the title.
- **Cards in the top zone, each timed to a spoken phrase:** `tiles` (heading plus tiles that tick as each is said, optional chain arrows),
  `stat` (count-up number with dots). A `tiles` card with 3 or more tiles goes **card-only**: speaker hidden, dark captions.
- **Full-frame moments:** the speaker fills the screen with a tilted blue tag pill; fades in over 0.3 s and out over 0.25 s.
- **Captions:** Inter 600, up to 3 words (split so a line never passes about 18 letters), the spoken word on a pale box.
- No name tag, lower third or end card (the reference has none).

## First time on a machine
1. `python3 scripts/check_env.py --need shorts --motion` and handle its install list (ffmpeg, Python packages, Node.js 22 and HyperFrames),
   asking the user first, as in the main steps.
2. **Ask the user**, then `python3 scripts/render_snap.py --setup`: downloads the 4.6 MB person-cutout model (u2netp, Apache 2.0) from the
   rembg GitHub release to `~/.krithi/video/models/`, checked against a fixed SHA-256. Without it the render stops (or use `--no-popout`).
3. Fonts are bundled in `assets/snap/fonts` (Inter, SIL OFL); JetBrains Mono comes from `assets/brand/fonts`.

## Steps for a clip
1. Do the shared steps (probe, transcribe, find dead air, `sentences.py`, `validate_clips.py`) and get the clip list approved, as usual.
   The clip's filler, pause and false-start trim applies here exactly as in the other styles (`remove_fillers: false` keeps them).
2. Write `snap.json` next to `clips.json` (start from `snap.example.json`, which is the Krithi clip; change every word to what the new
   speaker says). Then show the user a plain list of the cover text, every card (heading, tiles, the phrase that triggers each) and every
   full-frame moment, and **wait for approval before rendering**.
3. Preview, then final, each into a new folder:
   ```bash
   python3 scripts/render_snap.py --source J/source.json --clips J/clips.resolved.json --transcript J/transcript.json \
      --analysis J/analysis.json --snap J/snap.json --id 1 --out-dir J/renders/snap1 [--preview]
   python3 scripts/check_quality.py --source J/source.json J/renders/snap1/clip.mp4
   ```
   It writes `clip.mp4`, `clip.srt`, `meta.md`, `frame0.png`, `frame1.png`. Time: about 12 to 15 minutes for 70 s at 1080x1920 on 8 CPUs
   (the cut-out is most of it); a `--preview` is half size and quicker. Run it in the background.
4. Report as usual, and say what was not checked (motion and audio by eye and ear, any "um" the transcript never wrote).

Quality: the final encode defaults to crf 8 (the brand's crf 15 can fall under the source bitrate on flat graphics and fail
`check_quality`); `--brand-quality` uses the brand file's value instead. Output cannot be sharper than the recording: the full-frame
moments enlarge a 1080p source about 1.8 times and look soft; the window shots enlarge it about 1.15 times.

## snap.json
```
{ "cover": {"title": "...", "subtitle": "...", "chips": ["...", up to 8], "seconds": 2.4},
  "cards": [ {"kind": "tiles", "heading": "...", "tiles": [{"title": "...", "sub": "/word", "icon": "...", "say": "spoken words"}], "chain": true},
             {"kind": "stat", "value": "1.5", "unit": "years", "label": "...", "dots": 18, "say": "spoken words"} ],
  "full":  [ {"say": "spoken words", "seconds": 2.2, "pill": {"text": "...", "icon": "tag"}} ] }
```
Everything is timed by `say` (words from the transcript, as spelled there), never by seconds. A phrase that is not spoken stops the render.
Text on screen comes only from what was said (rule 3 of the skill). Cards with 3 or more tiles hide the speaker; `"panel": "full"` or
`"compact"` forces either. A full-frame moment starts a few words before its `say` phrase ends the previous card, so put its phrase at
the beginning of the sentence it belongs to (give it 2 seconds or more before the clip ends).

## Tuning (all in `render_snap.py`)
- `POP` (130): how far the head may rise above the window. Too small clips the hair flat; too large and the head sticks out more than
  the reference (about 80 px). `zoom` (1.15) and `face_at` (0.45) in the `detect(...)` call set head size and height.
- Checks that caught real faults: scan the top rows of the pop-out area for hair contact; compare consecutive frames for ghosting
  (matte every frame, edge eroded and blurred); scan the caption band for text touching the frame edge.
- Known limits: icons instead of photos or logos; Inter is close to, not confirmed identical to, the reference's face; motion timing was
  read from still frames of the reference; a very wide caption word can still overflow.
