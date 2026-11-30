# Build Log

What was built in each phase, what went wrong, and how it was fixed.

This file is written as the work happens, not afterwards. It feeds the written
report directly — the "issues faced" sections are the interesting part of the
report, not something to hide.

---

# Phase 0 — Setup

*22 October 2026 — decisions made, environment not yet created*

## 1. Initial build

No code yet. The brief was read and the starting decisions recorded:

- **What to build:** a browser-based annotation tool with two kinds of AI help —
  click-to-segment and auto-suggested boxes — plus export and built-in
  measurement of effort. See `design.md`.
- **Stack:** Python 3.11, FastAPI back end, plain JavaScript canvas front end,
  SQLite. See `tech.md`.
- **Seven project documents** created before any code, so decisions and problems
  are recorded as they happen.

## 2. Issues faced

**(a) The brief rules out the obvious shortcut.**
Mature open-source annotation tools (CVAT, Label Studio) already have SAM
integrations. The brief forbids forking or wrapping them, so the canvas, shape
editing, storage and export all have to be written from scratch.

**(b) The machine's default Python cannot use the GPU.**
Default is Python 3.14; PyTorch has no CUDA build for it. Known from earlier
projects on this machine — it would otherwise surface only in Phase 3, when the
first model is loaded.

**(c) 4 GB of GPU memory.**
The RTX 3050 rules out the large segmentation models, and two models (segmenter
and detector) have to share the card.

**(d) No C++ build tools on Windows.**
Packages that compile native code during install (and Node packages using
node-gyp) fail on this machine.

**(e) The evaluation requirement depends on data that must be collected from the start.**
"Show how much effort the assistance saves" needs measurements of manual
labelling. If timing is only added at the end, the manual baseline has to be
redone.

## 3. How it was solved

**(a)** Accepted as a design constraint and stated explicitly in `design.md`.
The project builds its own canvas and uses pretrained *models* (allowed if cited),
not pretrained *tools*.

**(b)** Use `py -3.11 -m venv .venv`. Check of the constraint imposed by the
*last* phase (model inference) before building the *first* one.

**(c)** Choose small variants: SAM 2 tiny (MobileSAM as fallback) and YOLO
nano/small. The segmenter's image encoder runs once per image and its embedding
is cached, so per-click cost stays low.

**(d)** Prefer packages with Windows wheels; plain JavaScript front end with no
npm build step.

**(e)** Interaction logging (clicks, keys, time per image) becomes part of
Phase 1, and evaluation gets its own phase (Phase 5).

---

# Phase 1a — Labelling script for ECHOSCAPE (core, crude interface)

*22 October 2026 — built and checked on real data; not yet used by a human*

## 1. Initial build

The Deep Learning project (ECHOSCAPE, due 8 Nov) needs land-cover labels this
week, three weeks before this project is due (29 Nov). Rather than write a
throwaway labeller there and start from zero here, the reusable part was built
now, with a deliberately disposable interface on top:

- `core.py` — no interface. Loads a GeoTIFF, region-grows from a click, assigns
  classes to a uint8 mask, saves it on the source grid, logs every interaction.
- `label.py` — a matplotlib window (click, keys 0–6, `+`/`-` tolerance, `v` view,
  `n`/`p` month, `s` save, `q` quit). To be replaced by the browser canvas.

**Region growing:**
1. Six spectral bands, each scaled by its 2–98 percentile range and smoothed 5×5.
2. The reference spectrum is the median of a 5×5 window around the click.
3. Pixels within an RMS-distance tolerance become candidates; a 3×3 opening cuts
   one-pixel bridges.
4. The connected component containing the click is kept, with holes filled.

It takes about 0.04 s per click and 0.13 s per month for feature preparation.

**Logging:** every click, tolerance change, assignment and save goes to
`logs/clicks.jsonl`, with a timestamp, the time since the previous event, the
region size and the pixels changed. This is the manual baseline for Phase 5,
collected from the first real image.

## 2. Issues faced

**(a) The silent failure: a mask on a slightly different grid.** A one-pixel
shift would make every label describe the wrong ground. Nothing would crash, and
the Deep Learning model would just come out worse, blamed on the model.

**(b) The right tolerance is not obvious.** On the Kenya scene, with 12 random
seeds, the median region size jumped from about 30 px at tolerance 0.06 to about
150,000 px at 0.22. At 0.16 with heavy smoothing, regions leaked across different
land covers.

**(c) matplotlib's built-in keyboard shortcuts clash with labelling keys.** `s`
saves the figure, `q` closes the window, `p` and `o` are pan and zoom, and so on.

**(d) The headless test crashed on click.** With no GUI backend there is no
toolbar, so `toolbar.mode` raised an error.

## 3. How it was solved

**(a)** The mask is written with the source file's own rasterio profile. It is
written to a temporary file first, reopened, and must have identical CRS,
transform, width, height and pixel content before it replaces the previous save.
`python core.py <tif> <outdir>` runs the same round trip as a self-test, with
marker pixels in opposite corners to catch flips. It passed on the real Kenya
tile.

**(b)** Rendered six combinations of smoothing and tolerance over the false-colour
image and compared them by eye. 5×5 smoothing at tolerance 0.12 gave coherent
zones without crossing obvious land-cover boundaries, so that is the default.
Tolerance stays adjustable live with `+`/`-`, and every change is logged, since
how often a user corrects the tool is itself evaluation data.

**(c)** Cleared every `keymap.*` entry. Zoom and pan stay available through the
toolbar buttons, and clicks are ignored while zoom or pan is active.

**(d)** The click handler now checks that a toolbar exists before reading its
mode. Afterwards the whole loop was driven on a scratch copy of the data: click,
assign, `+`, assign, change view, change month, quit. The saved mask reloaded
with the expected class counts.

## Phase 1a, first real use — 24 October 2026

**(e) The first user could not work out what to do after clicking.**
Yuvraj opened Mannheim, clicked zones, and got stuck. The click log shows it
plainly:

- **16 clicks, 0 class assignments, 1 save.**
- The yellow selection is only a preview until a number key is pressed, but
  nothing on screen said so.
- The class names appeared nowhere; the only cue was a long one-line title.

The log measured a usability failure before anyone described it, which is
exactly what it is for.

**(f) Month parsing broke on region names containing an underscore.**
The title took the month as `stem.split('_')[1]`. For `nile_delta` and
`egypt_desert` that returns "delta" and "desert". The same mistake on the Deep
Learning side made two regions look empty when all 12 months were on disk.

**How it was solved** (edited by the Deep Learning session at Yuvraj's request,
while he was mid-labelling; reviewed here):

- **(e)** The window became two panels: the image, plus a legend panel.
  - The legend shows the six classes with colour, key and name, **and what each
    looks like in the false-colour view** ("deep dark red" = trees). Knowing
    what to look *for* was the part that unblocked him.
  - It shows the share of the image already in each class.
  - A large "% labelled" figure has a progress bar and a marker at 40% saying
    "40% is plenty".
  - The title adds "<- press 1-6" while a selection is pending.
- **(f)** The month now comes from a `YYYY-MM` regex match, not a position.
  **Lesson:** match the shape of the thing you want; never count separators.

**For the report:** the first-run log (many clicks, no assignments) is a
concrete example of interface discoverability. It is the before-picture for any
UI improvement measured in Phase 5. The web app should show class names and
"what to do next" on screen from the start.

**(g) The user had the wrong idea of which image the model learns from.**
After labelling for a while, Yuvraj asked for "the radar image I label, plus a
colour one beside it". He believed the red-and-cyan false-colour picture was
radar. It is Sentinel-2 optical. He had never seen the Sentinel-1 radar the
model actually trains on.

**Solved** (Deep Learning session, at his request; reviewed here): the window
became **three panels: optical (clickable) | radar (view only) | legend.**

- The radar panel shows that month's Sentinel-1 as a false-colour picture of VV,
  VH and VV−VH in decibels. It is cached per month and is for display only.
- **The label mask and the pending selection are drawn on both panels.** Clicking
  a forest on the optical image immediately shows what that ground looks like to
  the model.
- The panel titles say "CLICK HERE — Sentinel-2 optical" and "VIEW ONLY —
  Sentinel-1 radar".
- Clicking the radar now shows a warning instead of silently doing nothing.
  Silence was what let the misunderstanding persist.

**Lesson for the web app:** when a tool shows one image but the labels serve
another, put both on screen. Otherwise the user builds the wrong mental model of
what they are doing, and nothing tells them.

**Known gap, minor:** the radar panel assumes the Sentinel-1 file is on the same
grid as the optical and doesn't check it. That's safe for the Deep Learning data,
which was built aligned and verified. The browser version should assert it with
`core.grid_of` like the optical months do.

## Phase 1b — Browser version, forced by hardware (24 October 2026)

**Issue (h): the matplotlib window froze on a two-monitor setup.**
Yuvraj's monitors use different DPI scaling. Dragging the window between them made
it stutter and freeze, because matplotlib's Tk backend on Windows doesn't handle
per-monitor DPI changes. Two real fixes were tried first and neither touched the
cause:

- shrinking the window from 1850 to 1190 px;
- cutting the redraw from 0.92 s to 0.34 s by building the legend once instead of
  rebuilding 45 text objects per frame.

**Solved by moving to the browser** (built by the Deep Learning session, reviewed
here). Browsers handle per-monitor DPI properly, so the problem disappears instead
of being worked around.

- `server.py` (FastAPI) is transport only. Every decision still happens in the
  unchanged `core.py`. A `Region` object keeps each area's images, features and
  mask in memory.
- `static/index.html` is plain JavaScript with no build step. It has three panes:
  clickable optical, view-only radar, and a legend.
- **The mask lives in Python, never in the browser.** A click goes up and a PNG
  comes back, so there is one copy of the truth and saving is unchanged.
- It was checked on real Mannheim data: a 53,583 px region assigned class 3
  produced a GeoTIFF with identical CRS, transform, size and bounds.

**For the report:** the web front end was not chosen on paper. It became
necessary because of a hardware constraint discovered in real use. It is also the
foundation the AI Vision app needed anyway.

**Click-log hygiene.** Not every session in `logs/clicks.jsonl` is real labelling:

- The sessions with only a `start` event (17:28–18:00) are almost certainly
  automated render tests of `label.py`.
- Session `ab9432dd` (18:05–18:07) is the browser test, including the 53,583 px
  assignment whose label file was deleted afterwards.
- The real manual sessions are `f65c813f` (17:19), `0cf61028` (17:52) and
  `bb5ae444` (18:01).

Phase 5 must filter by session. **From now on, tests should log to a separate
file** (`label.py --log …`; `server.py` needs the same option).

**Found in review** (status as of Phase 1c):

- **(1) is fixed:** clicks use `floor` now, and the server rejects out-of-range
  pixels.
- **(2) is still open.**
- **(3) is partly covered:** each click logs the tolerance it used, but changing
  the tolerance on its own still isn't logged.

1. **Clicks at the right or bottom edge can crash a request.**
   `Math.round(x / scale)` can return 600 on a 600-px image, which is out of
   range in `grow_region`. Fix: use `Math.floor` and clamp to `width − 1`.
2. **`+` / `-` no longer regrow the current selection.** The matplotlib version
   did; now the new tolerance only applies to the next click.
3. **Tolerance changes are not logged** in the browser version, so evaluation
   loses a signal it had before.

## Phase 1c — multi-zone selection, zoom, class suggestion (24 October 2026)

Requested by Yuvraj while labelling real regions (Arabia, Amazon), relayed by the
ECHOSCAPE session.

### 1. Initial build

- **Multi-zone selection.** A plain click replaces the selection, as before.
  Shift+click adds another zone, Esc drops the selection, and one key press labels
  all the zones together.
  - The server keeps a list of zones and joins them only at assignment.
  - The log keeps them apart: the `assign` event carries `zones` and `zone_px`, so
    several clicks never look like one.
- **Zoom and pan.** Mouse wheel zooms at the cursor, a drag pans, `z`/`x` zoom in
  and out, `f` fits to the window.
  - Each pane holds the image at native size under a single CSS transform, and
    both panes share it.
  - Clicks are mapped back by inverting that transform exactly, using `floor`,
    never `round`.
- **Class suggestion** (`core.annual_indices`, `core.suggest_class`). When a zone
  is selected, the legend shows a proposed class plus the numbers behind it.
  - It uses NDVI, NDWI and NDBI from the region's Sentinel-2 images.
  - Each index is summarised per pixel over the **whole year**, then the median is
    taken over the selection.
  - **It never assigns.** The human still presses the key.
- **Logging for the evaluation.**
  - Every event is now tagged `mode: "regiongrow+suggest-v1"`.
  - Each click logs the suggestion. Each assign logs `suggested`, `suggested_alt`,
    `confidence`, `matched` and `matched_alt`.
  - **Assisted mode begins with the first `regiongrow+suggest-v1` event**, i.e.
    when the server is restarted on this code. Earlier events
    (`manual-regiongrow`) are the manual control group and were not modified.
- **Test isolation.** `server.py --port --data --log` lets tests run against a
  copy of the data with their own log. Every test below used port 8001, a scratch
  copy of Mannheim and a scratch log.
- The server rejects out-of-range pixel coordinates with HTTP 400 rather than
  clamping them, so a wrong mapping fails loudly instead of quietly labelling the
  image edge.

### 2. Issues faced

**(a) The silent-failure risk in zoom.** Once the image is scaled and panned, a
wrong screen-to-pixel mapping grows every region around the wrong pixel. Nothing
crashes, and the picture still looks plausible.

**(b) The first mapping was off by the holder's 1px border.** The image is
positioned from the holder's padding edge, but the code measured from its outer
edge. Found by the automated cross-check below. In the earlier version this
shifted every click by up to one screen pixel.

**(c) A CSS class collision.** The zoom container's class `.view` also matched the
radar pane's title (`h2.view`), so that title was absolutely positioned on top of
the optical pane's title.

**(d) A key pressed straight after a click could be lost.** If `3` or Esc arrived
while the click's request was still in flight, the server had no selection yet.
The key did nothing, or the selection reappeared after Esc. Found because the test
harness sends keys quickly; a fast labeller would hit it too.

**(e) A max − min seasonal amplitude made rainforest look like cropland.** Amazon
forest he labelled as trees scored amplitude 0.3–0.48, and 10 of 15 zones were
suggested as cropland. Haze and cloud the mask missed pull NDVI down in some
months, and the minimum takes the worst month.

**(f) Deciduous forest also swings.** The forest east of Mannheim (amplitude 0.34)
was called cropland even with the trimmed range. Its yearly low point, though, is
still NDVI 0.47.

**(g) The indices cannot separate built-up from bare desert.** Open desert in
Arabia and Egypt has NDBI 0.08–0.16. The Arabia zones he hand-labelled built-up
have 0.06–0.15.

**(h) A "green city" rule would wreck the steppe.** I tried "built-up if NDBI > 0
and not seasonal" in the vegetated band. It would have called **91% of Mongolia**
built-up.

**(i) Steppe looked like trees.** Mongolian grassland (yearly peak about 0.35, not
seasonal) fell through to trees.

### 3. How it was solved

**(a, b)** Mapping verified two ways.

1. **Automated.** At six zoom/pan states (fit, 3×, 12× off-centre, 12× panned,
   about 40×, minimum zoom), 5,000 random screen points each were mapped by
   `toPixel` and, independently, from the browser's own layout of the transformed
   image. Before the border fix, a hidden-pane run disagreed at every point. After
   it: 0 of 30,000 mismatches, with the largest continuous offset 6×10⁻⁶ px.
2. **Real mouse clicks on known pixels.** Results:

   | View | Target | Server received |
   |---|---|---|
   | 6×, lake centred by eye | Lake, rows 420–436, cols 113–145, centroid (427, 129) | (427, 130); grew 302 px against the lake's 300 |
   | 20×, panned off-centre | Pixel centre (421, 118) | (421, 118) |
   | 3×, panned to the top-left | (56, 93) | (56, 93) |
   | Fit | Lake centroid | (428, 129). At fit one image pixel is about half a screenshot pixel, so ±1 is the targeting limit. |

   A drag pans and does not count as a click.

**(c)** Renamed the container class to `.zview`.

**(d)** Number keys and Esc wait for the in-flight click (`settled()`). Tested by
firing a click and the key with no delay: the assignment landed on the right
selection, and Esc stayed cleared.

**(e)** Amplitude is now a trimmed range: the 85th minus the 15th percentile of
monthly NDVI. The yearly max stays a plain max, because cloud only pulls NDVI down.
The Amazon forest median fell from 0.31 to 0.13, while Iowa farmland stayed high
(0.59).

**(f)** Cropland now needs a big swing **and** a low point below 0.35. Farmland
mostly bottoms out below 0.3 (Iowa 75th percentile 0.23, Punjab 0.25, Pampas
0.30); forests stay around 0.4–0.55.

**(g)** Below NDVI max 0.15 the suggestion is always **"6 bare or 2 built-up,
borderline"**. Bare comes first because desert covers far more of the study area
than cities. Texture decides, so the eye decides.

**(h)** No firm rule. Built-up is offered only as the **runner-up** for grass or
trees when NDBI > 0 and the amplitude is low.

**(i)** Steady green is called trees only if the yearly peak is at least 0.5;
below that it is grass.

**Measured against his own hand labels** (33 zones of 50 px or more, in Amazon,
Arabia and Mannheim):

- The suggestion's first choice matched his class in **17** zones.
- Its second choice matched in **9** more.
- **7** were misses, all in Amazon:
  - 6 zones he labelled built-up have yearly NDVI peaks of 0.3–0.76, several
    flagged "mixed selection". One of them is 88,836 px.
  - 1 zone of 55 px labelled water has a yearly NDVI peak of 0.73.

These disagreements are worth a second look by him; the suggester can't say who is
right. A region-wide sanity check from a 6×6 grid of seeds gave the expected
dominant answers: Iowa and Punjab cropland, Oregon and Finland trees, Mongolia
grass, Arabia "bare or built-up".

**Known limitations, for the report:**

- European small-field farmland at 50 m often reads as "trees / cropland,
  borderline", because mixed pixels keep the low point green.
- Egypt's Nile valley, cropped twice a year and rarely bare, reads as "trees /
  cropland".
- Built-up versus bare is never decided by the indices.

**Why this does not compromise "label it yourself".** It reads only the Sentinel-2
images he is already looking at. It is a fixed formula, not a trained model. He
confirms every zone. It is a measuring instrument, like a ruler.

## Phase 1d — hover readout, go-to pixel, undo (26 October 2026)

Requested after real labelling (Amazon, Arabia, Cairo, Delhi, Egypt desert),
relayed by the ECHOSCAPE session.

### 1. Initial build

- **Hover readout** in the bottom-left corner of the optical pane. It shows
  row/col under the cursor as it moves, over either pane. Once the pointer rests
  on a pixel for 120 ms it adds that pixel's current class and its annual index
  values (`GET /api/probe/{region}/{row}/{col}`).
- **Go to row, col.** A text box in the legend accepts "210, 71" or "(210, 71)".
  It centres that pixel at 6× zoom or more and flashes a ring on both panes. This
  lets analysis output ("your biggest mislabelled zone is at (210, 71)") be found
  on screen instead of by eye.
- **Undo** on Ctrl+Z, 20 levels deep (`POST /api/undo/{region}`).
  - Each assign stores a full snapshot of the mask before it, 360 KB each.
  - One undo reverses one class key, **including every zone that key labelled**.
  - The history lives in server memory, so restarting the server starts a fresh
    one.
- **Undo is logged as its own event,** recording what it reversed: class, zones,
  pixels, the suggestion at the time and when it was assigned. It also records
  `restored_px` and `levels_left`. Undos per assignment are an error-rate measure
  for Phase 5, comparing manual and assisted mode.
- `0` is now described as "erase to unlabelled". Before, it was labelled "undo",
  which it never was.

### 2. Issues faced

**(a) A second mapping would invite disagreement.** If the hover readout or go-to
computed screen positions its own way, it could disagree with where clicks land.

**(b) Ctrl+Z would have zoomed in.** Plain `z` is zoom-in, and the key handler
looked at the letter, not the modifier.

**(c) Typing coordinates fired labelling shortcuts.** Typing "2" in the go-to box
would have been taken as "assign class 2".

**(d) Undo had to stay grid-safe.** Undo rewrites the label file, so writing it any
other way than the normal save would risk breaking the grid guarantee.

**(e) Partial failure.** A failed write must not leave the mask in memory
different from the file.

**(f) The test tool's coordinates were inconsistent.** Its screenshot was scaled
about 1.26× while its pointer mapped 1.92× across and 1.43× down. A first hover
"on the marker" reported (436, 156) instead of (427, 129).

### 3. How it was solved

