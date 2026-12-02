# Promo style

A short vertical motion-graphics video with no camera footage, told by a voiceover. Modelled on the team's product promo:
a purple-to-navy gradient, a small header line, a big title, scenes in the middle and word-by-word captions
in the lower third.

## The basics

- `render_promo.py` takes a voiceover file, its transcript and a `promo.json`, and renders `promo.mp4`, `promo.srt` and `cover.png`.
- The voiceover is any audio file (MP3, WAV, M4A) or the audio of a video. The voice is made with HeyGen's tool (see "The voice" below) or brought by the user. Run `probe.py` on the
  file and `transcribe.py` on the result so every word has a time.
- `promo.json`, all optional: `title` (up to 28 characters; it belongs to the content, so use one only when one thing is being
  introduced, for example "Meet Krithi"), `accent` (the part of the title shown in the accent colour), `header` (up to 48
  characters, small, in capitals; defaults to the brand's line), `highlights` (spoken words or phrases shown in the accent colour when spoken).
- Written numbers that speech recognition splits ("4" ",200", "20" "%") are put back together in the captions (4,200 and 20%).
- Captions stay on screen as a phrase: spoken words white, key words in the accent colour, words still to come dim. A phrase ends at
  punctuation, at a pause of 0.45 s, or after 5 words.
- The picture runs 0.3 s before the voice and 0.8 s after the last word. Usual length 20 to 90 s, at most 150 s.
- `--check` validates `promo.json` without rendering; `--preview` makes a half-size render; a render never overwrites an earlier one.
- Proportions are in `brand.json` under `shorts.promo` (defaults in `promo.py`).

## Scenes (step two)

`promo.json` may hold `"scenes": [...]`. A scene is `{"type", "say", "data"}`: `say` is the spoken words that start it (checked
against the transcript; scenes must be in the order spoken), `data` holds the words shown, which always come from the script.
A scene stays until the next one starts. Parts (a stage, a trail line, an outcome row) may carry their own `say`; a part without
one follows the part before it. They sit between the title (or the header, with no title) and the captions, at the scene's own size.

| type | shows | data |
|---|---|---|
| `pile` | a box filling with tickets, optionally with a climbing count | `label`, `cards` (a whole number, 1 to 12; not a list); `count_label`, `from`, `to` only when the script gives the numbers (no `to`, no count) |
| `timeline` | dots on a line lighting up in turn | `nodes`: [{`label`, `say`}] (2 to 6; a label is at most 10 characters with 6 nodes, 13 with 5, 18 with 4, and the first and last labels line up with their dots so they stay inside the frame) |
| `stages` | rows, each with a status pill; the active row is outlined and its pill resolves | `head_left`, `head_right`, `stages`: [{`title`, `sub`, `pill`, `state` done/auto, `say`, `done_say`}] (up to 5) |
| `grid` | a grid of cells under a label that is struck out | `label`, `rows` (1 to 3), `cols` (1 to 10), `cell_label`, `strike_say` |
| `stat` | one big number with a unit and a label, and an optional "before" figure struck out above it | `value` (up to 7 characters; a plain number counts up to it), `unit`, `label`, `before`, `strike_say` (when the before figure is struck), `value_say` (when the number appears) |

`strike_say` and `value_say` are words that are really spoken, in the transcript's spelling and in that order (for example `went from` for the strike and `to 78` for the number). A scene should start at the words of its first part: `--check` warns when it would show little for more than 2 s.
| `boundary` | a box with a label, a badge, a trail and chips | `label`, `badge`, `trail_label`, `trail`: [{`text`, `say`}] (up to 4), `chips` (up to 3), `chips_say` |
| `outcomes` | "give it X, get back Y" rows | `heading`, `rows`: [{`kicker`, `from`, `to`, `sub` (a smaller line of detail under the row), `say`}] (up to 4) |
| `equation` | a short statement | `left` (optional: the part before the lines, such as "Krithi ="), `lines`: [{`text`, `style` accent/pink/plain, `say`}] (up to 3) |
| `end` | the closing card | `name` and `accent` are written one after the other and the accent is coloured (`"name": "lowtouch", "accent": ".ai"` shows lowtouch.ai; do not repeat the name in the accent); left out, the brand's name is used. `kicker` (small capitals under the name, for example the product line), `line` (the call to action), `button`, `button_say`, `url` (the web address, and a contact if one is given; left out, the brand's address from `brand.json` is used) |
| `custom` | the fallback: checked HTML and CSS with preset reveals (same rules as the explainer's custom scenes) | `html`, `css`, `anim` |

A small example (title kept on screen, three scenes; every word on screen is from the script):

```json
{"title": "Meet Krithi", "accent": "Krithi", "highlights": ["approves", "your own network"],
 "scenes": [
  {"type": "timeline", "say": "Krithi reads the diff", "data": {"nodes": [{"label": "Read"}, {"label": "Comment"}, {"label": "Flag"}]}},
  {"type": "outcomes", "say": "A human reviewer", "data": {"heading": "The reviewer decides", "rows": [{"kicker": "Approve", "from": "Low risk change", "to": "Merged", "say": "approves"}, {"kicker": "Reject", "from": "Risky change", "to": "Sent back", "say": "rejects"}]}},
  {"type": "end", "say": "Book a demo", "data": {"name": "lowtouch", "accent": ".ai", "button": "Book a demo", "button_say": "Book a demo", "url": "www.lowtouch.ai"}}]}
```

The frame is laid out as in the reference: the lower fifth is left clear on purpose (the platform's own buttons sit there), so
captions are at about 70% of the height. The title, if any, stays for the whole video, the end card included.
`say` phrases must be words as the transcript has them, which can differ from the script (the transcript has "Q &A" where the
script says "QA"); `--check` says when a phrase is not found. Scenes are scaled up to fill the space between the title and the captions, as far as their text allows (longer text or more items scale less, so nothing overflows or wraps). The header line (`header`) is the brand name unless the file sets one; add a short tag from the brief, such as `LOWTOUCH.AI · CODE REVIEW`.
Rows (outcomes) and trail lines (boundary) are on screen from the start as faint placeholders and fill in when their words are spoken, so a scene never sits empty.
Rows must say something: `--check` warns when a row's two sides repeat each other ("Flag" and "Flagged") or two rows are the same. Add a `sub` line from the brief, use fewer rows, or choose another scene.
A scene on screen for more than about 10 s (a small one) or 14 s
is flagged: add a scene or split the beat.

`render_promo.py --check` validates the scenes (and measures custom ones) without rendering. Scenes are drawn with HyperFrames
(see `motion.md`); with `--motion off`, or when it is not installed, the video renders without them and says so. A full-size render of a
52 s promo with eight scenes took about 2 minutes 10 seconds on the test machine (about 100 s of it the scenes).

## Script check

`promo_script.py script.txt --seconds 45 --out voice.txt` estimates the spoken length (about 2.5 words a second), flags sentences
over 20 words and tokens a voice may misread (digits, symbols, web addresses, capital-letter abbreviations), and writes the cleaned
text one sentence a line for the voice tool. The workflow is in `SKILL.md`, section "Promo (no recording)".

## The voice

`promo_voice.py` makes the voiceover with HeyGen's own tool (`heygen`, installed from HeyGen's official installer; Linux and macOS, WSL on
Windows) signed in with `heygen auth login --oauth`. That sign-in is paid from the HeyGen plan's credits (checked on the Creator plan:
a 723-character, 50-second script cost 1 credit; the API wallet stays at $0). `status` shows the account and credits, `voices` searches
HeyGen's public voices (use one or two words as the query), and `speak` sends the approved script and saves the audio. The script leaves
the machine, so the agent asks first. The default voice is in `brand.json` under `voice`. A speed setting works only for professional
clones, not for the public voices; a mispronounced name can be fixed with an IPA hint in the text.

## Not built yet

Building a promo from a reference video. There is no mascot: promos do not use one.