**(a)** One function, `toPixel(clientX, clientY, pane)`, serves clicks, hover and
go-to. The go-to marker is drawn *inside* the zoom container in image units, so
the same CSS transform places it.

**(b)** The Ctrl/Cmd+Z check comes first; any other Ctrl/Alt combination is left to
the browser.

**(c)** The key handler ignores events from text inputs. Enter in the go-to box
runs it and hands focus back.

**(d)** Undo writes through `core.save_mask`, with its round-trip check of CRS,
transform, size and content.

**(e)** The restored mask replaces the live one only after that save has
succeeded.

**(f)** Diagnosed before believing it: the browser logged the pointer at page
position (486, 499), and inverting the transform by hand for that point gives
(436.6, 156.6). The readout was right; the tool's frame was off. With the
pointer aimed in the tool's own frame, it landed at page position (319, 443),
the marker's computed centre.

**Verified** on the scratch copy of Mannheim, port 8001, with a scratch log:

- **Go-to.** Typing "(427, 129)", the lake centroid, and pressing Enter put the
  ring in the middle of the lake on both panes.
- **Hover.** A real hover on the ring read **row 427, col 129**, unlabelled,
  NDWI 0.35, NDVI max 0.02, which is water. Hovering the same spot on the radar
  pane read the same.
- **Undo scenario:**
  1. Label the lake water.
  2. Label two zones together as cropland.
  3. Overwrite the lake with grass by mistake.

  Real **Ctrl+Z** brought the lake back to **water**, restored rather than
  erased, and did not zoom. A second Ctrl+Z took back **both cropland zones
  together** (`zones: 2`, 30,108 px). The file on disk, reloaded through the grid
  check, then held only the lake as water.
- Undoing past the start of history returns `ok: false`. Probing a pixel outside
  the image returns HTTP 400.

Still open: `+`/`-` doesn't regrow the current selection.

## Phase 1e — month picker, snow warning, fine mode (26 October 2026)

### 1. Initial build

- **Month picker** in the legend: a dropdown listing every month as
  `YYYY-MM  NDVI 0.80  bright 0.025  100% clear`, with markers.
  - Markers are **clearest** (most cloud-free, the default on open),
    **greenest** (highest median NDVI, shown when it is at least 0.3) and
    **SNOW?**.
  - Changing month by picker or `n`/`p` still drops the pending selection,
    because it was grown on the other month's pixels. A toast now says so.
- **Snow flag** (`month_summaries` in `server.py`): median NDVI below 0.15 *and*
  median visible brightness more than 2.5× the region's greenest month. When a
  flagged month is on screen, a red warning reads "probably SNOW this month —
  pale cyan here is not a city".
- **Built-up legend text** changed from "cyan, pale, white" to "cyan / grey,
  street-grid texture (snow looks similar!)".
- **Fine mode** (`d`): no smoothing and a seed from the clicked pixel alone, for
  2–3 px features such as river channels. Logged as `fine` on every click. The
  default stays the same.

### 2. Issues faced

**(a) A real mislabel caused partly by the tool.** Yuvraj labelled 41,167 px of
Finland built-up. The biggest zone (30,630 px) is snow on boreal forest:

| Month | NDVI | Brightness |
|---|---|---|
| January | 0.02 | 0.268 |
| July | 0.71 | 0.046 |
| December | −0.01 | 0.214 |

He had stepped to a winter month with `n`/`p` and lost track of it. The legend's
own description of built-up, "cyan, pale, white", described snow exactly.

**(b) Clearest is not always the most useful month.** Iowa's clearest month is
September (NDVI 0.50, fields senescing); its greenest is August (0.85, full
canopy). Oregon: clearest April, greenest January.

**(c) Thin channels could not be labelled correctly.** Measured on water pixels
whose 5×5 neighbourhood is mostly land (Delhi, Cairo), with the default settings
(5×5 smoothing, 5×5 seed window):

- grown regions were only **6% (Delhi) / 8% (Cairo) water**, because the smoothing
  and the seed window both mix the channel with its banks;
- unsmoothed with a 1-px seed: **75% / 86% water**;
- but some clicks then grow almost nothing (6 and 9 of 60 seeds), and big zones
  need the smoothing.

Delhi's clearest month has only **31** water pixels by NDWI at all, so most of
its river is mixed pixels at 50 m. That is consistent with the ECHOSCAPE session
measuring only 18% overlap between his Delhi water labels and real water.

### 3. How it was solved

**(a)** The month is now visible and choosable, with NDVI, brightness and
clear-share beside it, and snow is flagged before anything is labelled. Checked
on all regions with snow: the flag fires on exactly the winter months (Finland
Jan, Dec; Iowa Jan, Feb; Oregon Dec; Mongolia Jan, Dec) and never on Arabia,
which is bright all year.

**(b)** Both markers are shown and the human chooses. The default on open stays
"clearest".

**(c)** Fine mode as an opt-in, not a new default. In the browser on a copy of
Cairo, a click on a channel pixel at (6, 420) grew **96,595 px** in normal mode,
the whole surrounding area, against **20 px**, 85% of it water, in fine mode.

**Verified** on scratch copies of Finland and Cairo, port 8001, with a scratch log:

- Picking January with a 93,357 px selection pending switched the image, cleared
  the selection on screen and on the server (logged `clear`), showed the toast and
  showed the snow warning.
- `n` then moved to February, and the picker followed.

Also noted on 24 Oct: a `.venv311` now exists in this folder, with Python 3.11,
torch 2.14.1, torchvision, FastAPI, rasterio, scipy and matplotlib. That is the
Phase 0 environment for the web app.

---

# Direction change — photo annotator first (17 November 2026)

## 1. What changed

The Deep Learning project was submitted, so this project now gets the attention.
The brief was compared against what existed, and Yuvraj decided:

- **Build the photo annotator first.** It covers upload, boxes and polygons,
  pretrained computer-vision models, standard export, and evidence on COCO.
- **Keep the satellite mode as an archive.** It moved intact to
  `archive/satellite/`, with its own README and its click log. It may return as a
  second image type if there is time.
- **Measure the evidence on a COCO val2017 subset.**

## 2. Issues faced

**(a) The October tool met the brief only partly.**

| Requirement | Status in October |
|---|---|
| Labelling | Worked, but only on the Deep Learning project's satellite files, read from a fixed folder |
| Upload | None |
| Standard export | None, only GeoTIFF masks |
| Assistance | A fixed index formula (NDVI / NDWI / NDBI). A marker could fairly say that is not a computer vision model. |

**(b) The October log cannot serve as evidence.** It holds 1,604 assignments and 24
undos (24–29 Oct), but:

- Only **56** assignments were made without the suggestion, in the first hours,
  with an earlier version of the tool. That is not a fair manual baseline.
- The suggestion matched the final class in 527 assignments (34%), was the
  runner-up in 332, and missed in 689.
- The hand-labelled masks were removed from ECHOSCAPE on 6 Nov as inaccurate, so
  none of these assignments can be scored against ground truth.

## 3. How it was solved

- The evidence will be measured where ground truth exists: COCO val2017.
- Model quality is measured automatically (Phase 5a); effort is measured in
  controlled manual versus assisted sessions in the new app (Phase 5b).
- The October log stays in the archive as a record of real use, including which
  features real labelling demanded: multi-zone selection, undo, go-to,
  snow-aware month choice and fine mode.

What carries over into the photo app as *ideas*, not code:

- one screen-to-image mapping, used by every tool;
- a canvas with no border or padding, because the October tool had a 1px offset
  from that;
- the interaction log from the first session;
- undo that reverses one user action;
- logging assisted mode separately.

---

# Phase 1 (photo) — Manual annotation core, with Phase 2 export

*Written 17 November 2026; **run and used by Yuvraj** (17 Nov; both studies 25 Nov).*

## 1. Initial build

**Back end** (`app/`):

- `server.py`: FastAPI routes; `--data` and `--port` so tests use a scratch folder.
- `store.py`: SQLite (classes, images, annotations) plus image files.
  - Geometry is validated, clamped to the image, and must be at least one pixel.
  - EXIF rotation is applied once on upload.
- `export.py`: one zip with COCO JSON, YOLO detection and segmentation labels,
  PNG masks and the images, under the same name in every format.
- `events.py`: an append-only JSONL interaction log.

**Front end** (`app/static/`): plain JavaScript on one canvas.

- Box, polygon and select tools. Shapes can be moved, and box corners and polygon
  vertices dragged.
- Classes on keys 1–9; new classes can be added.
- Undo per image; zoom at the cursor; pan with right-drag or Space+drag.
- Image list, upload by button or drag-and-drop, delete.
- Every interaction is logged, tagged manual or assisted.

## 2. Issues faced

Found by reading the code back before handing it over (nothing has been run):

**(a) Re-classing the wrong shape.** A newly drawn shape became the selection,
and number keys re-class the selection. So pressing "2" to pick the class for the
*next* object silently changed the object just drawn.

**(b) Box corner drag jumped.** The "opposite corner" was recomputed from the box
on every mouse move. Once the dragged corner crossed the opposite one, the box
flipped and the drag jumped.

**(c) Shapes were lost when no class was picked.** Starting a shape with no class
selected only failed at save time, after the drawing was done, and the drawing was
thrown away.

**(d) Image format after rotation.** `ImageOps.exif_transpose` returns a new image
without a `format`, so the JPEG-vs-PNG decision read the format too late.

## 3. How it was solved

**(a)** Number keys re-class only in the Select tool. In the drawing tools they
choose the class for the next shape, and new shapes are no longer auto-selected.

**(b)** The opposite corner is fixed when the drag starts (`anchor`).

**(c)** The drawing tools refuse to start without a class, and say why.

**(d)** The format is read before the rotation is applied.

---

# Phase 3 — AI assist: click-to-segment

*Written 17 November 2026; **run by Yuvraj** (first real use 17 Nov, below) and
measured (Phase 5 §4).*

## 1. Initial build

**Model:** MobileSAM, loaded through Ultralytics (`app/models.py`, class
`ClickSegmenter`).

- **Encode once per image.** When an image opens in assisted mode, the browser
  calls `/api/ai/prepare`. The image encoder runs once and its embedding is
  cached for that image.
- **Decode per prompt.** Each click or box calls `/api/ai/segment`, which runs
  only the prompt decoder on the cached embedding.
- **Prompts:**
  - All clicks on one proposal go to SAM together, as one object
    (shape `(1, k, 2)`).
  - Left-click means "object" (label 1); right-click means "not object" (label 0).
  - A drag gives a box prompt. Clicks after a box refine it.
- **One click asks for three masks.** A single click is ambiguous (the shirt, or
  the whole person?), so it requests SAM's three candidate masks and keeps the
  best-scored, as the SAM paper recommends. With more prompts, it asks for one.
- **Mask to polygon** (`mask_to_polygon`):
  1. Keep only the largest connected piece; ignore holes, as COCO polygons do.
  2. Simplify with Douglas-Peucker to about 1 px, or 0.2% of the perimeter.
  3. Shift vertices +0.5 px to pixel centres.
- **UI:** the **AI outline** tool (`A`) exists only in **assisted** mode. Manual
  mode disables it completely, so manual sessions stay an honest baseline.
  - The proposal is drawn dashed, with green/red click markers and the box in
    yellow.
  - Enter accepts it as a polygon with `source = "sam"`. Esc discards it.
    Backspace takes back the last prompt.
  - An accepted polygon is an ordinary annotation: editable in Select, undoable.
- **Logging:**
  - Browser: `ai_ready` (encode time), `ai_click`, `ai_box`, `ai_result`
    (round-trip ms, SAM score, vertices), `ai_accept` (prompts used, ms from the
    first prompt), `ai_discard`.
  - Server: `ai_prepare`, `ai_segment`, `ai_error`.
- **Model failures don't break the manual tool.** If the model won't load
  (no weights, no internet for the first download, a torch error), the AI routes
  answer HTTP 503 with the reason, and the manual tools keep working. The model
  is imported only on first use.
- `--sam sam2.1_t.pt` switches to SAM 2.1-tiny, for a comparison in Phase 5.

## 2. Issues faced

Found while reading the installed Ultralytics source (8.4.187) before writing the
wrapper:

**(a) Low-scoring masks vanish silently.** Ultralytics' SAM `postprocess` drops
every mask whose predicted score is at or below `conf`, which defaults to 0.25. A
low-confidence click would return *nothing*, which looks like a bug rather than
"the model is unsure".

**(b) Prompt shape decides what SAM thinks the clicks mean.** Points shaped
`(k, 2)` are read as *k separate objects*, one click each. Only `(1, k, 2)` means
k clicks on *one* object. With the wrong shape, a negative click would become its
own "object" instead of correcting the first.

## 3. How it was solved

**(a)** `conf=0.0`, so SAM's answer always comes back, with its own score shown
in the status bar and the log.

**(b)** Clicks are always sent nested as one object (`[[...clicks...]]`, labels
`[[...]]`). Confirmed against `_prepare_prompts` in the installed source.

## First real use — 17 November 2026

Yuvraj uploaded the 17 practice images, labelled two of them by hand, tried the AI
outline, and exported. Feedback and log, read back afterwards:

### 2. Issues faced

**(c) "It takes too long": 61 s before anything appeared.**

- The log's single `ai_prepare` took **61,184 ms** on the CPU.
- That one wait paid for the 40 MB weight download (`mobile_sam.pt`, saved at
  14:53), the model build, torch's first-run setup *and* the real image encode,
  all while he waited.
- Once ready, each click took **0.27–0.53 s** (5 `ai_segment` events).

The slow part was getting started, not answering clicks.

**(d) Five plain clicks on five different objects became one object.**

- The clicks landed at x = 126, 265, 793, 517, 30.
- Every click was added to the same proposal, so SAM was asked for one object
  covering all five spots. The masks grew to 270–290k px, nearly the whole
  1080×810 image.
- He gave up and switched to manual mode after about 70 s. The answers, which
  arrived only after the 61 s encode, were thrown away.

The tool's rule ("every click refines one object") did not match how a user
naturally clicks: one object per click.

**(e) "Should be able to add as many classes as the user wants."**

- Adding already worked: he had 12 classes.
- But only the first nine had keys, and the add box only added. With 12 or more
  classes there was no quick way to reach the rest.

**(f) Export check.**

- All 21 annotations were exported, and every one was a manual box.
- COCO and YOLO agree for every box, to within 0.0004 px.
- Drawn back onto the images, every box sits on the intended object.
- All masks are empty, which is correct: boxes have no outline. Masks fill only
  from polygons and AI outlines.
- **One near-duplicate:** the bus image has 5 "person" boxes for 4 people. The
  bearded man has two almost identical boxes.

### 3. How it was solved

**(c)** The model loads **in the background when the server starts** (`warm_up`):
it loads the weights and encodes a blank 64×64 image once. Opening an image now
costs only the real encode.

- The terminal prints the load time. The log records `ai_load` (load time)
  separately from `ai_prepare` (encode time), so the two can be reported apart.
- A banner on the image says what the AI is doing ("loading the AI model",
  "reading this image", "outlining").
- **Not yet measured:** the encode time on its own. It appears in the log on the
  next run.
- The CUDA question is open; see `tech.md`.

**(d)** New click rules:

- A **plain click or a drag = a new object.** The previous outline, if finished,
  is saved automatically.
- **Shift+click** adds to the current object; **right-click** removes from it.
- New objects start strictly one after another, so quick clicks during a slow
  answer cannot lose an object.
- The open outline remembers its class; a number key pressed while it is open
  re-classes it.
- `ai_accept` now records `how` (`enter` or `auto`). `ai_click` records `add`.

**(e)** Any number of classes, reachable by keyboard:

- **1–9 and 0** pick the first ten.
- **/** focuses a **find-or-add** box: typing filters the class list; Enter picks
  the exact or only match, or adds the typed name as a new class.

**(f)** A **duplicate warning**. When a new annotation's bounding box overlaps one
of the same class by IoU > 0.85, a warning says so; Ctrl+Z removes it. It is not
blocked, because touching objects can legitimately overlap that much. The log
records `duplicate_of`.

`GUIDE.md` was added: how the AI-assisted annotation works, for the user and the
report.

---

# Phase 4 — AI assist: auto-suggest, two detectors, and the UI redesign

*Written 17 November 2026; since **run by Yuvraj** and measured (Phase 5 §4). The
synonym list described below was removed in Phase 4g.*

## 1. Initial build

**Two detectors, chosen in the UI** (`app/models.py`, class `Detector`). Both
load through Ultralytics, so the evaluation can compare them on the same images.

| | YOLO11n (`yolo11n.pt`) | YOLOE-11s (`yoloe-11s-seg.pt`) |
|---|---|---|
| Classes | The 80 COCO classes only | Whatever class names the user has (open vocabulary) |
| How the user's classes are used | Mapped to COCO names: exact match ignoring case, or a short synonym list (table → dining table, sofa → couch, phone → cell phone, ...). Classes with no COCO match are reported as "cannot suggest". | Passed as text prompts with `set_classes`. Text embeddings are recomputed only when the class list changes. |
| Trade-off | Fast; more accurate on COCO's own classes | Covers custom classes; slower; more false alarms on vague names |

- **Detect once, filter instantly.** Each run uses a confidence floor of 0.15. The
  slider filters what is shown (default 35%), so moving it is instant.
- **No double labels.** A suggestion is hidden if an annotation of the same class
  already overlaps it by IoU > 0.7, so accepting or re-running never doubles a
  label.
- **Accepting runs SAM.** Accepting a suggestion sends its box to SAM, which turns
  it into an outline (`source = "yolo+sam"`). If SAM is unavailable, the box is
  saved instead (`source = "yolo"`).
- **Interaction.** It works in the AI outline tool:
  - click a suggestion to accept it; right-click to reject it;
  - **S** suggests, **Shift+Enter** accepts all;
  - the panel lists suggestions with Accept and × buttons;
  - "Suggest when a photo opens" is on by default.
- **Background warm-up.** At server start, SAM loads first, then both detectors,
  in the background. The terminal prints each load time.
- **Routes:** `GET /api/ai/detectors` (list and state), `POST /api/ai/detect`.
- **Logging:**
  - Browser: `sug_run` (model, why, how many found / shown, ms, unsupported
    classes), `sug_accept` (how: click / list / all; outlined or box),
    `sug_reject`, `sug_accept_all`, `sug_conf`, `sug_auto`, `det_change`.
  - Server: `ai_detect`.

**UI redesign: a "light table" workbench.** It was designed with the
frontend-design skill:

- **The concept.** A photographer's light table. Dark slate chrome recedes; the
  photo lies on a lit, neutral grey light box with a faint dot grid. It casts a
  soft shadow and has registration marks at its corners. The brand mark is the
  same registration corner.
- **One rule for colour.** Anything the AI proposes — suggestions, the outline in
  progress, the AI tool and the Suggestions panel — is drawn in china-marker
  yellow (`#f4c21b`). Human actions (active tool, focus, Export) are cobalt.
  Model output can never be mistaken for a saved label.
- **Type.** IBM Plex Sans Condensed for labels and controls, IBM Plex Sans for
  text, IBM Plex Mono for data (coordinates, scores, counts).
- **Controls.**
  - Tools and the Manual / Assisted mode are segmented controls with their keys
    shown.
  - The image list has thumbnails, like frames on a contact sheet, plus label
    counts and a drop card.
  - The right side has cards: Classes, Suggestions, Annotations, and a
    collapsible key list.
  - The empty stage invites dropping photos.
- **Quality floor.** Visible keyboard focus; reduced motion respected; below
  980 px wide the image strip hides so the photo stays usable.

## 2. Issues faced

**(a) A slip in the previous fix.** When the model warm-up was added, the code that
seeds the starter classes ended up inside the background warm-up instead of
`configure`. On a fresh project the first page load could have shown no classes,
until SAM finished loading. Found while adding the detectors.

**(b) YOLO11n cannot see most of the user's own classes.** It covers 6 of his 12
(person, car, dog, cat, TV, chair) directly. Table maps only through a synonym
(dining table). Cupboard, lamp, mirror, vase and bed have no COCO
counterpart, or a different name. Silently suggesting nothing for them would look
like a broken model.

## 3. How it was solved

**(a)** Seeding is back in `configure`, before any request is served.

**(b)** The detector reports which classes it cannot suggest, and the panel says
so ("this detector cannot suggest: Cupboard, Lamp, ..."). That is also the
practical argument for YOLOE, and the comparison the evaluation can show.

---

# Phase 4b — Class picker and AI transparency (25 November 2026)

*Written and **run by Yuvraj** on 25 Nov (used in the balanced study). Phase 4g
later removed the quick sets and label lists; Phase 4h made decoys automatic.*

## 1. Initial build

Prompted by a question Yuvraj raised: *the user cannot see which classes the AI
knows, and the AI sometimes suggests things the user never asked for.* The design
combines his idea (choose classes first, add more while labelling) with mine
(make the AI's reach visible, and stop it guessing).

- **A class picker opens on a new project**, or from "Edit classes".
  - The 80 classes YOLO11n knows are shown as chips in COCO's ten groups.
    Quick sets: Vehicles, Indoor, Animals, All 80.
  - Any other name can be typed in.
  - Each chosen class can be renamed or removed.
- **No starter classes.** A new project starts empty.
- **Coverage badges** on every class, in the picker and the Classes panel:
  - `11n` lit = YOLO11n can suggest it. When it uses its own name for it, the
    class shows "table = dining table".
  - `E` = YOLOE can suggest it (always: it reads names).
  - Tooltips explain each badge.
- **Decoy names for YOLOE.** The COCO names the user has *not* chosen are added as
  extra prompts. Any detection whose best name is a decoy is dropped from the
  suggestions. Non-maximum suppression runs class-agnostic, so one object gets
  one name.
- **An "ignored" line** in the Suggestions panel: *"Ignored, not in your classes:
  dog ×2, cat"*, with "+ dog" buttons that add the class.
- **Mapped names on suggestions**, in the tag and the list: `table (dining table)
  82%`.
- **Adding, removing or renaming a class mid-way** refreshes the badges. In
  assisted mode it re-runs suggestions on the photo on screen, so a new class is
  looked for at once.
- **Server:** `GET /api/classes/coverage`, `GET /api/ai/catalogue`,
  `PUT /api/classes/{id}` (rename).
  - `/api/ai/detect` now also returns `ignored` and, per suggestion,
    `matched_as`.
  - `models.py` gains `COCO_GROUPS`, `coco_match`, `yoloe_decoys` and
    `coverage`.
- **Logging:** `class_add` (with where it came from: picker, quick set, typed,
  find-or-add box, ignored line), `class_delete`, `class_rename`, `picker_open`
  and `picker_close`, `picker_set`. Server: `ai_detect` gains `n_ignored`.

## 2. Issues faced

**(a) Surprise suggestions came from the starter classes.** Every new project was
seeded with person, car, dog and cat. The AI then rightly suggested dogs to a user
labelling only cars and chairs. The filter worked; the class list was not the
user's.

**(b) YOLOE's forced choice.** Given only "car, bike, table, chair", YOLOE has no
word for a dog. It can return the dog as "chair" with a middling score: a wrong
suggestion with a believable name. YOLO11n never had this problem, because it
always knew its own 80 classes and the app simply did not show the unwanted ones.

**(c) The AI's reach was invisible.** The panel only said which classes a
detector *could not* suggest, after a run. Nothing showed what it *could* do
before labelling started.

**(d) The evaluation must not change.** The Phase 5 notebook asks YOLOE for all
80 COCO names. Decoys must not alter that measurement.

## 3. How it was solved

**(a)** No seeding. The picker opens on an empty project, so the user's first
act is to decide the label set.

**(b)** Decoys. With "dog" available as a prompt, the dog is named a dog and then
dropped (and reported in the ignored line). Class-agnostic NMS stops the same box
coming back under two names.

**(c)** Coverage badges, the "= COCO name" notes, the grouped catalogue and the
ignored line. The AI's vocabulary and its choices are visible before and during
labelling.

**(d)** Decoys are only the COCO names the user has *not* chosen. Asked for all
80, there are none, and agnostic NMS stays off, so the notebook measures exactly
the same detector as before.

---

# Phase 4c — Model turn-taking (25 November 2026)

Found in the balanced effort study and fixed straight after it: SAM's encode and
YOLOE's detection ran side by side and slowed each other down. One lock now
serialises all model work. The full account (measurements, fix, why the study
numbers stay as measured) is in **Phase 5, §4 Results**, where it was found.
Confirmed working by Yuvraj on 25 Nov.

---

# Phase 4d — Projects and a home page (25 November 2026)

*Written and run by Yuvraj on 25 Nov. Built after the study, so the study
measured the single-project app.*

## 1. Initial build

Yuvraj's request: the app should flow like a product, **home page → new project
→ choose classes → labelling**, instead of opening straight onto one fixed set of
photos.

- **Home page (`#/`).** One card per project: thumbnail, name, "photos labelled
  / photos" with a progress bar, label count, its classes as coloured chips,
  when it was last opened, Rename and Delete. A dashed "New project" card leads
  the grid; **N** also starts one.
- **New project, in three steps.** (1) A name dialog. (2) The existing class
  picker opens by itself, because the project has no classes; its button reads
  "Next: add photos". (3) That click opens the file chooser. Then labelling.
- **Workspace (`#/p/<id>`).** The header shows `Projects › <name>`; both
  "Projects" and the logo lead home. Each view has its own address, so the
  browser's Back button works.
- **Storage: one folder per project.** `app/projects.py` keeps a registry,
  `<data>/projects.json`. A project is `<data>/projects/<id>/` with exactly the
  old layout (`annotator.db`, `images/`, `logs/events.jsonl`), so `Store` and
  `EventLog` did not change.
- **Old data is kept where it is.** A data folder from before projects
  (`annotator.db` directly inside it) is registered as "My first project" with
  folder `.`. The evaluation notebooks read `data_study/` and `data_study2/`
  directly, so they are unaffected. That project can be renamed, not deleted.
- **Delete = move to `<data>/trash/<id>-<time>/`**, after a confirm that says how
  many photos and labels it holds. Nothing is erased.
- **Server.** One project is open at a time. Opening swaps the store and the log;
  the models stay loaded. Routes: `GET/POST /api/projects`,
  `PUT/DELETE /api/projects/{id}`, `POST /api/projects/{id}/open`,
  `POST /api/projects/close`, `GET /api/projects/{id}/thumb`. `/api/state` now
  also returns the project. The export zip is named after the project.
- **Logging.** `project_open`, `project_leave` (browser); `project_open`,
  `project_create`, `project_delete` (server). Model loading while no project is
  open goes to `<data>/logs/server.jsonl`.

## 2. Issues faced

Found while designing it, before writing code:

**(a) Image ids restart at 1 in every project.** Three consequences:
- The browser cache could show project A's photo 3 when project B's photo 3 is
  opened, since the URL `/api/images/3/file` is the same.
- A slow AI answer (an accepted suggestion being outlined) arriving after the
  user switched projects could be saved into the new project's photo 3.
- SAM's cached image embedding could be reused for the wrong photo.

**(b) Events in flight.** Events queued in the browser when the user leaves a
project would be sent after the switch and land in the next project's log.

**(c) The server reopens the last project at start**, for the detectors'
warm-up, but the browser now starts on the home page.

## 3. How it was solved

**(a)**
- Image URLs carry the project (`?p=<id>`), so the cache keys differ.
- Every browser call sends an `X-Project` header. A server middleware refuses
  (409) any call naming a project that is no longer open. Nothing can be saved
  into the wrong project, and a second tab on another project gets a clear
  message instead of silently writing.
- SAM's cache was already keyed by the image's file path
  (`projects/1/images/3.jpg` vs `projects/2/images/3.jpg`), so it was safe as it
  was. Checked in `models.py`.

**(b)** Leaving a project logs `image_leave` and `project_leave`, then **waits for
the event queue to flush** before the server switches.

**(c)** The home page tells the server to close the project, so nothing done on
the home page is logged into a project.

**Limit:** one project open at a time (single-user local tool).

---

# Phase 4e — Kontur: name, look, folders, motion (25 November 2026)

*Written and run by Yuvraj on 25 Nov.*

## 1. Initial build

Yuvraj's five requests: a more attractive UI, a delete option on every project
card, upload of photos **and folders**, a better name, and animations.

- **The name: Kontur.** German for *outline*, which is what the tool does: the
  model traces the outline, you decide. Short and easy to say in English and
  German. Used in the header wordmark, page titles, the export and the server.
- **Look.** The light-table identity stays (slate chrome, lit grey table, yellow =
  AI proposes, cobalt = you decide). Added a condensed display face,
  **Big Shoulders Display**, used only for the wordmark, headings and project
  names.
  - **Home hero.** The headline "Point at it. The model traces it. You decide.",
    with "the model traces it" in yellow on a marching dashed underline.
  - **The signature: a looping demo** next to the headline, on a 6 s loop. A
    photo of a mug on the light table: a cobalt click lands, a yellow outline
    traces the mug, it becomes marching ants, then fills cobalt with a
    "mug · saved" tag. A caption lights up *click → trace → save* in step. It
    shows what the app does without a word of explanation.
  - **Project cards.** A contact-sheet mosaic of up to 4 of the project's photos,
    the name in the display face, labelled-photo progress bar, class chips, an
    "all labelled" badge, and "Open →" on hover.
- **Delete on every card.** A trash button (and a rename button) on every card's
  photo, including the pre-projects project. That one moves its database,
  photos and log out of the data folder into `trash/`, and the confirm says so.
- **Photos and folders.**
  - The header has **Add photos** and **Add folder** (folder picker, subfolders
    included); the image strip has the same two buttons.
  - **Drag and drop** takes photos, folders, or both: folders are walked
    recursively.
  - Only photos are kept (by type or extension: jpg, png, webp, bmp, gif, tif);
    other files are counted and reported as skipped.
  - Uploads go in **batches of 12** with a progress bar ("Adding photos 36 / 120"),
    so a big folder doesn't become one huge request.
  - A photo from a folder keeps its folder path as its name (`trip/day1/a.jpg`);
    the export already makes names filesystem-safe.
- **Animations**, each tied to meaning rather than decoration:
  - The hero demo, and the hero lines rising in sequence on load.
  - Cards enter in a short stagger; progress bars fill; on hover a card lifts and
    gets the AI's **marching-ants** outline; a deleted card shrinks away.
  - **On the canvas, everything the AI proposes now marches**: suggestion boxes
    and the open SAM outline have a slowly moving dashed edge, so "not saved yet"
    reads at a glance. Accepted labels stay still.
  - A full-window drop zone with a marching border while dragging files in;
    dialogs pop in; views fade in when switching.
  - **Reduced motion respected:** with the system setting on, every animation is
    off and the demo shows its final frame.

## 2. Issues faced

**(a) Animations can freeze hover effects.** A CSS entrance animation with
`fill-mode: both` keeps its end state (`transform: none`) above normal rules, so
the card's hover lift would never show.

**(b) Dropped folders.** `dataTransfer.files` lists a dropped folder as a single
empty "file". Reading a directory entry returns at most about 100 entries per
call.

**(c) The canvas has no animation loop.** It redraws only on events, so dashed
edges could not move.

**(d) Folder pickers return everything**, including `.txt`, `.json` and system
files such as `Thumbs.db`.

## 3. How it was solved

**(a)** The card entrance uses `fill-mode: backwards`: it holds the start state
during its delay, then lets go.

**(b)** Drops are read through `webkitGetAsEntry()`. Folders are walked
recursively, calling `readEntries()` until it returns nothing.

**(c)** A small `requestAnimationFrame` loop redraws at about 25 frames a second,
**only** while a suggestion or an open outline is on screen, the tab is
visible, nothing is being dragged, and reduced motion is off. Otherwise it costs
nothing.

**(d)** Files are filtered by image type or extension before upload, and the
toast says how many were skipped.

---

# Phase 4f — Export: choose the formats (25 November 2026)

*Written and run by Yuvraj on 25 Nov ("looks fine").*

## 1. Initial build

Yuvraj's request: when exporting, let the user choose the format.

- **The Export button opens a dialog** with six format tiles. Each says what it
  holds and what it is for:

  | Format | Holds | For |
  |---|---|---|
  | COCO JSON | boxes and outlines | Detectron2, MMDetection, pycocotools |
  | YOLO detection | boxes | training Ultralytics YOLO detectors |
  | YOLO segmentation | outlines only | training YOLO segmentation models |
  | Pascal VOC XML | boxes | TensorFlow Object Detection, older detectors |
  | PNG masks | outlines only | semantic segmentation (U-Net, DeepLab) |
  | CSV table | boxes and outlines | spreadsheets, quick analysis |

- **Two options:** include the photos (default on), and export only photos that
  have labels.
- The dialog shows how many photos and labels will go out, and warns before the
  download when a choice will drop something: YOLO without photos cannot train,
  and outline formats skip boxes. The download button names the format when only
  one is ticked.
- **The choice is remembered** in the browser for the next export (localStorage,
  with a fallback when storage is blocked).
- **Server:** `GET /api/export?formats=...&images=...&only_labelled=...`;
  `GET /api/export/formats`. No `formats` still means every format. The zip is
  named `<project>_<format>.zip`, or `<project>_export.zip` for several. Its
  `README.txt` lists only what is inside, with the photo and label counts. The
  `export` log event records the formats and options.
- **New formats:** Pascal VOC (one XML per photo, whole-pixel 1-based boxes, as
  VOC defines them) and CSV (one row per label, with the box and the outline
  points).

## 2. Issues faced

**(a) The old YOLO segmentation labels could not be trained on directly.** They
were in `yolo/labels-seg/` next to the detection labels. Ultralytics finds a
photo's labels by replacing `images/` with `labels/` in its path, so it would
always have read the detection boxes.

**(b) Outline formats and box labels.** A box has no outline, so YOLO
segmentation and the PNG masks cannot hold it. Leaving it out silently looks
like lost data.

## 3. How it was solved

**(a)** Each YOLO format is now its own complete dataset (`yolo-detect/` and
`yolo-segment/`, each with `images/`, `labels/` and `data.yaml`), so either one
can be passed straight to Ultralytics training.

**(b)** The dialog warns before the download, and the zip's `README.txt` says
how many box labels were left out of `yolo-segment/`.

**(c) Later the same day: "why not the images with the boxes?"** Yuvraj asked why
the export gives label files rather than photos with boxes on them. The answer,
for the report: a model trains on the **clean** photo plus the label as numbers.
Boxes burned into the pixels would teach it "objects have coloured rectangles",
remove the numbers it is scored against, and can never be edited again. Drawn-on
photos are still useful for people, so a **7th tile was added: "Photos with
labels drawn"** (`preview/*.jpg`). It draws each label in its class colour
(outlines lightly filled, boxes as rectangles) with a name tag, sized to the
photo, using Pillow's built-in scalable font so nothing depends on Windows
fonts. It spans the dialog's full width with a dashed edge and reads "For
viewing, not training". If it is the only tile ticked, a note suggests adding a
label format. It also gives ready-made figures for the report.

---

# Phase 5 — Evaluation

*Notebooks written and **run by Yuvraj** on 25 November 2026 (results in §4).
Notebook 03 was re-run on 28 Nov and gave the same results (Phase 6 §3).*

## 1. Initial build

`eval/evallib.py` holds all the logic. Three notebooks call it:

- **`01_build_eval_set.ipynb`** builds the test sets.
  - It downloads COCO's official val2017 annotations once and keeps
    `instances_val2017.json`.
  - With a fixed seed (2026), it picks two disjoint sets:
    - **100 images** for the automatic model evaluation;
    - **20 images** for the timed study, split into halves A and B with
      balanced object counts. Each image has 1–6 objects of the study classes
      (person, car, bicycle, dog, chair) that are at least 32×32 px, and no
      crowd regions.
  - It downloads only those images and copies the study halves to
    `eval/data/effort/A|B`.
- **`02_model_quality.ipynb`** runs the app's own model code (`app/models.py`):
  - **(A) SAM:** the standard simulated-click protocol from interactive
    segmentation research (RITM, SimpleClick).
    - Click 1 goes at the point deepest inside the object; each next click at
      the deepest point of the largest error, positive or negative.
    - Five clicks per object, up to 300 objects. Records IoU after each click,
      NoC@85 and NoC@90, and the IoU from a ground-truth box prompt, by size.
  - **(B) YOLO11n and YOLOE:**
    - both asked for the 80 COCO names (zero-shot for YOLOE);
    - official COCO box mAP with pycocotools;
    - precision / recall / F1 at the UI's 35%, plus a precision–recall curve
      across the slider;
    - time per image.
  - **(C) YOLO → SAM:** the outline IoU when a correct suggestion is accepted.
  - **(D) Supporting number:** vertices in COCO outlines vs SAM clicks.
- **`03_effort_study.ipynb`** analyses a timed session in which the same person
  labels half A in **manual** mode (polygon tool) and half B in **assisted** mode,
  on a separate data folder (`--data data_study`). From the interaction log and
  the database, per mode:
  - seconds and clicks per correctly found object;
  - found %, mean IoU of the found outlines;
  - wrong labels, undos, AI accepts and rejects.

## 2. Issues faced

**(a) Train/test leakage.** YOLO11n is trained on COCO *train*2017. Measuring it
on images it saw in training would flatter it.

**(b) Practice images.** The 15 images in `data/test_image` are COCO val images
Yuvraj has already labelled. Timing them again would measure memory, not the
tool.

**(c) The models would download again.** Jupyter runs a notebook from its own
folder (`eval/`). Ultralytics looks for weights, and YOLOE's 600 MB text encoder,
in the current folder, so it would download all of them a second time.

**(d) Idle time.** A raw stopwatch counts breaks. "Seconds per object" would then
measure coffee, not labelling.

**(e) Pans counted as work.** A right-press is a pan in most tools, but means
"remove from outline" in the AI tool. Counting every press would inflate the
manual clicks.

**(f) The order effect.** The same person labels both halves, getting faster with
practice.

## 3. How it was solved

**(a)** Only **val**2017 is used, COCO's held-out set.

**(b)** The 15 practice ids are excluded from both subsets (`PRACTICE_IDS`).

**(c)** `E.setup()` switches to the project folder before any model loads.

**(d)** Gaps between logged events are capped at 30 s (`IDLE_CAP_MS`).

**(e)** Effort clicks are left presses, plus right presses **only in the AI
tool** (`is_effort_click`).

**(g) First run of notebook 01 (25 Nov): the zip download was blocked.**
`HTTP Error 403: Forbidden: body content-type denied` on the annotations zip, while
the same URL answered `200 OK` from another machine. The wording is a local network
filter (antivirus web shield or proxy) refusing a `.zip` to Python; the `.jpg`
images were not blocked. Fix: download the zip in a browser into `eval/data/`. The
notebook uses an existing file as it is. `download()` now explains this and names
the exact path, instead of showing a raw traceback.

**(h) First study run (25 Nov): assisted mode showed 0 clicks.** Every assisted
label came from the **Accept all** button, clicked 9 times. The click count only saw
presses on the photo, not on panel buttons. Panel actions in manual mode (class and
tool picks) were missed too. Fix: `panel_actions()` counts panel clicks: class or
tool picks, Accept all, list accept/reject, the Suggest button, detector or
confidence changes. It skips actions already counted as a key press. Notebook 03
now reports **all actions per found object** and **seconds per required object**.

**(f)** **Not solved; a limit of the study.** Manual ran **first**, so practice may have
helped the assisted run, which came second. The measured saving may therefore be too
large. A second person doing assisted first, then manual, would help balance this.
*(Corrected 29 Nov: this entry, the limits in §4 and notebook 03 had said the opposite,
that practice favours manual. No numbers change.)*

## 4. Results (25 November 2026)

**Model quality** (notebook 02, 100 held-out images):

- **SAM, 300 objects.**
  - Mean IoU by clicks:

    | Clicks | 1 | 2 | 3 | 4 | 5 | box |
    |---|---|---|---|---|---|---|
    | Mean IoU | 0.569 | 0.654 | 0.728 | 0.758 | 0.775 | 0.779 |

  - NoC@85 = 3.45; 52% of objects reach 85% within 5 clicks. NoC@90 = 4.09 (34%).
  - By size, 5 clicks: large 0.83, medium 0.78, small 0.70. *(Corrected 29 Nov: small
    was 0.71. Elsewhere, the 5-click mean, 0.7748, was rounded twice to 0.78; with two
    decimals it is 0.77.)*
  - Image encode: median 0.83 s. Each click: 0.07 s.
- **Detectors:**

  | | AP | AP50 | Precision @ 35% | Recall @ 35% | False alarms / image | s / image |
  |---|---|---|---|---|---|---|
  | YOLO11n | 0.488 | 0.643 | 0.775 | 0.486 | 0.97 | 0.06 |
  | YOLOE (zero-shot) | 0.441 | 0.607 | 0.702 | 0.448 | 1.31 | 0.19 |

  YOLO11n's 0.488 is above its published full-COCO AP of 0.395. That is the
  variance of a 100-image sample, not a better model.
- **YOLO → SAM:** a correct suggestion's outline scores IoU 0.786 (YOLO11n) or
  0.780 (YOLOE); 71% (YOLO11n) and 70% (YOLOE) of them score ≥ 0.75. *(Corrected
  29 Nov: this had said 71% for both.)*

**Effort, first analysis of the pilot** (notebook 03; one person, 10 + 10 images,
manual first). *The assisted time here, and the "about 3×" below, are from before
the two fixes further down. Use "Results after both fixes" (pilot: 6.8 s, 3.6×).*

| | Manual (A) | Assisted (B) |
|---|---|---|
| Objects required | 30 | 26 |
| Found (IoU ≥ 0.5) | 23 (77%) | 17 (65%) |
| Seconds per found object | 24.4 | **8.4** (2.9× faster) |
| Photo clicks per found object | 41.1 | 0 |
| Accept-all presses | none | 9 (about 0.5 per found object) |
| Mean IoU of found objects | 0.765 | **0.784** |
| Wrong labels | 1 | 2 |

**What the effort numbers say:**

- **Faster, same quality.** Assisted labelling was about 3× faster per object, and
  far fewer clicks, with outlines no worse.
- **But fewer objects were found.**
  - Every assisted label was an accepted suggestion. No AI-outline clicks were made
    for objects the detector missed, so assisted coverage is capped by the
    detector's recall (≈ 0.49 at 35%, from notebook 02).
  - On `coco_000000074200` the only required person (≈ 4,100 px) was never
    suggested, and nothing was labelled in 45 s.
- **Accepting without looking let errors through.** On `coco_000000423123` two
  accepted "person" outlines were wrong. One was SAM outlining the person's
  **backpack** from the person's box (IoU 0.58 with the backpack); the other covered
  a quarter of a person (IoU 0.25). Both went in through **Accept all**, with no
  check.
- **Design implication.** This is automation bias, and it is a finding of the
  study. The assisted workflow should push the user to look for missed objects
  (the AI outline tool covers them) and to check each accepted outline. Possible
  changes: accept one by one; flag low-SAM-score outlines; show "N objects
  suggested, check for more".
- **The class mix was unbalanced** (found by Yuvraj after the run). The images had
  been drawn at random among those with *any* study class, and COCO is dominated
  by people:

  | | person | chair | car | bicycle | dog |
  |---|---|---|---|---|---|
  | A (manual) | 21 | 8 | 1 | 0 | 0 |
  | B (assisted) | 20 | 0 | 4 | 2 | 0 |

  Dog was never tested. The hard class (chair, outline IoU 0.62) was only in the
  manual half, which pulled manual's average IoU down. **Within the one shared
  class, person, the modes were equal:**

  | Person only | Found | Outline IoU |
  |---|---|---|
  | Manual | 17 / 21 (81%) | 0.816 |
  | Assisted | 14 / 20 (70%) | 0.807 |

  So the overall "assisted IoU slightly higher" (0.784 vs 0.765) was a class-mix
  artefact. The supportable claim is **equal outline quality**. This run is
  therefore treated as a **pilot**.
- **The fix: a class-balanced rerun.**
  - `choose_balanced()` and notebook `01b` pick **4 images per class** (person,
    car, bicycle, dog, chair). In each, that class is clearly visible (≥ 64×64 px);
    there are at most 5 objects to label, and at most 2 people when the image was
    picked for another class.
  - Per class, images are dealt A, B, B, A by workload, so both halves get the same
    classes and similar work.
  - Pilot, model-evaluation and practice images are excluded. A feasibility count
    found enough candidates for every class (the scarcest, bicycle, has 47).
  - Notebook 03 has a `RUN` switch (`pilot` / `balanced`) and a new
    **class-by-class** table.
- **Balanced study, run 25 Nov.** Two more measurement issues were found and fixed:
  1. **Grouping.** On two assisted images, one missed object was drawn by hand in
     Manual mode (22 and 27 polygon clicks), which flipped those images' majority
     mode to "manual". Hand-fixing what the AI missed is part of the assisted
     workflow. Notebook 03 now groups by **study condition** (half A = manual,
     half B = assisted) and keeps `logged_mode` for reference.
  2. **Revisit time.** An image's events skip the time spent on other images, but
     the gap from *leaving* an image to *coming back* was counted, capped at 30 s.
     Several assisted images were revisited, so their time was inflated.
     `image_effort` no longer counts a gap that starts with `image_leave`. Both
     studies were recomputed.
- **Results after both fixes** (grouped by condition):

  | | Pilot: manual | Pilot: assisted | Balanced: manual | Balanced: assisted |
  |---|---|---|---|---|
  | Objects required | 30 | 26 | 21 | 20 |
  | Found | 77% | 65% | 71% | **80%** |
  | Seconds per found object | 24.4 | 6.8 | 21.3 | **10.0** |
  | Seconds per required object | 18.7 | 4.4 | 15.2 | **8.0** |
  | Actions per found object | 41.4 | 0.5 | 40.4 | **3.9** |
  | Outline IoU | 0.765 | 0.784 | 0.824 | 0.784 |
  | Wrong labels | 1 | 2 | 4 | 6 |

  Speed-up per found object: **3.6× in the pilot, 2.1× in the balanced study.**

  Class by class (balanced), outline IoU manual vs assisted:

  | bicycle | car | chair | dog | person |
  |---|---|---|---|---|
  | 0.85 vs 0.87 | 0.86 vs 0.84 | 0.82 vs 0.69 | 0.91 vs 0.89 | 0.76 vs 0.66 |

  Assisted outlines were as good on bicycle, car and dog, and worse on chair and
  person: thin, cluttered or occluded objects, which SAM outlines less exactly from
  a box.
- **The AI was slow during the study.** YOLOE took 0.3–5.3 s per image and SAM's
  encode 0.9–10 s; in notebook 02, measured alone, they took 0.19 s and 0.83 s. The
  first suggestions arrived after 14.8 s. Likely cause: on image open, the app starts
  SAM's encode and YOLOE's detection at the same time, in two threads, and both use
  all CPU cores, so they slow each other down. The waiting is included in the
  assisted time, as a user would experience it.
- **Fixed after the study (25 Nov), not re-measured in it.**
  - `app/models.py` now has **one shared lock for all model work**
    (`INFERENCE_LOCK`, used through `_Turn`). SAM's encode and decode and both
    detectors take turns instead of fighting over the CPU cores.
  - On opening a photo, or switching to assisted mode, the browser asks for
    **suggestions first**; SAM's encode queues behind them.
  - The time each request waited for its turn is logged (`wait_ms` on
    `ai_prepare`, `ai_segment`, `ai_detect`).
  - Expected: suggestions in about 0.2 s plus whatever is already running, and the
    encode about 0.8 s after that, matching notebook 02's one-at-a-time figures.
  - The study numbers above were measured **before** this fix and stay as they
    are. The report should present the fix as a consequence of the study.
- **Limits.**
  - One participant and 20 images.
  - The halves are different images, so difficulty differs (30 vs 26 required
    objects).
  - Manual went first: practice may have favoured assisted, which came second, so the
    measured saving may be too large.
  - Report these as a small pilot study, not a general result. A second person doing
    the swap (A assisted first, then B manual) would help balance both practice and
    image difficulty; the protocol in notebook 03 says so.

---

# Phase 5b — Training our own YOLO11n: from scratch vs pretrained (27 November 2026)

*Prepared 27 Nov. **Started on the university data lab (GPU) that evening, then
stopped before the runs finished: paused, no results.** Notebook 04 has not been
run. The first version below (5 classes) was later replaced by 80 classes
(§3 (d)).*

## 1. Initial build

Yuvraj's request: train a model ourselves, to show both a pretrained model and one
we built and trained. Options discussed: our own CNN detector (rejected: too much
untestable new code for two days, and a weak result) and our own CNN class
suggester (offered). **Chosen: the same YOLO11n architecture, from random weights,
compared with the pretrained one.**

- **New folder `training/`** (not in `eval/`, at his request): `train_yolo11n_coco5.ipynb`,
  `README.md`, `requirements.txt`, and `data/`, `results/`, `trained/`.
- **The experiment, three ways, same architecture:**
  A = pretrained YOLO11n (Kontur's, evaluated only); **B = from scratch**
  (`YOLO("yolo11n.yaml")`, `pretrained=False`: every weight random);
  C = fine-tuned from the pretrained weights. B and C get the same data, epochs
  (100), image size, seed (2026) and settings; no early stopping.
- **Data, downloaded by the notebook:** the COCO annotations zip, then only the
  needed images, in parallel, skipping what is already there. Five classes
  (person, car, bicycle, dog, chair). Train: a class-balanced 20k-image subset
  of train2017 (rarest class first). **Three splits:** train, val (1,000 other
  train2017 images, for picking the best epoch) and test (every val2017 image
  with the classes). The test split is used only for the final A/B/C comparison.
- **One evaluation for all three:** pycocotools COCO AP on the test split,
  restricted to the five classes (model A's other 75 classes are dropped), with
  the standard mAP settings (conf 0.001, 300 boxes); plus per-class AP, time per
  image and parameter count.
- **Evidence written to `training/results/`:** environment (GPU, versions,
  settings, training hours), dataset (image ids per split, object counts),
  metrics per model, `comparison.csv`, `ap_per_class.png`,
  `learning_curves.png`, each run's Ultralytics `results.csv`/`results.png`/
  confusion matrix/`args.yaml`. Our weights go to `training/trained/` (~5 MB each).
- **Resumable:** `RESUME = True` continues an interrupted run from `last.pt`.
- **`.gitignore` at the root**, ready for the GitHub repository. Out:
  `report/` (his name and matriculation number), `.venv311/`, the pretrained
  weights (re-downloaded; `mobileclip_blt.ts` is over GitHub's 100 MB limit),
  `data/`, `eval/data/`, `training/data|runs|pretrained/`. In: code, docs,
  notebooks, `eval/results/`, `eval/studies/` (5.4 MB, the study evidence),
  `training/results/` and `training/trained/`.

## 2. Issues faced

**(a) Final scores on the epoch-picking set would flatter B and C.** Ultralytics
picks `best.pt` by its validation set; reporting on the same set would favour
the trained models over A.

**(b) A `.gitignore` pattern that hid our own results.** An unanchored `yolo*.pt`
also matched `training/trained/yolo11n_*.pt`, and `data/` also matched
`training/data/`.

**(c) A name clash in the notebook draft:** the training function and the set of
training image ids were both called `train`.

## 3. How it was solved

**(a)** Three splits: val (from train2017) only for epoch selection, test
(val2017) only for the comparison.

**(b)** Patterns anchored to the root (`/weights/*.pt`, `/*.pt`, `/data/`) and
checked in a throwaway git repository: every path lands on the intended side.

**(c)** Renamed to `train_ids` / `val_ids` / `test_ids`. All 13 code cells
compile; nothing was run.

**(d) Later on 27 Nov, at Yuvraj's request:** model creation and evaluation are
now **two notebooks**, and all evaluation lives in `eval/`:
- `training/train_yolo11n_coco5.ipynb` (20 cells): data download, splits, labels,
  training B and C. Writes `training/results/dataset.json`, which records every
  split's image ids.
- `eval/04_scratch_vs_pretrained.ipynb` (10 cells): reads that file, evaluates
  A, B and C on the test split, writes `eval/results/scratch_vs_pretrained/`.
- **Model A and C's starting point are now Kontur's own `weights/yolo11n.pt`**
  (the exact file the app uses; downloaded there if missing), not a separate
  copy in `training/pretrained/`.
- The raw detection files of notebook 04 (about 800k boxes per model) are kept
  out of git, since they could exceed GitHub's 100 MB limit; metrics, table and
  charts are committed.
- **The repository will be public** (Yuvraj submits its link to the professor).
  His decision: keep his first name in the docs; `report/` stays out of git.
- Both notebooks' code cells compile; nothing was run.
- **One README, one requirements file** (Yuvraj: no duplicates). The training
  instructions, the A/B/C table, the splits and the output table moved into the
  root `README.md` ("Training our own YOLO11n"); `training/README.md` and
  `training/requirements.txt` were removed. The root `requirements.txt` already
  held every package the training needs, and now says so. COCO is now credited
  in the README.
- **Switched to all 80 COCO classes** (27 Nov, Yuvraj: "A can detect all 80
  classes, B and C only 5: that doesn't sound fair"). Training on all of
  train2017 now fits on the data lab GPU (one RTX A6000, 48 GB). He ran the 5-class
  version's data steps first (21k images downloaded) and pushed the notebook;
  it was pulled and rewritten (renamed `train_yolo11n_coco.ipynb`):
  - **Classes:** all 80, read from the annotations, in COCO's order (= YOLO's 0–79).
  - **Splits:** val = 1,000 random train2017 images **chosen first**; train = every
    other train2017 image with an object (~116k); test = **all 5,000 val2017
    images**, the official benchmark. A should therefore score close to
    Ultralytics' published 0.395 AP: a free sanity check of the evaluation.
  - **Folders kept in sync with the splits:** already-downloaded images are moved
    to their new split's folder, strays deleted, labels and YOLO label caches
    rebuilt. The 21k images from the 5-class run are reused.
  - **Fair settings:** fixed `BATCH = 64` for both (AutoBatch could pick
    different sizes), `EPOCHS = 50` (fits one GPU before Sunday), no early stop.
  - **B and C run in parallel** on the one GPU, as background processes
    (`subprocess`, own session, log per run), so a closed browser tab does not
    stop them. A *Status* cell (epochs, hours left, best val mAP) and a *Finish*
    cell (copies best weights and curves into `trained/` and `results/`).
  - **Quick check** cell: one epoch of B and C on 1% of the data before the long run.
  - eval/04: 80 classes, all 5,000 test images, a per-class CSV, an 80-class chart,
    a B-vs-A scatter per class, and the 0.395 sanity line.

  Issues found while writing it (nothing run yet):
  - **(e) The 5-class val split had no bicycles** (`bicycle: 0, dog: 4` in his run):
    val was drawn *after* the balanced train selection had used up the rare
    classes. Fixed by choosing val first.
  - **(f) Stale images would leak between splits:** YOLO trains on every file in
    `images/train`, so an image from the old split left there would be trained
    on even if it is now in val. Fixed by syncing each folder to its split.
  - **(g) Two runs racing on shared files:** the AMP self-check model and YOLO's
    label caches are written by whichever run starts first. Fixed: C starts only
    once B has built the caches; caches left by the quick check (built for 1% of
    the data) are deleted before launch.
  - **(h) Restart-safety:** after a kernel restart, Status and Finish work after
    re-running only the first cells; `environment.json` keeps its original start
    time. An evaluation edge case (a model with no detections) no longer crashes.

- **First launch on the data lab failed (27 Nov): `/dev/shm` is 64 MB.** The data
  steps ran cleanly (train 116,266 images, val 1,000, test 5,000; all 80 classes in
  every split; machine: RTX A6000, 20 CPU cores). The quick check then failed with
  hundreds of `unable to allocate shared memory(shm) ... No space left on device`.
  Cause: PyTorch's data-loading workers hand each batch to the training process
  through shared memory; one batch of 64 images at 640 px is ~78 MB, and the
  container (Docker default) has 64 MB. Fix, with Yuvraj: `WORKERS = 0` (the
  training process loads images itself; no shared memory) and, to fit the
  deadline without workers, **`TRAIN_FRACTION = 30_000`**: Ultralytics' `fraction`
  takes exactly 30,000 train images (the first in file-name order, i.e. COCO id
  order), the same for B and C; val and test stay complete; no data step re-run,
  nothing deleted (checked in the installed Ultralytics: `fraction` applies to
  the train split only and accepts an image count). B and C still run in
  parallel: with 0 workers each run loads on one CPU core, and there are 20.
  The report states that B and C were trained on a 30k-image subset and why.
- **Training started on the data lab (27 Nov evening).** The quick check passed;
  B and C launched in parallel. Measured: about **5 min per epoch** for each run
  (30k images, 0 workers), so about **4 h** for 50 epochs. After epoch 1: val
  mAP50-95 B 0.0003, C 0.288. Yolo's progress bars were invisible in the
  notebook: the runs are background processes writing to `runs/<tag>.log`, and
  the data lab's Jupyter lacks `ipywidgets`. Added a **"Watch live" cell** after
  Status: the status table plus each run's newest progress line, refreshed
  every 30 s; stopping it does not stop training. (When inserting it, the
  newline escapes in one line were turned into real line breaks by shell escaping;
  caught by the compile check and rebuilt from raw strings.)
- **Back to training inside the notebook (27 Nov, Yuvraj).** The background
  processes were hard to follow: no progress bar in the notebook, Status/Watch
  cells to re-run, and a kernel restart did *not* stop them (by design), which
  was confusing. He stopped both runs. Now:
  - no `subprocess`, no `PARALLEL`, no Launch/Status/Watch cells;
  - **Train B** and **Train C** cells train in the notebook, one after the
    other. Ultralytics draws its own progress bar (no `ipywidgets` needed), so
    the live bar shows under the cell;
  - **automatic resume**: a run with `last.pt` and fewer than `EPOCHS` epochs
    continues from its last epoch (its original settings come from the
    checkpoint); a finished run is skipped; `FRESH_START = True` starts over.
    This replaces `RESUME`, so a forgotten flag can never restart a run from
    zero and lose hours;
  - each run copies its best weights and curves into `trained/` and `results/`
    when it ends (no separate Finish step); a *Summary* cell prints both.
  - Cost: B and C now run one after the other, about 4 h each instead of about
    4 h together.

- **GitHub repository** `github.com/yuvrajghag5/Kontur` (public; its link goes to
  the professor). GitHub had created it with an MIT licence. Kontur imports
  Ultralytics, which is AGPL-3.0, so at Yuvraj's choice the licence was switched to
  **AGPL-3.0** (official text from gnu.org) and the README says so.
  `archive/satellite/` is left out of the repository (his choice; it belongs to the
  Deep Learning course) but kept locally. First push: one commit on top of
  GitHub's "Initial commit".

---

# Phase 4g — No hard-coded labels (28 November 2026)

*Written 28 Nov; **tested by Yuvraj** the same day.*

## 1. Initial build

Prompted by the professor's email (28 Nov): the tool must be general-purpose;
*"labels must not be hard-coded in the source code"*; the AI must help on new image
types and classes. Per-project, user-typed labels already existed, but the source
contained label lists: the 80 COCO names grouped in `COCO_GROUPS` and a synonym
table in `app/models.py`, and three quick sets in `app/static/app.js`. They were
only picker shortcuts and a name-matching aid, but they read as "built around COCO".

- **Removed** `COCO_GROUPS`, `COCO_NAMES`, `COCO_SYNONYMS`, `coco_match`,
  `yoloe_decoys`, `coverage` and the quick sets.
- **The detector's names are read from its weights at run time:**
  `Detector.vocabulary()` returns YOLO11n's `model.names`. It is used for the picker
  shortcuts, the coverage badges and the YOLOE decoys.
- **Matching a user's label to a detector name** (`match_name`): the same word,
  ignoring case, spacing, `_`/`-`, and a plural `s`/`es`. Nothing fuzzier; the UI
  shows every match.
- **Class picker:** leads with "Your labels for this project: type the labels you
  need, any names, for any kind of image". The detector's names are a collapsed,
  optional *shortcuts* section (alphabetical; no groups, no quick sets).
- Check: the 80 COCO names, read from `instances_val2017.json`, searched as quoted
  strings in every `app/` file: **0 hits** (comments reworded too). *(True on 28 Nov,
  before `detector_groups.json` and later comments. See "requirements check", 29 Nov,
  Phase 6.)*

## 2. Issues faced

**(a) The synonym table was the only way "table" reached YOLO11n's "dining table".**
Without a hard-coded table that mapping is gone.

**(b) The evaluation must measure the same detectors as before.**

## 3. How it was solved

**(a)** Accepted as the price of a general tool: a label YOLO11n does not know by
the same name is still suggested by YOLOE (which reads names), and the badge shows
honestly that YOLO11n does not cover it. Typing the detector's own name, or
picking it from the shortcuts, enables YOLO11n.

**(b)** Notebook 02 passes the 80 exact COCO names: each matches exactly, and YOLOE
gets no decoys (all 80 are taken), so the measured detectors are unchanged.

**(c) The shortcut chips lost their groups** (Yuvraj, after testing: "keep the same
layout, categories like kitchen, furniture, food"). The model file holds names
only, and typing groups into the code would re-introduce label lists. Solved with
**COCO's own grouping**: every COCO category has a `supercategory` in the official
annotation file. `app/make_detector_groups.py` copies it into a data file,
`app/detector_groups.json` (12 groups: Person, Vehicle, Outdoor, Animal, Accessory,
Sports, Kitchen, Food, Furniture, Electronic, Appliance, Indoor; 80 names). The
server reads it at run time, keeps only names the detector really has, and lists
anything else under "Other". The code still contains no label name (re-checked:
0 hits); the grouping is COCO's, not ours.

---

# Phase 5c — Does the AI help on a new domain? (28 November 2026)

*Written and **run by Yuvraj** on 28 Nov (laptop CPU); results in §4.*

## 1. Initial build

The professor's scope note asks that the AI *"still help when it sees new image types
and new classes"*. Every earlier measurement was on COCO. `eval/05_new_domain_kvasir.ipynb`
measures the same AI, **through the app's own code**, on **Kvasir-SEG** [Jha et al.,
MMM 2020]: colonoscopy images with expert polyp masks, a domain and a class none of
Kontur's models was trained on (46 MB, research/education use with citation).

- **100 images** (seed 2026); each separate mask region ≥ 16×16 px is one object.
- **A. MobileSAM:** notebook 02's protocol unchanged (`E.simulate_clicks`, NoC@85/90,
  box prompt); results side by side with COCO, plus one chart with both curves.
- **B. YOLOE with the typed label "polyp"** (zero-shot): COCO box AP, and P/R at the
  app's 35%; run **with the app's decoys and without** them, and listing what YOLOE
  called polyps instead (the names they were dropped under). YOLO11n's coverage of
  "polyp" is recorded: it cannot suggest it.
- **C. YOLOE → SAM:** outline IoU when a correct suggestion is accepted.
- Results: `eval/results/kvasir/` (`kvasir_quality.json`, `sam_clicks.csv`,
  `sam_iou_vs_clicks.png`, detection files).

## 2. Issues faced

**(a)** Kvasir's masks are JPEGs (compression noise around edges). **(b)** Some images
show more than one polyp. **(c)** On 25 Nov a local filter blocked `.zip` downloads from
Python.

## 3. How it was solved

**(a)** Thresholded at half brightness; regions under 16×16 px skipped. **(b)** Each
connected region is its own object, as COCO counts instances. **(c)** The shared
`E.download` already says where to save the file from a browser; the notebook then
uses it as it is.

**(d) Run 28 Nov (Yuvraj, laptop CPU).** Python's download failed this time with
`CERTIFICATE_VERIFY_FAILED` (certificate check, not the zip filter); the zip was saved
from the browser. Certificate checking was deliberately left on.

## 4. Results (28 November 2026)

100 Kvasir-SEG images, 109 polyps.

**MobileSAM generalises, after one correction click:**

| | 1 click | 2 | 3 | 5 | box | NoC@85 | reach 85% in 5 |
|---|---|---|---|---|---|---|---|
| COCO photos (02) | 0.57 | 0.65 | 0.73 | 0.77 | 0.78 | 3.45 | 52% |
| **Kvasir polyps** | **0.36** | **0.64** | **0.72** | **0.81** | **0.85** | **3.01** | **74%** |

- The first click is bimodal: half the polyps get IoU < 0.2 (SAM picks the wrong
  extent of a soft-edged object), 28% get ≥ 0.7. One more click fixes it: median IoU
  0.19 → 0.70 (2 clicks) → 0.88 (5 clicks); **from a box, median 0.90**.
- **At 2 and 3 clicks, polyps score just below COCO objects** (0.64 vs 0.65, then
  0.72 vs 0.73). **They score higher at 5 clicks** (0.81 vs 0.77) **and from a box**
  (0.85 vs 0.78), and more reach 85% IoU within 5 clicks (74% vs 52%). Speed
  unchanged: encode 0.8 s, 0.06 s per click. *(Corrected 29 Nov: this had said "as
  well as or better" from 2 clicks on.)*
- Practical advice for new domains (GUIDE/report): drag a box, or expect a second click.

**YOLOE with the typed label "polyp": it knows *where*, but is not confident:**

- Without decoys: AP 0.23 (AP50 0.34). With the app's decoys: AP 0.03.
- **Every score is tiny:** highest 0.046 (without decoys). So at the app's 35% (or any
  threshold down to 5%) **nothing is shown**: precision/recall 0 at 35%, and part C
  (YOLOE→SAM) had no accepted suggestions to test.
- **But the ranking is useful:** in 43 of the 58 images where YOLOE returned any box,
  **its top box is a polyp** (74%). Absolute confidence is meaningless on an unfamiliar
  domain; the relative order is not.
- **Decoys hurt on a new domain:** YOLOE called the polyps "person" (20), "orange" (16),
  "cake" (12), "donut" (7), "apple" (3), and the decoy rule dropped them. Correct top
  boxes fall from 43 to 6 images.
- YOLO11n cannot suggest "polyp" at all.

**Design implications → built the same day (Phase 4h, below).**

---

# Phase 5d — Failure cases (29 November 2026)

*Written 29 Nov, after the app was final. Claude ran it on the saved results (it runs
no model and no part of the app); Yuvraj has not run it yet.*

## 1. Initial build

The professor's checklist asks for the evaluation "with failure cases". The report
mentioned some, but had no section about them.

- **`eval/06_failure_cases.py`** uses the saved results of notebooks 02, 03 and 05, the
  labels and logs of both effort studies, and COCO's annotations and images. It writes
  `failure_cases.json` and two figures to `eval/results/failures/`. The study databases
  are opened so that they cannot change (`immutable=1`).
- **Report:** new sections 6.5 (method), 6.6 (the version each test used) and 7.6
  (failure cases), with Tables 8–12 and Figures 9–11. Table 2 now also has F1 and AP by
  object size. Section 8.2 says how the wrong AI labels were accepted. The development
  table is now Table 13.

## 2. Issues faced

**(a) One wrong label too many.** A first, quick check found 14 wrong labels, but
notebook 03 has 13. One chair has an IoU of almost exactly 0.5, the limit. The check
drew COCO's outlines itself, slightly differently from notebook 03.

**(b) "Wrong" can have several causes.** Some labels follow a different definition from
COCO, such as an armchair that COCO calls a couch.

**(c) "Worse after five clicks" also counted tiny drops.** 57 of 300 COCO outlines got
worse (19%), but many of the drops are very small.

**(d) One description was wrong.** A label first described as one rider and a motorbike
covers two riders. This was seen in the figure.

**(e) One cause was wrong, and one cause name did not fit.** The label in the bus window
was marked as "unclear", but Yuvraj can see a person there. "It depends on what counts
as the class" does not fit a real person whom COCO simply did not label.

## 3. How it was solved

**(a)** The script uses COCO's own masks and notebook 03's scoring rules. It stops
unless its numbers of wrong labels and missed objects match notebook 03 in all four
halves; they do.

**(b)** Each of the 13 labels was drawn with COCO's outlines and given a cause. This is
a judgement. Claude suggested the causes from the images, and **Yuvraj reviewed them on
29 Nov** with a numbered picture of all 13. He answered questions about the four least
certain ones (labels 7, 9, 11 and 12 in that picture) and did not object to the other
nine. He also made the labels, so this was not an independent check. All the causes are
listed in the script.

**(c)** The script also counts drops of more than 0.05: 23 (8%).

**(d)** The description was corrected and the figure made again.

**(e)** That label now has the cause "COCO labels it differently or not at all". This
name replaces the old one and fits all five labels in the group. The chair in
`coco_000000124659` is now described more exactly: its outline misses the chair's back.
The number of wrong labels did not change.

## 4. Results

- **Found at 35%, by size** (small / medium / large; 287 / 235 / 168 objects): YOLO11n
  18% / 64% / 80%, YOLOE 21% / 54% / 73%.
- **Wrong boxes** (no matching COCO object / right class, but a repeat or a box that
  does not fit / right place, wrong class): YOLO11n 44 / 41 / 12 of 97, YOLOE 74 / 43 /
  14 of 131. COCO does not label every object, so some may be right.
- **SAM, IoU below 0.5** (after 1 click / after 5 clicks / from a box): 117 / 28 / 21 of
  300 COCO objects, and 73 / 9 / 3 of 109 polyps. Worse after 5 clicks than after 1:
  57 (23 by more than 0.05) and 8 (5 by more than 0.05).
- **Wrong study labels, judged cause:** manual 5 = 2 outline, 3 that COCO labels
  differently. Assisted 8 = 5 outline, 1 wrong object, 2 that COCO does not label. So 5
  of the 13 may be acceptable, but all 13 still count as wrong, because every label is
  scored by the same rule.
- **How the 8 wrong AI labels were accepted:** 7 with *Accept all*, 1 from the list.
  YOLOE scored them 36–84%, and none was changed after it was saved. *Accept all* was
  also used for 43 of all 46 accepted suggestions, so this does not show that it causes
  more mistakes than accepting them one by one.
- **Missed objects** (manual / assisted): pilot 7 / 9, balanced 6 / 4.
- **Polyps with best guesses:** 80 of 109 found (29 missed); 201 of the 281 boxes shown
  are wrong.

**Limits:** only 13 wrong labels; the causes were judged after the results were known;
the results do not cover Auto or the final version of the app.

---

# Phase 4h — New-domain fixes: automatic decoys, best guesses (28 November 2026)

*Written 28 Nov after eval/05's results; **run and measured by Yuvraj** the same day
(§4).*

## 1. Initial build

Both fixes follow directly from Phase 5c §4.

- **Decoys "auto"** (`Detector.detect(use_decoys="auto")`, the app's default): YOLOE gets
  decoys only if at least one of the project's labels is a name the fast detector
  knows. A project with only new labels (e.g. "polyp") gets none. `True`/`False`
  still force them, which eval/05 part B uses to keep its old numbers.
- **Best guesses** (`guesses=3`): for each *custom* label, YOLOE looks down to 0.1%
  confidence and returns its 3 best boxes below the normal cut, flagged `guess`.
  Familiar labels are unchanged.
- **UI:** guesses are drawn with a fine dotted edge and a `polyp?  guess` tag, marked
  `guess` in the list, shown regardless of the confidence slider, and **never
  accepted by Accept all** (the pilot study's automation-bias lesson). A checkbox
  "Best guesses for your own labels" (on by default) hides them. The panel says
  "N low-confidence guesses for your own labels: check each one". `sug_accept` and
  `sug_reject` log `guess`; the server logs `n_guesses`.
- **eval/05, part D:** runs YOLOE exactly as the app now does (asks at 15%, shows
  from 35% plus guesses) and scores what the user sees: is the first box a polyp,
  recall and precision of the shown boxes, and SAM's outline IoU when a correct box
  is accepted. Part B is pinned to `guesses=0` and keeps measuring the old behaviour.

## 2. Issues faced

**(a)** Changing `detect()` could silently change the COCO measurements of notebook 02.

## 3. How it was solved

**(a)** Guesses and the decoy switch only act on *custom* labels. With notebook 02's 80
COCO names, none is custom (checked against the COCO annotation file: 0 of 80), so no
guesses appear and the decoys are the same as before (empty); the COCO results stay
valid without a re-run.

## 4. Results: eval/05 part D (28 November 2026)

Re-run after a kernel restart (the first attempt still had the old `app.models` loaded).
Parts A and B reproduced exactly. What the user sees on 100 Kvasir images, label "polyp":

| | App before 28 Nov | **App now** |
|---|---|---|
| Images with any suggestion shown | 0 | **98** |
| First box shown is a polyp | – | **59%** of images |
| Polyps found among the boxes shown | 0% | **73%** |
| Boxes shown that are polyps | – | 28% (2.8 boxes per image) |
| Accepted correct box → SAM outline IoU | – | **0.84** (85% of outlines ≥ 0.75) |

- Typically one of the ~3 dotted guesses is the polyp; accepting it gives an outline as
  good as a hand-drawn box prompt (0.85, part A). Wrong guesses need no action; they can
  simply be left.
- Precision is low by design (3 guesses, shown regardless of score); this is why guesses
  look different and are excluded from Accept all.
- **Part E added (28 Nov, Yuvraj: "I want to see the detected images"):** two figures,
  `suggestions_examples.png` (8 images: expert outline green; boxes the app shows,
  numbered, yellow if a polyp / red dashed if not; SAM's outline after accepting a correct
  box, cyan; chosen to include failures) and `sam_examples.png` (8 polyps from the worst
  to the best first click: one click vs box, with IoUs).

---

# Phase 4i — Project type chosen at creation (28 November 2026)

*Written 28 Nov; **tested and approved by Yuvraj** (28 Nov), after the two fixes below.*

## 1. Initial build

Yuvraj wanted Kontur to ask *what you will label* when a project is
created. Until then, it showed Select / Box / Polygon on every project, and "Select"
was unclear.

- **New project dialog:** name **and** "What will you label?": **Boxes** (a rectangle
  per object; object detection) or **Outlines** (the exact shape; segmentation, the
  export also gives boxes and masks). Required; steps now read *Name & type → Labels
  → Images*.
- **Stored per project** (`kind` in `projects.json`; `POST /api/projects {name, kind}`).
  Projects from before (and both study folders) are **"mixed"** and keep every tool,
  so nothing measured changes.
- **The toolbar shows only the project's tools:** boxes → *Edit · Box · AI box*;
  outlines → *Edit · Outline · AI outline*. "Select" is renamed **Edit**, and every
  tool has a tooltip saying exactly what it does; "Polygon" is renamed **Outline**.
- **The AI follows the type:** in a box project an AI click (or drag) previews and
  saves the **tight box of SAM's outline**; an accepted suggestion keeps the
  detector's box (no SAM call, faster). Outline projects behave as before.
- **Export** pre-ticks the formats that fit the type (boxes: COCO + YOLO detection;
  outlines: COCO + YOLO segmentation), remembered per type.
- **Home cards** show the type as a badge.

## 2. Issues faced

**(a)** Old projects and the evaluation study folders have no type.

## 3. How it was solved

**(a)** A missing type reads as "mixed": all tools, behaviour unchanged.

**(b) Bug found by Yuvraj's first test: "a project called 'test' already exists" while
the home page listed nothing.** The project *had* been created (registry entry, folder),
but the server then crashed logging it: `server_event("project_create", ..., kind=...)`
passed `kind=` to a function whose own first parameter is called `kind` (the event
name), so Python raised *got multiple values for argument 'kind'* after the save. The
browser got an error, never opened the project, and the second click hit the name
check. Fixed by logging `project_kind=`; no other call does this (checked). The home
page now also refreshes after a failed create, so a half-created project can't hide.

**(c) Second test finding: a Boxes project still showed the Outline tool.** The code set
the button's `hidden` attribute, but the stylesheet gives every button
`display: inline-flex`, which beats the browser's own `[hidden] { display: none }`.
Fixed with one global rule, `[hidden] { display: none !important; }`.

---

# Phase 4j — Navigation bar and Trash page (28 November 2026)

*Written 28 Nov; **tested and approved by Yuvraj** (28 Nov).*

## 1. Initial build

Yuvraj: a navigation bar next to the logo, and a Trash page to delete trashed
projects for good ("I'm having issues with that").

- **Navigation bar** beside the Kontur wordmark on the home pages: **Projects** and
  **Trash** (with a count of trashed projects); the current page is underlined. Each
  has its own address (`#/`, `#/trash`), so Back works.
- **Trash page:** every trashed project, newest first, with its name, type, when it was
  deleted, images, labels and size on disk. **Restore** moves it back to Projects
  (keeping its original number when free; a name clash gets "(restored)"). **Delete
  forever** removes its folder from the disk after a confirm that names what will be
  lost and says it cannot be undone. **Empty trash** does all of them, with the same kind
  of confirm.
- **Server:** `GET /api/trash`, `POST /api/trash/{name}/restore`,
  `DELETE /api/trash/{name}`, `DELETE /api/trash`. Trash names must match
  `<id>-<YYYYmmdd>-<HHMMSS>` and exist, so no other path can be touched. Folder removal
  also clears files Windows marks read-only.
- **Deleting a project now writes `trashed.json`** into its trash folder (name, type,
  dates), so the Trash page can show its name and restore it properly. Older trash
  folders have no note; they show as "Project <id>" with their counts and size, and
  restore under that name.

## 2. Issues faced

**(a)** The registry entry is removed on delete, so older trashed projects have lost
their names.

## 3. How it was solved

**(a)** From now on a note is kept in the trash folder; older ones fall back to their
number. Checked on the real `data/trash/` (8 folders): all match the name pattern and
have a readable database (one is the 17 Nov practice project, 15 images).

---

# Phase 4k — Guesses when known and new labels are mixed (29 November 2026)

*Written 29 Nov; **run by Yuvraj** the same day, in the app (§4) and in eval/05 part F
(§5). Accept all was tested later (§6).*

## 1. Initial build

Yuvraj tested a label outside COCO's 80 classes, "dragon fruit", in a Boxes project
that also had "bicycle". **No guesses appeared**, although the docs promised up to 3
for such a label. The log agrees: all three YOLOE runs on the two dragon fruit photos
have `n_guesses: 0` and 2–3 ignored objects.

- **A second search** (`Detector.detect`). When new labels are prompted together
  with other names (known labels or decoys), YOLOE also searches for the new labels
  alone. It shows up to 3 boxes per new label and skips repeats (same label,
  IoU > 0.5) of a first-search suggestion.
- **All boxes of the second search are guesses, whatever their score**, because
  nothing guards that search against wrong names. So Accept all never takes them.
  The first search still uses decoys as before.
- **Log and panel:** `ai_detect` gets `searches` (1 or 2). The panel says "guess"
  instead of "low-confidence guess", because a guess can now have a high score.
- **eval/05, part F:** the labels "bicycle" + "polyp" on the same 100 images, compared
  with part D ("polyp" alone). It also counts the false bicycle boxes and measures
  the time per image. Writes `app_mixed.json`. The existing cells are unchanged.

## 2. Issues faced

**(a) Why guesses can go missing.** One known label turns the decoys on. In the
installed Ultralytics code, a new label's boxes can then be lost in three ways, all
before Kontur picks its guesses: each box keeps only its best-scoring name; with
decoys on, overlapping boxes are removed across all names; and at most 100 boxes are
kept. The log does not save the removed boxes, so which of these happened here is
unknown. Part D missed this because it used only one label.

**(b) No decoys, same problem.** If all 80 of YOLO11n's names are labels, there are
no decoys, but those labels can still hide a new one.

**(c) Changing label names is slow.** Ultralytics drops its predictor on every
change, and building a new one copies the model. Two label lists would mean two
rebuilds for every image. The 600 MB text encoder was attached to the model, so it
was part of what gets copied.

**(d) The measured results must not change.**

## 3. How it was solved

**(a, b)** The second search depends on whether new labels share the first search
with **any** other names, not on whether decoys are on.

**(c)** `_predict_yoloe` keeps the two most recently used predictors, one per label
list, and puts the right one back. Each has its own copy of the names. If
Ultralytics rebuilds one by itself, Kontur clears both and sets the names again, so
that result is never used. The text encoder is attached only while names are
embedded. The first image after a label change is still slow, because a predictor
has to be built for each new label list.

**(d)** With only known or only new labels there is still one search with the same
settings (the predictor handling in (c) is new for every project). This covers
notebook 02 (80 known names) and eval/05 parts B (no guesses) and D ("polyp" alone).
Their results should therefore stay the same; re-running notebook 05 checks its own.

**Known cost:** suggestions are slower in mixed projects (times in §4 and §5). An
image without the new object can also show up to 3 wrong guesses for each new label;
how often this happens has not been measured yet.

## 4. First app test (29 November 2026)

Yuvraj's two dragon fruit photos, from the project's log (YOLOE, asked at 15%):

| Version and labels | Searches | Guesses: whole-and-cut photo | Guesses: other photo | YOLOE time |
|---|---|---|---|---|
| Before the fix, bicycle + dragon fruit | 1 | **0** (both runs) | **0** | 0.46–0.49 s (whole-and-cut photo) |
| Before the fix, dragon fruit alone | 1 | 3 | 1 | 0.29 s (other photo) |
| **After the fix, bicycle + dragon fruit** | **2** | **3** | **1** | 0.63–0.74 s (both photos) |

Times leave out runs where YOLOE was being set up for new label names.

*The original log no longer exists:* project 9 was permanently deleted on 29 Nov, after
these numbers were read from it. To repeat the test, use the same two photos: the
"before" rows need the code from commit `1af2ca8`, and the "after" row needs the current
code.

- **The cause is confirmed:** before the fix, removing "bicycle" (which also turns
  the decoys off) brought the guesses back. After the fix they appear with "bicycle"
  still there, in the same numbers. Which of the three ways in §2 (a) hid them is
  still unknown.
- **The scores are tiny:** Yuvraj accepted 3 of the 4 guesses; they scored 0.059,
  0.008 and 0.071. A normal cut-off (15% or 35%) would have hidden all three.
- **The known label still works:** on the bicycle photo, YOLOE suggested the bicycle
  at 93% (accepted), with no wrong dragon fruit guess.
- **The first run after a restart is slow:** the browser waited 9.0 s on the bicycle
  photo (1.2 s in the two searches); the rest includes preparing the label names.
- **This is a first check, not a measurement:** three photos and one new label. Part F
  (§5) uses 100 images.

## 5. Results: eval/05 part F (29 November 2026)

Yuvraj re-ran the whole notebook after a kernel restart (CPU; 100 images, 109 polyps).

**Parts A, B and D did not change.** Every quality number in the saved result files is
the same as on 28 Nov, and part B's saved detections are identical. Only times
differ. Part C again had no suggestion at 35% to test. So the new predictor handling
did not change these results. Notebook 02 (COCO) was not re-run.

**Part F, polyp boxes shown in the app:**

| | "polyp" alone (part D) | **"bicycle" + "polyp" (part F)** |
|---|---|---|
| Images with any polyp box | 98 | **98** |
| First polyp box is right (of all images) | 59% | **59%** |
| Polyps found (recall) | 73% | **73%** |
| Polyp boxes that are right (precision) | 28% | **28%** |
| Polyp boxes per image | 2.81 | **2.81** |
| False bicycle boxes (all 100 images) | – | **0** |

- **Adding a known label no longer hides the new one.** All six polyp results shared by
  both parts are the same. All 100 images were searched twice.
- **Why they match:** the second search is for "polyp" alone, as in part D. So part F
  checks that the fix works; it is not new evidence that guesses are accurate. Most
  guesses are still wrong (28% precision).
- **The old app was not run with these two labels,** so part F has no direct "before".
  The old app's problem is shown by the dragon fruit test (§4). Part B (decoys on, no
  guesses) shows decoys hiding polyps.
- **Slower:** the two searches took a median of **0.91 s** per image (slowest 1.25 s).
  In the same run, part B's single search took **0.19–0.20 s**. That is over 4× as
  long, not the expected 2×; the cause is unknown. The app test took 0.63–0.74 s
  (§4). Times also vary between runs, so treat them as rough.
- **Not measured:** every Kvasir image has a polyp, so this test cannot show how often
  wrong guesses appear when the object is **not** in the image. It also has only one
  known and one new label, and no real bicycles.

## 6. Accept all (29 November 2026)

**Yuvraj tested Accept all: it does not accept guesses.** The user has to accept each
one.

- **What the log can show:** when only guesses are on screen, the app says "only guesses
  shown: accept them one by one" and stops before it logs anything. So the log has no
  entry for the test. All 15 accepted suggestions in the "tiff test" project (the only
  project left when its log was checked) were guesses accepted with a click.
- **What it does not show:** that project has only new labels (dragon fruit and polyp),
  and all 18 YOLOE runs searched once. So the log has no test with guesses from the
  second search, or with guesses and normal suggestions on screen together. The code
  (`acceptAllSugs`) skips every box marked `guess`, whichever search it came from.

---

# Phase 4l — Special TIFFs, and "images" instead of "photos" (29 November 2026)

*Written 29 Nov. The conversion was tested outside the app, then **Yuvraj tested the
upload in the app** the same day: it works (§4).*

## 1. Initial build

Both changes came from the requirements check (Phase 6) and were requested by Yuvraj.
They support the professor's "any image domain" rule.

- **Special TIFFs** (`app/store.py`). `png_ready` converts images PNG cannot hold:
  CMYK, LAB and other colour types become RGB (transparency is kept). `to_grey` scales
  32-bit integer and float images to 8-bit grey, from the lowest value (black) to the
  highest (white); missing values become black. Types PNG can hold are not converted.
- **One bad file no longer stops an upload.** If an image cannot be read, rotated,
  converted or saved, `add_image` raises a `StoreError`. The server then rejects only
  that file, as it already did for files it could not open. If saving fails, the
  partly written file is deleted and its database row is undone.
- **"images" instead of "photos"** wherever the app shows text: buttons, messages, the
  home page, the export dialog and the README inside the export zip. The "Photos with
  labels drawn" format is now **"Images with labels drawn"**. Upload messages say
  "could not be added", because saving can fail as well as reading.
- **Not changed:** file names, export format keys (such as `preview`), API routes and
  log event names, so old projects and the study data still work.

## 2. Issues faced

**(a) The obvious fix would have ruined 32-bit images.** Pillow's `convert("L")` cuts
off every value outside 0–255. In a test, a smooth ramp of 16 shades kept only 2, or
1 if it had missing values. The upload would have worked, but the image would have
been useless.

**(b) Colour profiles.** Pillow copies an image's colour profile into the PNG. After
conversion, a CMYK profile would be wrong for the new RGB image.

**(c) An error could leave a broken file behind**, for example if saving failed
halfway.

## 3. How it was solved

**(a)** `to_grey` scales the values instead of cutting them off.

**(b)** The old profile is removed when an image's colours are converted. The
conversion does not use the profile, so colours can differ slightly.

**(c)** The partly written file is deleted, and the error undoes the new row.

**Tested outside the app:** the conversion code was first run in a separate script
with small images in memory, then copied unchanged into `store.py`:

- **Scaling:** float and 32-bit integer ramps kept all 16 shades in the right order; a
  ramp over the full 32-bit range kept all 64. Missing values became black, and an
  image with no valid values, or only one value, became all black. There were no
  NumPy warnings.
- **Colours:** CMYK cyan and black and LAB grey gave the expected RGB colours.
- **Files:** every result could be saved as PNG and read by OpenCV, which is how the
  models read images. The size of every TIFF tested stayed the same. The profile in a
  CMYK file was not copied.
- **Other types:** the eight types PNG can hold were not converted, and six other
  unusual types could be saved after conversion.

**Not tested:** an error while **saving** a file (the app test covers a file that could
not be read), large files, real print or scientific files, and how accurate the AI is
on converted images.

**Limits:** the stored copy loses the original 32-bit numbers. One extreme value (such
as a "no data" code) can hide the rest. 16-bit grey images are still stored unchanged
and may look very dark.

**For the app test:** `data/tiff_test/` (not in git) has six images made from one of
Yuvraj's test photos: a JPEG and CMYK, LAB, float, 32-bit integer and 16-bit TIFFs. It
also has a deliberately broken file in the middle.

## 4. App test (29 November 2026)

Yuvraj added the `data/tiff_test/` folder to a new Boxes project. He confirmed six
images and one rejected file; the project's log and stored files agree:

| File | Result |
|---|---|
| `1_normal.jpg` | added (RGB) |
| `2_cmyk.tif`, `3_lab.tif` | added, stored as RGB |
| `4_broken.tif` | **rejected; the files after it were still added** |
| `5_float32.tif`, `6_int32.tif` | added, stored as 8-bit grey using the full range 0–255 (249 shades) |
| `7_grey16.tif` | added, stored as 16-bit grey |

All six kept their size (900×735).

*The original log no longer exists:* project 10 was permanently deleted on 29 Nov at
10:21, after these results were read from it. The test files are still in
`data/tiff_test/` (local only), so the upload test can be repeated.

- **The AI tools run on the converted images.** He used AI box on the CMYK image and
  accepted suggestions on the LAB, float and 32-bit integer images, and on the 16-bit
  one. This shows that they work together, not how accurate they are. AI box was not
  used on the LAB, 32-bit or 16-bit images.
- **YOLOE was less sure about the grey copies:** his accepted dragon fruit guesses scored
  11.5% and 1.6% on the normal image, but 0.3–0.5% on the 32-bit and 16-bit grey
  versions. The boxes were not compared, and this is only one image. Missing colour is
  a possible reason.
- **Other images in the same project:** he added four Kvasir images and the label
  "polyp", and accepted guesses on all four. The export also ran, with all 10 images
  and five formats. The log has **five** exports on the server but only **three** from
  the browser; the reason is unknown.

---

# Phase 4m — The browser loads updated files (29 November 2026)

*Written 29 Nov; **tested by Yuvraj** the same day: it works (§3).*

## 1. Initial build

`index()` in `app/server.py` adds each file's last-changed time to the addresses of
`app.css` and `app.js`, for example `/static/app.js?v=<time>`. The files themselves are
still served in the same way.

## 2. Issues faced

After Phase 4l, Yuvraj still saw "photo" among the formats in the export window. But
`app.js` already said "Images with labels drawn", and no visible "photo" text was left
in the app. The likely cause, not proven, is that the browser used an old saved copy of
`app.js`: its address never changed, and the server does not tell the browser to check
for a newer version. The same could happen to anyone who updates Kontur.

## 3. How it was solved

When a file changes, its address changes too, so the browser has to load the new one.
*Instead of asking users to press Ctrl+F5:* users should not need to know about this.

**Tested:** Yuvraj was asked to restart Kontur and press F5 (not Ctrl+F5). He confirmed
that the export window then said "Images with labels drawn". This supports the old saved
file as the cause, but does not prove it, because Kontur was restarted too.

---

# Phase 4n — One-command start (29 November 2026)

*Written 29 Nov. **The first version worked** in the main project (§4). **The second
version (§5) can be started with any Python from 3.8.** Its fresh install worked
and loaded all three models (§6); downloading Python 3.11 is not tested. Sections 1–4 describe the first version.*

## 1. Initial build

The professor's submission checklist says the code must "run with one command (e.g.
docker compose up)". Kontur needed four commands to set up and one to start. Yuvraj
asked whether Docker is really needed. It is only an example, so he chose a simple
script because of the deadline.

- **`run.py`** (`py -3.11 run.py`) creates `.venv311`, installs `requirements.txt` and
  starts the server. Options such as `--port 8001` go to the server. It uses only
  Python's own library. The app code did not change.
- **README:** one-command setup with a table of common problems, and the steps to
  reproduce the evaluation, in the right order.
- **`phase.md`:** the submission checklist and what is left.

## 2. Issues faced

Found while designing it, before running anything:

**(a) An interrupted install could look finished.** If the script only checked that
`.venv311` exists, stopping the first install would leave Kontur unable to start.

**(b) Package updates.** After an update, the installed packages may no longer match
`requirements.txt`.

**(c) The wrong Python version.** Computers can have several versions. On Yuvraj's, the
default is 3.14, but the packages are pinned for 3.11.

**(d) Git is needed for more than downloading Kontur:** one package (`clip`) is
installed from GitHub.

**(f) Ctrl+C could stop the server during a save.** With `subprocess.call`, Python
kills the server about 0.25 s after Ctrl+C.

**(e) The evaluation could not be followed from a fresh copy.** Notebook 03 needs files
made by 01 and 01b, which are not in Git, but the README did not say so and listed 02
before 01b.

## 3. How it was solved

**(a, b)** After a complete install, the script saves a fingerprint (SHA-256) of
`requirements.txt` in `.venv311/kontur-installed.txt`. If the file is missing or the
fingerprint differs, it installs the packages again. Line endings are ignored, because
Git can change them. An environment made before this script has no such file, so the
first run checks its packages once.

**(c)** Creating the environment with another version stops with the right command. An
existing environment must work and use Python 3.11; if not, the script says which
folder to delete. It never deletes anything itself.

**(d)** The script checks for Git before installing.

**(f)** The script waits until the server has closed by itself. Ctrl+C reaches the
server directly.

**(e)** The README gives the order and says which notebooks need which. It also says
that the study data is included, so nothing has to be labelled again, and what cannot
be reproduced (notebook 04 and the dragon fruit numbers).

**Not tested:** macOS and Linux. On Linux, pip may install the much larger version of
PyTorch for graphics cards.

## 4. Test (29 November 2026)

Yuvraj ran `run.py` and confirmed that it works. On this computer, the files and logs
show a run in the **main project folder**:

- `kontur-installed.txt` was written at 10:34, so the package install finished. Its
  fingerprint matches `requirements.txt`.
- The server started, and MobileSAM, YOLO11n and YOLOE all loaded by 10:34:35.

**Not confirmed: a fresh install.** The packages and models were already in that folder,
so this run did not have to create the environment or download the models. Yuvraj later
confirmed that he had only tested it there. Missing Git, an interrupted install and
Ctrl+C are not recorded as tested either.

## 5. Second version: any Python version (29 November 2026)

**What happened.** Yuvraj then got this message: "Setting it up needs Python 3.11, but
this is Python 3.14". The check worked as designed, but the design was not good enough:
a new user with another Python would have to install 3.11 first. Yuvraj asked that
`run.py` always create a Python 3.11 environment, whatever version the user has, and
install `requirements.txt` in it.

**What changed:**

1. **Any Python from 3.8 can start `run.py`.** It only runs the setup; Kontur always
   runs with Python 3.11.
2. **It finds a 64-bit Python 3.11:** the one running the script, `py -3.11` or
   `python3.11`. It must be able to create environments.
3. **If there is none, it downloads a private copy.** `run.py` installs uv 0.13.7 in
   its own small environment (`.setup/uv`). uv then downloads Python 3.11 into
   `.setup/python` and creates `.venv311` with pip. It is told to use only its own
   download, and not to change the Windows registry or PATH. `.setup/` is ignored by
   Git.
4. **The packages are installed inside `.venv311`**, and Kontur runs with its Python.
   Activating the environment is not needed.

**Issues found while designing it** (nothing was run):

- **Python's `venv` cannot change the version:** Python 3.14 can only create a 3.14
  environment. So a tool that can download 3.11 was needed.
- **A broken or wrong `.venv311`** (for example, copied, moved, half-made or made with
  another version) stopped the first version. Now it is renamed to
  `.venv311-old-<time>` and a new one is made. The script never deletes it.
- **32-bit Python 3.11 would fail later**, because PyTorch has no version for it. Both
  Python and the environment are now checked for 64-bit.
- **Other Python settings** (`PYTHONPATH`, `PYTHONHOME`) could mix in another version's
  packages. They are removed for every command the script runs, including the server.
  The Windows launcher is also told not to install Python by itself.
- **Testing the download** on a computer that has Python 3.11: setting
  `KONTUR_DOWNLOAD_PYTHON=1` makes the script ignore the installed one when it creates
  the environment.

**`run.py` must never download Kontur** (Yuvraj, 29 Nov). He noticed that, in an empty
folder, `run.py` seemed to clone Kontur. He will share the repository link, not the
`run.py` file, and does not want this.

- **Checked:** neither version of `run.py` contains a clone command or the Kontur link.
  The message was probably pip's "Cloning https://github.com/ultralytics/CLIP.git": CLIP
  is a package in `requirements.txt` that YOLOE uses. His test folder was not found, so
  this is not confirmed.
- **Real problem found:** in an empty folder, `run.py` would create the environment
  (and perhaps download Python), and only then fail because `requirements.txt` is
  missing.
- **Fixed:** `check_project` now looks for `requirements.txt`, `app/server.py` and
  `app/static/index.html`. If one is missing, the script stops with a clear message
  before it creates or downloads anything. A short note now explains the CLIP message.

**Not tested:** the empty-folder check and downloading Python 3.11. Whether uv 0.13.7
accepts these options has not been checked by running it. macOS and Linux are not
tested.

## 6. Fresh install, and the OpenCV version (29 November 2026)

Yuvraj cloned commit `0119971` into a new folder and ran `python run.py`. His output and
a read-only check of the folder show:

- `run.py` used the computer's Python 3.11.9 to create `.venv311`. There is no `.setup`
  folder, so **downloading Python 3.11 was not tested**.
- All packages were installed in `.venv311`, and the saved fingerprint matches that
  copy's `requirements.txt`. "Cloning https://github.com/ultralytics/CLIP.git" was pip
  installing CLIP. This fits the explanation in §5; the earlier message was not seen.
- Kontur started with 0 projects. MobileSAM and YOLO11n were downloaded and loaded.
- **YOLOE loaded too.** At first, its text encoder (572 MB in the download message) was
  still downloading. A later check of the log shows that YOLOE loaded after 428 s,
  including its downloads. **Not checked:** using the app and a second start.

**Issue: a different OpenCV.** The fresh copy had `opencv-python` 5.1.0.95, but the main
project has 5.0.0.93. `requirements.txt` only fixed `opencv-python-headless`. Ultralytics
also needs `opencv-python` (4.7.0 or newer, except 4.13.0.90), so pip chose the newest
one. Both packages use the same `cv2` folder, and the fresh copy used 5.1.0.95. Kontur
uses OpenCV to turn masks into outlines, so results could differ slightly. No error was
seen, and no difference in results was measured.

**Fixed:** `requirements.txt` now also has `opencv-python==5.0.0.93`, the main project's
version. It is on PyPI, also for 64-bit Windows, and Ultralytics 8.4.187 allows it.
Because `requirements.txt` changed, `run.py` will check the packages again on the next
start. **Not tested:** a fresh install with this line. Other packages that
`requirements.txt` does not fix can still differ: a check of selected packages found
small differences in Polars (and its runtime package), `ultralytics-platform` and
`ultralytics-thop`.

## 7. Python blocked on a second laptop (29 November 2026)

**What happened.** Yuvraj tested `run.py` on a second Windows laptop without a usable
Python 3.11. uv was installed and downloaded Python 3.11.18, but Kontur did not start:

- **Run 1:** the downloaded Python stopped with `0xC0E90002`. Windows describes this
  code as "An Application Control policy has blocked this file". The cause is probably
  Smart App Control, but this has not been checked on that laptop.
- **Runs 2 and 3:** uv created `.venv311`, but `run.py`'s check of its Python failed. The
  cause is probably the same, but this is **not confirmed**: `run.py` hid the error and
  wrongly suggested checking the internet connection.

**What changed (only `run.py`; requested by Yuvraj):**

1. **On Windows, `run.py` now downloads the official 64-bit Python 3.11.9** (by the
   Python Software Foundation, from nuget.org) instead of uv's Python. Before unpacking
   it into `.setup/python-3.11.9`, it checks the SHA-512 published by nuget.org. This
   Python then creates `.venv311`. macOS and Linux still use uv. An installed Python 3.11
   is still used first.
2. **The real error is shown.** If Windows reports one of two known codes for a blocked
   program, the message says so. It advises against turning Windows security off. The
   check now waits up to 3 minutes instead of 1.
3. **An environment without pip is made again.** Otherwise, a block while pip is being
   added could leave an environment that fails on every later run.

**Why this Python:** on Yuvraj's computer, the installed Python 3.11.9 has valid Python
Software Foundation signatures on `python.exe`, `python311.dll` and the `python.exe`
used for environments. In nuget.org's file list, these files have exactly the same
sizes. The package also has `venv` and `ensurepip`. **The package was not downloaded, so
its own signatures have not been checked.**

**Limits:** this does not bypass Windows security, which may still block this Python.
Many package files are not signed (for example, all eight NumPy files checked), so
Windows could block them too.

**Checked:** the syntax, and all changes by reading them. **Not tested:** the new
`run.py` has not been run, either here or on the second laptop. The README, the report
and the other documents still describe the download with uv, and some say that it is
not tested. They have not been updated yet. *(Both were done later that day: see §8.)*

## 8. The new version works on the second laptop (29 November 2026)

The new `run.py` was pushed as `f6df469` (only this file; approved by Yuvraj). He then
shared the output of a run on the same laptop, in the existing `kontur` folder:

- **The block is confirmed.** The `.venv311` made by uv could not be used: "[WinError
  4551] An Application Control policy has blocked this file". This makes a block very
  likely as the cause of runs 2 and 3 too, although their own errors were hidden. Which
  Windows setting blocked it (for example, Smart App Control) was not checked.
- **The new messages work:** `run.py` showed this reason, kept the old environment
  under another name and made a new one.
- **The official Python 3.11.9 was downloaded** and passed the SHA-512 check (otherwise
  `run.py` would have stopped). It created `.venv311`, and Windows did not block it.
- **All packages were installed**, with both OpenCV packages at 5.0.0.93.
- **Kontur started with 0 projects, and all three models were downloaded and loaded:**
  MobileSAM in 35.5 s, YOLO11n in 1.7 s and YOLOE in 21.9 s (each shown as "loaded in";
  one run on an AMD Ryzen 3 CPU).

**Not shown in the output:** using the app (including an AI outline or suggestions), a
second start, and a new clone from GitHub. It also does not show how the new `run.py` got
onto the laptop. One laptop does not show that other computers will not block Python or a
package. The PyTorch warning about `torch.jit.load` did not stop YOLOE from loading.

**Updated after this test** (text only): the README, `phase.md`, `tech.md`,
`architecture.md`, and the report (2.1, 8.4 and the software list, in both copies). The
PDF and Word files have not been built again.

---

# Phase 4o — Auto detector, and a different colour for every label (29 November 2026)

*Written 29 Nov; the colour method was tested outside the app, then **Yuvraj tested
both changes in the app** the same day: they work (§4).*

## 1. Initial build

Both were requested by Yuvraj. His screenshot showed *bicycle* and *dragon fruit* in
the same green. He also did not want to switch between models by hand: Kontur should
choose the right one, and use both together when needed.

- **Auto**, a third choice in the Detector list, and now the default. For each label,
  `Detector.route` picks YOLO11n if it knows the name, and YOLOE if not. Only the
  models that are needed run, one after the other, and their results are shown
  together. The two single models work as before.
- **The choice is visible:** the panel says which model looked for which labels. Each
  Auto suggestion has a badge (`11n` or `E`) for the model that found it. The log
  records this too (`used` in `ai_detect`; `detector` in `sug_accept` and
  `sug_reject`).
- **Every label in a project gets its own colour** (`free_colour`): the first free one
  of the 18 in the palette, then new ones.
- **Older projects are fixed when opened** (`fix_colours`). The first label with a
  colour keeps it; later ones with the same colour get a new one. Only Boxes and
  Outlines projects are changed. The effort studies have no type, so their databases
  stay as they are.

## 2. Issues faced

**(a) Why two labels had the same colour.** `add_class` used the *number* of labels to
pick the next colour. Example: add A (red) and B (green), then delete A. One label is
left, so the next one gets colour number 2: green again. With more than 18 labels,
colours were repeated too.

**(b) Labels added at the same moment** could both pick the same free colour.

**(c) A known object could get a new label's name.** If YOLOE looked only for "dragon
fruit", with no decoys, it could call a bicycle "dragon fruit".

**(d) "Ignored: bicycle" for the user's own label.** In a mixed project, YOLOE has
"bicycle" as a decoy, so its ignored list could include it.

**(e) Two labels for one YOLO11n name** ("cup" and "cups"): YOLO11n can only suggest
one of them.

**(f) One model may not be available.**

## 3. How it was solved

**(a)** The new label gets a colour that no label in the project has.

**(b)** The database is locked before the colours are read.

**(c)** When both models run, YOLOE gets **all** of YOLO11n's names as decoys, the
user's known labels too. If it names the object correctly, its box is dropped; YOLO11n
looks for that label. Boxes that pass this check are normal suggestions. As in Phase
4k, a second search looks for new labels alone, and all its boxes are guesses.

**(d)** The ignored list comes from YOLO11n if it worked, and never includes the user's
own labels.

**(e)** The second label goes to YOLOE.

**(f)** The other model's results are still shown. The panel names the missing model,
and the error is logged. If YOLO11n cannot load, its names are unknown, so YOLOE gets
every label. Auto only fails if nothing could run.

**Overlapping boxes from different models are both kept**, so that one model's mistake
cannot hide the other's correct box.

**Tested outside the app:** the colour method was run in a separate script with a
temporary database. The old method gave two labels the same colour, as in (a); the new
one did not. 200 labels got 200 different colours, and 16 labels added at the same time
got 16. A duplicate name was still refused. Repairing four labels, three of them
green, changed only the last two green ones.

**Not measured:** how accurate Auto is with both kinds of label. It can need three
model runs: YOLO11n once and YOLOE twice. After about 18 labels, the new colours are
different, but may look similar. The results in Phase 5 and 5c were measured with a
single chosen model. The single models' detection code was not changed, so those
results should still hold.

## 4. App test (29 November 2026)

Yuvraj tested both changes and confirmed that they work. This is what the log of his
Boxes project ("test", number 11) and its saved label colours showed. *The original log
no longer exists:* the project was permanently deleted on 29 Nov at 13:30, after these
results were read from it.

- **Auto chose a model for each label in all 18 of its runs.** YOLO11n looked for
  *bicycle* and, when they were added later, *person*; YOLOE looked for *dragon fruit*,
  *hand* and *mango*. Each run used both models (three searches), without an error.
- **Results from both models were used:** he accepted one normal YOLO11n suggestion
  (bicycle, 93%) and eight YOLOE guesses, and rejected five YOLOE guesses.
- **Time:** the 18 Auto runs took a median of **0.74 s** (0.60–1.45 s) in the models. This
  is one laptop and a few images, not a proper speed test.
- **Colours:** all five labels have different colours.

**Not in this log:** deleting a label and then adding one (tested outside the app, §3),
repairing an older project, Auto with only known or only new labels, a missing model,
and Accept all with Auto. YOLO11n was also chosen by itself once; YOLOE was not.
**Accuracy was not measured:** there was no ground truth, and accepting a box does not
prove that it is right.

---

# Small UI change — a + button in the class box (29 November 2026)

*Written 29 Nov. **Yuvraj tested it in the app and confirmed that it works.** He did not
list the cases he tested.*

## 1. Initial build

Requested by Yuvraj: the **Find or add a class** box now has a small **+** at its right
end. It adds the typed class and selects it. If the box is empty, **+** puts the cursor
in it. Only `index.html`, `app.css` and `app.js` (in `app/static/`) changed.

## 2. Issues faced

**(a) Enter can pick a class instead of adding one.** If only one class matches the
typed text, Enter picks it. If **+** did the same, typing "pine" would pick
*pineapple*, and "pine" could not be added.

**(b) A double click** could try to add the same class twice and show an error.

## 3. How it was solved

**(a)** **+** only picks a class with exactly the same name (upper and lower case do not
matter). Otherwise, it adds the typed text. **Enter works as before.** The **+** is not
a submit button, so pressing Enter does not use it.

**(b)** While a class is being added, **+** is switched off, and Enter in the box is
ignored too.

**Checked outside the app:** the JavaScript syntax, and how the button looks on a
separate sample page with a copy of the app's styles.

---

# Bug fixes after submission (30 November 2026)

*Written 30 Nov at Yuvraj's request. **Yuvraj tested them the same day and reports that all
tests passed.** The logs found show only some of these tests (section 4).*

*They were made after the project was submitted on 29 Nov, when GitHub was at `e61a0ed`.
They were pushed on 30 Nov at Yuvraj's request. The report describes the version before
them. It was checked against the fixes, and nothing in it had to change. The studies and
saved results did not change.*

## 1. What changed

Fixes in `app/static/app.js`, `app/store.py`, `app/server.py`, `app/export.py` and
`eval/evallib.py`, and clearer text in `app.js` and `app/static/index.html`.

## 2. Issues faced

Found by reading the code. They were not reproduced in the app for this fix.

- **(a) Accept all** used the image open at that moment for each suggestion. If the user
  changed image, the rest could be saved there. Other late answers had similar problems:
  an Undo entry could go to the wrong image's list, and an AI click could start a
  proposal on the new image.
- **(b) Undo** kept its list when the user changed project, but label numbers restart at
  1 in each project. Ctrl+Z could therefore change a label in another project.
- **(c) Reused numbers.** SQLite gives the highest number out again after its row is
  deleted. Undoing that delete could make a label number point to itself, which never
  ends. A new image could also get a deleted image's number and its Undo list.
- **(d) Changing image.** The old picture stayed until the new one had loaded, but new
  labels already went to the new image. If it could not be loaded, this did not stop.
- **(e) Uploads (found while fixing the others).** If the user changed project during an
  upload, the remaining images could go to the new project. The browser used the project
  open at that moment for each batch. The server checked the project before all the
  files had arrived and looked up the open project again for each file.
- **(f) YOLO export.** With `path: .` in `data.yaml`, Ultralytics looks in the folder
  where training was started, not next to `data.yaml`.
- **(g) Notebook 03** opened the study databases normally, which can create temporary
  files next to them.
- **(h) Accepting twice.** Pressing *Accept all* again while it was running could save
  the same suggestion twice.
- **(i) Old text.** The delete message did not mention the Trash page, and the *Accept
  all* help did not say that guesses are skipped.

## 3. How it was solved

- **(a, d)** The browser counts each time an image is opened or closed (`S.visit`) and
  each time a project is left (`S.workspace`). Each action remembers both and checks them
  after waiting (`here`, `stillOn`, `sameProject`). *Accept all* stops when the image
  changes. A change the server has already saved stays on its own image and in that
  image's Undo list. The old picture and any drag on it are removed as soon as another
  image is opened. The arrow keys still work while a picture loads, or if it cannot be
  loaded.
- **(b)** Undo starts empty whenever a project is left. An Undo that is still running
  keeps using the old project's list.
- **(c)** Numbers of deleted labels, images and classes are not used again. Before each
  delete, the store saves the highest numbers in a small table (`last_ids`). The table
  is only made when something is added or deleted, so **opening an old project does not
  add this table.** Numbers deleted before this fix are not known, so one of them could
  still be used again. The browser also never points a label number to itself.
- **(e)** An upload belongs to the project it started in. The browser stops if that
  project is left. Once the files have arrived, the server checks the project again and
  uses the same project for all of them.
- **(f)** `data.yaml` no longer has a `path` line. Ultralytics 8.4.187 then uses the
  folder with `data.yaml` (checked in its code; no training was run). Training and
  validation still use the same images, as report 8.4 says. COCO and the other formats
  did not change.
- **(g)** Notebook 03 opens the databases with `immutable=1`. It stops with a message if
  changes are still waiting in a `-wal` file, because this mode would ignore them.
- **(h)** A suggestion that was already accepted or rejected is skipped.
- **(i)** The texts now match the app. The saved `kvasir_quality.json` still calls the
  old decoy setup "as in the app". That was true for the version tested then, and
  results are not edited by hand.

**Checked without running Kontur, before the app test:** the full code diff and the
syntax. The study databases and logs, and the submitted dataset's database, had the same
fingerprints as before the fixes. The app test then changed that last database
(section 4).

## 4. App test (30 November 2026)

**Yuvraj reports that all tests passed.** The separate test folder that was suggested
does not exist. The only logs found are from the dataset project (project 18, "demo"),
13:14–13:18. They have no AI errors.

| What | What the log shows |
|---|---|
| Undo after adding, moving and deleting a label | works |
| Deleting the newest label, then Undo twice (c) | works: label 13 came back as 14 and was then removed. No number was reused |
| Undo after leaving the project and coming back (b) | Ctrl+Z undid nothing, although a delete on that image had not been undone. The page was not reloaded. Only one project was used |
| Changing image quickly (d) | several images were opened within about a second, but no label was drawn straight afterwards |
| Accept all (a, h) | pressed once, with one suggestion, so neither problem could happen |
| Two projects (b), uploads (e), YOLO export (f) | not in these logs |

The tests that are not in these logs may have been done elsewhere, but no record was
found. **Not done:** a YOLO training run and a run of notebook 03.

**The dataset project was changed during the test, but its labels are the same.** The
bicycle and dog labels were deleted and made again (labels 1 and 2 are now 12 and 15).
All 9 outlines with their classes, and all 6 images, exactly match the export of
29 Nov (compared with a copy of the database). Only label numbers, times, the log, the
new `last_ids` table and when the project was last opened changed. The test did not
change the exported dataset. The study databases and logs still have the same
fingerprints.

---

# Phase 6 — Report and submission

## 1. Initial build

- **25 Nov:** all project docs and `eval/results/` re-read; a report outline
  proposed (10 sections + references) and saved as `report_outline.md`.
- **25 Nov, later:** after Phases 4d–4f, all seven docs updated (README, phase,
  design decisions 11–14, tech, architecture, GUIDE, changes) and the outline
  revised to cover projects, the Kontur look and the export dialog. Shown to
  Yuvraj for approval before any writing.
- **25 Nov, later:** `report/report.md` drafted: title block, sections 1–5
  (introduction, Kontur at a glance, features 3.1–3.9, model choices, tech
  stack) and references [1]–[14] with software licences. About 5,000 words,
  roughly 9–10 pages, over the 8 budgeted for these sections. **Sections 6–10
  and the abstract are on hold** at Yuvraj's request while he settles the
  evaluation. Open items in the draft: three screenshots (marked
  **[FIGURE: …]**), his surname on the title page, one baseline number to check
  against the notebook 03 re-run, and the references to check against each
  paper's own page.
- **27 Nov: code-base cleanup before the evaluation write-up.** An audit (unused
  imports, never-called functions, orphan element ids, unused CSS) found the code
  already tidy. Changed:
  - removed `Store.class_by_name` (never called) and an unused `import time` in
    `eval/evallib.py` (no change to what the notebooks compute);
  - **fixed project numbers being reused**: after deleting every project the next
    new one got number 1 again, so an old `#/p/1` link would open a different
    project. A `next_id` counter in `projects.json` now only goes up (it also
    checks `trash/` and `projects/` for older registries);
  - CSS: merged rules split between the original and the Kontur sections
    (`.brand .mark`, `.dropcard`, `.emptybox`, `#toast`); removed the stage
    outline while dragging (the full-window drop zone replaced it) and the
    pointer cursor on the side drop card, which is no longer clickable;
  - naming: Kontur in `requirements.txt` and the `app.js` header;
    `pandas==3.1.1` and `ipykernel==7.4.0` pinned like the rest;
  - removed the `__pycache__` folders; moved `report_outline.md` to
    `report/outline.md`;
  - docs: phase numbers aligned (changes.md now matches phase.md: 6 = report,
    7 = optional satellite mode); a short Phase 4c entry; the file tree in
    `architecture.md` shows `report/`, the study folders and the weights;
  - **model weights provenance**: a table in `tech.md` (file, size, SHA-256,
    source; "used as downloaded, never retrained", no `runs/` folder exists), a
    line in the README credits, and a paragraph in report §4. Prompted by
    Yuvraj asking why `.pt` files are in the folder if the models are pretrained.
  - Not touched on purpose: the weights stay in the project root (Ultralytics
    looks for them in the folder it runs from; moving them would re-download
    600 MB), `data/trash/` (his practice data), `archive/satellite/`, model and
    evaluation logic.
- **27 Nov, later: the folder reorganised** (Yuvraj: "all the weights in one
  folder, all the docs in one folder"). The root now holds only `README.md`,
  `requirements.txt` and folders:
  - `weights/`: the four weight files, moved unchanged (fingerprints re-checked).
    The day's earlier worry (Ultralytics looks in the folder it runs from) was
    solved in code rather than avoided: `models.py` has `WEIGHTS_DIR` and
    `weight_path()`, and passes Ultralytics the full path, so a missing file
    downloads straight into `weights/`. YOLOE's text encoder needed one more
    step: Ultralytics looks it up by bare name (`mobileclip_blt.ts`) in the
    working folder, and builds it afresh on every `set_classes`. The app now
    builds it once from `weights/` (`MobileCLIPTS(device, weight=...)`) and
    hands it over (`model.model.clip_model`, then
    `get_text_pe(..., cache_clip_model=True)` and `set_classes(names, embeddings)`).
    Same encoder and same embeddings, so the measured results still hold, and a
    class change no longer reloads 600 MB.
  - `docs/`: GUIDE, phase, design, architecture, tech, changes. README links and
    the folder table updated.
  - `eval/studies/`: the two effort-study folders (`data_study`, `data_study2`),
    moved unchanged. Notebook 03's `STUDY` path and the `--data` hints in
    notebooks 01b/03 and `evallib.py` point there.
  - `evallib.py`: SAM now loads through the app's default (`weights/`) instead
    of a root path.
  - Checked without running the app: a read-only script confirmed every weight
    file named in `models.py` is in `weights/`, none is left in the root, all
    four notebooks are valid, both study folders are complete, and doc links
    resolve; all Python and the JS pass syntax checks. **Not yet run by Yuvraj.**

## 2. Issues faced

**(a) The saved effort CSVs are older than the final measurement fixes.**
`effort_per_image*.csv`, `effort_per_class_balanced.csv` and the effort PNGs were
written at 14:29 / 14:56; `evallib.py` (the revisit-gap fix) changed at 14:57. So
the files still hold the pre-fix numbers, e.g. balanced assisted ≈ 19 s per found
object in the CSV against 10.0 s in Phase 5 §4. The report must not quote the CSVs
until notebook 03 is re-run.

**(b) "Balanced" is balanced by images, not by objects.** Required objects per
class still differ between halves (person 8 manual vs 4 assisted; chair 4 vs 6).
A limit to state in the report.

**(c) Phase numbering differs** between this file (6 = geospatial, 7 = report)
and `phase.md` (6 = report, 7 = satellite).

## 3. How it was solved

- (a) Yuvraj re-runs notebook 03 with `RUN = "pilot"` and `RUN = "balanced"`
  before any effort number goes into the report.
  **Done 28 Nov, run by Claude at Yuvraj's request** (notebook code unchanged; study
  databases and logs unchanged, checked by SHA-256). Both runs reproduce the Phase 5 §4
  results table:

  | | Seconds per found object, manual → assisted | Speed-up | Actions, manual → assisted | Found | Outline IoU |
  |---|---|---|---|---|---|
  | Pilot | 24.4 → 6.8 | 3.6× | 41.4 → 0.5 | 77% → 65% | 0.765 → 0.784 |
  | Balanced | 21.3 → 10.0 | 2.1× | 40.4 → 3.9 | 71% → 80% | 0.824 → 0.784 |

  In the old balanced CSV, five assisted images were each 30 s too long (the revisit
  gap), which explains 19.4 s against 10.0 s. The balanced files and the notebook's
  saved outputs are refreshed. The pilot now writes `effort_per_image_pilot.csv`,
  `effort_per_class_pilot.csv` and `effort_pilot.png`; the older `effort_per_image.csv`
  and `effort.png` were not updated by this run and must not be used.

---

- **28 Nov, evening: session handover.** *(Out of date: 4i and 4j were then approved and
  pushed as `1af2ca8`, and notebook 03 was re-run that day.)* Pushed up to `07cfe32`.
  Not yet pushed: Phase 4i
  (project type; two bugs found in testing and fixed), Phase 4j (navigation bar, Trash page;
  untested), eval/05 part E pictures, README and phase.md status. Still to do before the
  deadline (Mon 30 Nov 23:59): test 4i/4j and push; re-run notebook 03 (pilot + balanced);
  report §6–10 + abstract and the general-purpose revisions of §1–5. Training B/C paused
  (optional).
- **29 Nov: outdated documentation fixed** (Yuvraj's request; checked against the code,
  no app code changed):
  - **Dates and status:** README, report and outline now say 30 Nov; phases run or
    tested no longer say "not yet run"; notebook 03's re-run is recorded.
  - **Features:** project types, Edit / Outline / AI box, and the Trash page and its
    API are described. Deleted projects are not "never erased" any more: Delete
    forever and Empty trash erase them. The export API defaults to seven formats,
    not six. `design.md` gains decisions 15–17.
  - **Boxes projects:** accepting a suggestion saves the detector's box; SAM is not
    used.
  - **Best guesses:** up to 3 per new label, from boxes below 15%. *(Wrong for
    projects that mix known and new labels: they could get none. See Phase 4k.)*
  - **Training:** `tech.md` and the report said no training was ever done, and the
    README said our weights were in `training/trained/`. Now: the app uses only the
    models as downloaded; our own training was started, then paused, with no results.
    (The 27 Nov notes above that say "never retrained" were written before that
    training started; they are about the app's models.)
  - **Evidence:** the claim about polyps from 2 clicks on is corrected (Phase 5c §4).
    The README now gives the pilot's lower coverage, the 28% precision of the
    new-domain suggestions and the practice effect, and credits Kvasir-SEG.
  - **Public repository:** the README says `report/` and `archive/` are not in it.
  - **Report:** only outdated facts in §1–5 and the outline were corrected. The
    general-purpose rewrite, §6–10 and the abstract were still to do at this point.
- **29 Nov, later: report §6–10 drafted** (Yuvraj's request), with Figures 4–8, Tables
  1–8 and references [15]–[17]. Numbers come from `eval/results/`, recalculated where
  they were only in notes; the dragon fruit results are from the app's log. Points
  the report says plainly:
  - **The balanced study's speed-up depends on the revisit rule:** 1.1× without it
    (19.4 s), 2.1× with it (10.0 s). It was added after seeing the data, but the log's
    clock supports it (checked 29 Nov). The assisted part lasted 161 s (browser time,
    from switching to assisted mode to the last event). The image times add up to
    159.9 s with the rule, but 309.9 s without it, which is impossible.
  - **Checked in the study logs:** both studies used YOLOE and the class picker. *Accept
    all* accounts for all 22 accepted suggestions in the pilot, and 21 of 24 in the
    balanced study, which started about 20 minutes after the pilot ended.
  - **Best guesses were designed and measured on the same 100 Kvasir images,** so 73%
    recall and 28% precision are not an independent test.
  - **NoC stops at 5 clicks,** and an object that never reaches the target counts as 5.
  - The only participant also developed Kontur; manual came first; every Kvasir image
    has a polyp; YOLOE's training data was not checked for overlap with COCO, so its
    COCO result is not described as zero-shot.
  - **Still to do:** the abstract, the general-purpose rewrite of §1–5, screenshots,
    the surname and a check of the references.
- **29 Nov, later: requirements check** (Yuvraj's request: compare the brief, the rules
  email and the 28 Nov scope email with Kontur, then update the documents). Read from
  the code, not from the docs; **no app code changed**. The result is in `phase.md`,
  "Requirements check".
  - **Every technical requirement has a working solution.** The written justification
    is in the report, which is still in progress.
  - **Bug found (fixed later that day in Phase 4l): some TIFFs stop an upload.** `Store.add_image` saves every
    non-JPEG image as PNG, but PNG cannot store CMYK, 32-bit integer, float or LAB
    images. A small Pillow-only test failed for all four; the app itself was not run.
    From the code: the error is not a `StoreError`, so the server does not reject just
    that file. The request fails and the browser stops uploading. Images saved earlier
    in the same request stay on the server, but may not show until the page is
    reloaded.
  - **The "0 label names" claim (Phase 4g) is out of date.** It counted quoted COCO
    names in the app's code. Comments added later in `models.py` quote four as
    examples ("person", "bicycle", "orange", "cake"). The code does not use them as a
    label list. `app/detector_groups.json`, also in `app/`, contains all 80 names to
    group the optional shortcuts. The documents now say this.
  - **No hosted AI service:** nothing in `app/` calls one. The app loads Google Fonts,
    and Ultralytics downloads missing model files.
  - **Not tested:** a fresh install from GitHub. The README had no steps for getting
    the code or creating the environment; these are added now but not tested.
  - **AI help:** the emails do not say whether AI help with writing is allowed or must
    be declared. Yuvraj needs to check.
  - **Clean-up:** reading the balanced study's database left two temporary SQLite files
    (`annotator.db-shm` and an empty `annotator.db-wal`). Both were removed; the
    databases and logs still match their earlier SHA-256 values.

---

- **29 Nov: GitHub update** (approved by Yuvraj). One commit on top of `1af2ca8` with 23
  files: the app changes of Phases 4k–4m, notebooks 03 and 05 with their new results,
  the README and all six documents. The report stays out of the repository. Next: test
  a fresh install from GitHub.
- **29 Nov, later: more GitHub updates** (each approved by Yuvraj): `7beea17` (first
  `run.py`), `e053744` (`run.py` for any Python from 3.8) and `0119971` (README and
  docs for it).
- **29 Nov, afternoon: the app is final.** Yuvraj confirmed that everything works, asked
  for the docs to be updated and pushed, and decided that the app will not change any
  more. This update adds Phase 4o (Auto and label colours) and the fixed OpenCV
  version. No log or output shows a fresh install of this version, a second start in
  a fresh copy, or downloading Python 3.11. Next: the evaluation in the report.
  (Pushed as `3ad5520`.)
- **29 Nov, later: evaluation written and pushed** (approved by Yuvraj). Report §6–8 are
  written, with failure cases (Phase 5d). This update adds `eval/06_failure_cases.py`,
  its results and the updated docs; the app has not changed. Yuvraj reviewed the causes
  of the 13 wrong labels. The report itself stays out of the repository.
- **29 Nov: session handover.** Still to do, for Yuvraj and the next session:
  - **Report:** rewrite §1–5 for any kind of image,
    write the abstract, and update the notes marked "not tested". Add the surname and
    two screenshots, check the references, and make the final file.
  - **Last install test:** a fresh copy from GitHub with `KONTUR_DOWNLOAD_PYTHON=1`
    (downloading Python 3.11, the fixed OpenCV version and a second start).
  - **Demo video and dataset:** Yuvraj records the video while he labels and exports
    the dataset, and submits that same export. Keep its project until the grade.
  - **Yuvraj checks** whether AI help must be declared, and the image terms of COCO and
    Kvasir-SEG.
- **29 Nov: report §1–5 rewritten** (Yuvraj's go-ahead, after the handover). No app
  change. Sections 6–10 and references [1]–[17] are unchanged, and the section numbers
  are the same. The report is now about 15,200 words (before: about 14,100).
  - **For any kind of image and the final app:** project types, the user's own labels,
    when decoys are used, best guesses, the second search and Auto. The example in 2.3
    now uses *cup*, *keyboard* and *stapler*.
  - **Wrong or too strong statements, corrected after reading the code and §6–8:**
    - 1.1 said "about 40 clicks". The study measured about 40 *actions* for each
      object found, including key presses.
    - 3.2 said that the AI was the only difference between the modes. In the studies,
      the images and the order also differed.
    - 3.6 said that an open AI outline is yellow. Its moving edge is **white**, with a
      light fill in the label's colour; suggestions are yellow.
    - Duplicate warnings and hidden suggestions compare **bounding boxes**. A click on
      the next object, or drawing a box, saves the open proposal. If SAM gives no outline for an accepted
      suggestion, its box is saved, even in an Outlines project. Unsaved shapes and
      proposals are lost when the browser is closed. The log does not record everything.
    - SAM ViT-H/L and Grounding DINO were called "too slow", but were never timed. The
      report now says that we expected this. Models competing for the CPU is now called
      a likely cause, as in 8.3.
  - **Checked by reading and searching the text:** every reference is cited, and every
    section link in §1–5 has a heading. The check scripts for the result numbers were
    **not** run, because the session's permissions blocked that command. Yuvraj has not
    reviewed the new text yet.
  - **Found, not changed:** `docs/GUIDE.md` and `docs/design.md` (decision 13) also say
    or suggest that every AI proposal is yellow.
  - **Still to do:** the other report, test, video and checking tasks in the handover
    list above. (The report tasks done since then are in the next entry.)
- **29 Nov: abstract, references, and Word and PDF drafts** (Yuvraj asked for the report
  to be finished). No app change.
  - **Abstract written** (about 300 words). Its main numbers were compared with the text
    of §6–8. It also gives the weaker results, such as 1.1× without the timing rule.
    The conclusion (10.1) now gives that 1.1× and the additional wrong labels too.
  - **Draft notes removed,** and the author's surname added. The report now says in
    normal text that downloading Python 3.11 is not tested.
  - **References [1]–[17] were looked up online,** and no entry had to be changed. Most
    were compared with official pages or publication databases. The last details (the
    venues of [2], [11] and [15], and all of [13] and [14]) come from search results.
    For [7], the author list is the one published at ECCV 2014; a later arXiv version
    has ten authors. Yuvraj has not checked the references himself yet.
  - **Word and PDF drafts** (33 pages) are made from `report.md` by two small scripts in
    `report/` (local only), using Microsoft Word. Figures 1 and 2 are marked as missing
    until Yuvraj adds the screenshots.
  - **Layout checked on images of all 33 pages,** before the small change to 10.1. Fixed:
    contents on two pages, then a blank page after them; small headings separated from
    their lists; and one line outside its box in Figure 3.
  - **Not done:** the check scripts for the result numbers (blocked earlier by the
    session's permissions), Yuvraj's review, and the final file. The page limit, the file
    format, the rules on AI help and the image terms are still to be checked.
- **29 Nov: report shortened to 23 pages** (Yuvraj's limit: 18–24 pages). No app change.
  - **About 15,500 → 10,300 words, 33 → 23 pages.** This includes the contents,
    references and space for both missing screenshots. The main text is still 11 pt, and
    the margins are the same. The 33-page text is kept in
    `report/report_long_33_pages.md` (local only).
  - **Kept:** Tables 1–12 and Figures 4–11 with their captions (copied by a script and
    compared), all 17 references, and the main limits.
  - **Shortened or removed:** repeated explanations, interface details (such as exact
    overlap limits and how matching names are found), technology details and some
    alternatives. Sections 1 and 5 have fewer subsections. Table 13 has nine problems
    instead of 19. The contents list only main sections, and the line charts are smaller.
  - **Checked:** section links and citations; no number is new compared with the long
    version (only "36% to 84%" is now written "36–84%"). All 23 pages were viewed. The
    values in Figure 6 were recalculated from `effort_per_image_balanced.csv` and match.
  - **Fixed while doing this:** the first copying script repeated large parts of the
    report. It now copies one table at a time and stops if a block is repeated.
  - **Not done:** Yuvraj's review, the two screenshots, the check scripts and the final
    file.
- **29 Nov: axis titles added to the bar chart's code** (Yuvraj's request). No app change.
  - **Problem:** the bar chart (Figure 6) had no axis titles. Figures 4, 5 and 7 already
    have short ones.
  - **Changed:** only the chart cell of `eval/03_effort_study.ipynb`. It adds axis titles,
    says whether lower or higher is better, shows the value on each bar, uses a darker
    yellow and puts manual first. The calculations did not change. Editing the cell
    cleared its old saved picture.
  - **Why in the notebook** (Yuvraj's idea): it makes this chart, so anyone who reruns it
    gets the same one. Claude had first written a separate script for all four charts.
    The session's permissions blocked its first run, so it never ran, and it was deleted.
  - **Notebooks 02 and 05 were not changed.** Rerunning them runs the AI models again and
    replaces saved results. The measured times would change, so the report might have to
    change too.
  - **Run by Yuvraj** (29 Nov, 16:12, `RUN = "balanced"`): no errors. The new chart was
    viewed: all axis titles are readable and nothing is cut off. Its values match the
    report: 21.3 / 10.0 s, 40.4 / 3.9 actions and IoU 0.82 / 0.78 (manual / assisted).
    Both balanced result tables and the study data have no differences from Git, and there
    are no leftover database files.
  - **Report built again** (by Claude, at Yuvraj's request) as `Kontur_report_DRAFT_2`
    (Word and PDF): still 23 pages, with the new chart on page 12. All pages were viewed,
    and nothing is cut off. A new name was used because a background copy of Word, started
    at 16:15 by a script (probably Yuvraj's own run of the build), had
    `Kontur_report_DRAFT.docx` open and seemed stuck. That Word file has the new chart,
    but `Kontur_report_DRAFT.pdf` still has the old one. Claude did not close that copy of
    Word or change either file. The cause is unknown. The two screenshots are still
    missing.
  - **Not done:** the pilot's chart, which the report does not use, stays old until the
    notebook is run with `RUN = "pilot"`.
- **29 Nov: Yuvraj's two screenshots added** (Figures 1 and 2). No app change.
  - **Captions changed to match the pictures.** Figure 1 shows the top of the Projects
    page, without project cards. Figure 2 shows four "person" boxes after their
    suggestions were accepted, so there are no yellow suggestions. The text in 2.1 now
    says that the project list is below the introduction.
  - **Photo credit:** the bus photo in Figure 2 is the sample image that comes with
    Ultralytics (it was compared with the copy in the installed package). The caption
    says so.
  - **Pictures:** not edited. The second was converted from WebP to PNG. Both now use the
    full text width (16.5 cm instead of 14 cm).
  - **Report built again** (by Claude) as `Kontur_report_DRAFT_2`: no missing pictures,
    still 23 pages. All pages were viewed, and nothing is cut off.
  - **Yuvraj said that the report looks good** (29 Nov).
  - **Still to do:** the result-number check scripts, and the checks of
    the rules on AI help, the image terms and the file format.
- **29 Nov: result numbers checked** (run by Claude, with Yuvraj's OK; read-only). The
  report did not need any changes.
  - **All 45 table rows checked match** the saved results (28 + 17). The 3.6× speed-up in
    the pilot, the 2.1× and 1.9× in the balanced study, and the 90% fewer actions match
    too.
  - **12 sentences checked:** 10 were found exactly. The other two have the same numbers
    but different wording in the shorter report. They are the YOLOE scores ("36–84%") and
    the objects missed in manual mode (seven of 30 and six of 21). The missed objects were
    also added up from `failure_cases.json`.
  - **Also fine:** all 10 pictures exist, all references are cited, and the tables and
    figures are in order. The three COCO image sets do not overlap. Both study databases
    and logs match their earlier fingerprints. No API route is missing from the docs. The
    warnings about `0.78`, `0.85` and API routes in the docs are known false alarms.
  - **Limit:** the scripts do not check every number in the text.
  - **Still to do:** check the rules on AI help, the image terms and the file format, do
    the last install test (if there is time), and make the final file.
- **29 Nov, 17:09: final report made** (by Claude, at Yuvraj's request):
  `report/Kontur_report.pdf`, with a Word copy (both local only, not in Git).
  - **Checked:** 23 pages, main text 11 pt, Figures 1–11, Tables 1–13 and references
    [1]–[17]. No pictures are missing and there are no leftover notes. Its text and all
    its pages (compared as images) are the same as in `Kontur_report_DRAFT_2`, the draft
    Yuvraj approved. All pages were viewed again.
  - **Not tested:** downloading Python 3.11; the report says so. If the install test is
    done before submitting, the report can be updated and built again.
  - **Yuvraj still has to check** the rules on AI help (the report has no general
    statement about it), the file format and the image terms.
  - **No Docker:** Yuvraj considered it, then decided to keep `run.py`. No Docker files
    were saved.
- **29 Nov: Markdown copy of the report, `docs/report.md`** (made and pushed at Yuvraj's
  request). It has the same text as the final PDF, except the student line. The
  personal details there are shortened to the first name, because this folder is public.
  Title lines and captions are laid out for Markdown, and it has no contents list. The two
  screenshots were copied to `docs/figures/`. The PDF and the private source in `report/`
  did not change. The README and `architecture.md` now list it. **Still to check:** the
  terms of the bus photo in Figure 2 (it shows people's faces and is new on GitHub), and
  the COCO and Kvasir-SEG image terms.
- **29 Nov: correction, the balanced study without the revisit rule** (Yuvraj's
  request). No app, study data or result file changed. This corrects the entries above
  about the re-run of notebook 03 (28 Nov), report §6–10 and the abstract (both 29 Nov).
  Their text is kept as it was.

  | Assisted half, without the rule | Before (wrong) | Correct |
  |---|---|---|
  | Sum of the image times | 309.9 s | **279.9 s** |
  | Time per found object | 19.4 s | **17.5 s** |
  | Speed-up | 1.1× | **1.2×** (1.217) |
  | Images with 30 s too much | five | **four** (ids 16–19) |

  - **Cause:** the balanced study's log starts with two `image_leave` events for image 20
    from the pilot's browser session (`4lrvfoei`). Without the rule, the gap between them
    and the first real visit to image 20 adds 30 s. This is not a revisit.
  - **Unchanged:** with the rule, the sum is still 159.9 s, with 10.0 s per found object
    and a speed-up of **2.1×**. The log still supports the rule, because 279.9 s is more
    than the 161 s that passed. The manual half does not change.
  - **Where:** the abstract and sections 7.3, 8.4 and 10.1 in `report/report.md` and
    `docs/report.md`, and the README. Section 7.3 also says that the two events are left
    out. If only the rule is removed from the code, the sum is still 309.9 s.
  - **Checked:** the numbers were calculated again from the log by a separate read-only
    script. The existing check scripts do not cover them.
  - **Not done:** the PDF and Word files still have the wrong numbers.

- **29 Nov, evening: report corrected, new Figure 3, and the PDF built again** (Yuvraj's
  request, for commit `ba055fe`). No app code, study data, saved results or notebook
  code changed.
  - **Report (both copies):** 19 text replacements and the additions below. The GitHub
    link is on page 1.
    - **Two findings from the saved study logs:** without the revisit rule, the pilot is
      **2.9×** faster (8.4 s per found object), not 3.6×. **AI outline was not used in
      either study.** The assisted labels were accepted suggestions and, in the balanced
      study, some objects drawn by hand. The main result (2.1×, and 1.2× without the
      rule) did not change.
    - **How the app works:** 2.2 now explains how the AI fits in, and when unsaved work
      is lost. 3.4 and 3.6 say when suggestions on the image react to the mouse: only
      with the AI tool selected. The panel's buttons work with any tool. 5.2 says which
      requests are not checked by project number.
    - **Limits and rules:** labels are matched by name, outline points cannot be added
      or deleted, and the YOLO exports use the same images for training and validation.
      7.6 now gives the rule for Table 9, which matches `eval/06_failure_cases.py`.
    - **Captions and software:** the captions of Figures 1 and 2 explain "nothing is
      saved until you accept it" and "0 found". The software list has eight more
      libraries. Their licences come from the installed packages.
  - **Figure 3** is now a picture (`figure3_architecture.png`, the same file in both
    figures folders) instead of a text diagram. It shows the AI tool and suggestion
    paths, the difference between Boxes and Outlines projects, and export. Every arrow
    was checked against the code. Its text is 9.2 pt in the PDF.
  - **Other files:** the README, GUIDE, `architecture.md` and `tech.md` now match the
    report. The README also says that the AGPL licence does not cover the third-party
    images. In notebook 02, one sentence no longer calls the YOLOE test zero-shot. The
    notebook was not run; its code, outputs and execution counts are unchanged.
  - **Mistake while editing:** the first build did not have the new "How the AI fits in"
    text. An earlier change had moved a line break, so the editing script did not find
    where to add it and did not stop. This was seen when the pages were viewed. The text
    was added to both copies, and every replacement and addition was checked again.
  - **Layout:** the next build had a page that was 36% empty. The list that starts with
    "AI labels mostly failed" was moved before Figure 11 in both copies. One layout
    rebuild was needed. Apart from the last page, the emptiest page is now 32% empty
    (page 8).
  - **PDF and Word files replaced under the same name** (`Kontur_report`, local only):
    **24 pages**. The old PDF's wrong numbers without the rule (1.1×, 310 s, 19.4 s and
    five images) and its old text about downloading Python are corrected. A backup of
    both old files is kept outside the project until Yuvraj approves the new report.
  - **Checked:** all 24 pages were viewed, and no pictures are missing. All the text of
    `report.md` is in the PDF, the old mistakes are not, and the contents list matches.
    Figures 1–11, Tables 1–13, references [1]–[17] and the section links are fine. Only
    the student line differs between the two report copies (apart from Markdown layout).
    The final PDF was checked again after the replacement: its page images are the same
    as in the version that was viewed.
  - **Check scripts:** all 45 table rows match. The only warnings are the known false
    alarms (`0.78`, `0.85`, two reworded sentences, and API routes "in docs, not in
    code"). The study databases and logs still match their earlier fingerprints.
  - **Drafts:** all four draft files (Word and PDF of `Kontur_report_DRAFT` and
    `Kontur_report_DRAFT_2`) are in the Recycle Bin, and so are the two temporary
    `Kontur_report_new` files. `Kontur_report_DRAFT.docx` was in use at first. Yuvraj
    agreed to end the hidden copy of Word, process 114712. Its ID, name and start time
    were checked again, and only that process was ended. The draft could then be moved.
    Word's small lock file for it (`~$ntur_report_DRAFT.docx`) is still there.
  - **Yuvraj reviewed and approved this version** (29 Nov).
  - **Not done:** submitting the report. Some details are still to be added, so it is
    not ready to submit.
- **29 Nov, later that evening: public links added to the report, and the PDF built
  again** (Yuvraj's request; done by Claude). No app code, study data or saved results
  changed.
  - **Page 1** links to the code and the annotated dataset (Google Drive). It also says
    that there is no model of our own and that section 4 has the model links.
  - **Section 4** links to exact public copies of the pretrained models. All four files
    in `weights/` have the same SHA-256 as in Ultralytics' v8.4.0 release. The files for
    MobileSAM, YOLO11n and YOLOE-11s are also the same as those on Hugging Face. No exact
    copy of YOLOE's text encoder was found there. These checks used published file
    details; no model was downloaded.
  - **Correction:** the text encoder's fingerprint was missing. It is now in `tech.md`,
    and the report no longer says that none was recorded.
  - **Clickable links:** the local build script now makes web addresses clickable.
  - **PDF and Word files replaced under the same name** (`Kontur_report`, local only),
    still **24 pages**. All seven links work. Six pages changed (1, 2, 7, 8, 23 and 24),
    and each was viewed. The other pages are the same as before. The text, figure,
    table, reference and contents checks found no problems. The old files are backed up
    outside the project.
  - **Dataset check:** the Google Drive folder opens without signing in. Its COCO file
    is the same as in the export that was checked: 6 images, 9 outlines and 8 classes.
    The COCO, YOLO, mask and CSV labels match. **Two labels have problems:** one
    *potted plant* outline covers only the pot, and the other is cut flowers in a vase.
    The project's log shows no edits to the saved AI outlines, and AI outline was not
    used. The video was not watched.
  - **Not done:** Yuvraj has not reviewed the new PDF, and nothing has been submitted.
- **30 Nov: key results (KPIs) added to the start of report section 6** (Yuvraj's
  request, after the submission). No app code, study data or saved results changed.
  - **Six results:** mAP, mean IoU, time saved, actions saved, objects found and a
    failure case (small objects). Weaker results are shown with them: 1.2× without the
    timing rule, lower outline IoU, more wrong labels, and only 28% of the polyp boxes
    shown being right. The text says that these are measured results, not targets, and
    gives the main limits of the study. It also explains that AP means mAP@[0.5:0.95].
  - **Checked:** the numbers were compared with the saved results, except 1.2×, which
    comes from section 7.3. Both report texts have the same KPI block. In the new Word
    file, all other text and all pictures are the same as in the version with the new
    layout. The new PDF still has 24 pages and the same links, and the page numbers in
    its contents list are right.
  - **Local only:** the new PDF and Word files have a new name. The earlier files and
    the earlier text are kept. Yuvraj has not reviewed the new version yet.

---

# Phase 7 — Satellite mode back in (optional, not started)

The archived satellite labeller (`archive/satellite/`) may return as a second
image type only if time allows after the report. Nothing built.
