# Architecture

How the pieces fit: components, data flow, file layout, interfaces. For *why*, see
`design.md`; for the tools, see `tech.md`.

> **State, 30 Nov 2026.** Bugs were fixed after the submission (`changes.md`, "Bug
> fixes after submission"). On 29 Nov, the app (Phases 1–4o) was **built, run and working**
> (confirmed by Yuvraj; the start script's untested parts are listed below).
> Evaluation notebooks 01, 01b, 02, 03 and 05 have been run. Notebook 04 and our
> own training (Phase 5b) are optional and have no results yet. Everything from
> Phase 4c on was added after the effort studies. The October satellite labeller
> is archived intact in `archive/satellite/` (local only, not in the public
> repository).

## Overview

```
 Browser (app/static)                          Python (app/, FastAPI)
 ┌──────────────────────────────┐  HTTP/JSON  ┌──────────────────────────────┐
 │ app.js                       │ ──────────▶ │ server.py   routes           │
 │  canvas: image + shapes      │ ◀────────── │ store.py    SQLite + files   │
 │  tools: box/outline/edit/AI  │             │ export.py   seven formats    │
 │  zoom/pan view transform     │             │ events.py   JSONL log        │
 │  undo stack (per image)      │             │ models.py   SAM + YOLO(E)    │
 │  event queue → /api/events   │             └──────────────────────────────┘
 └──────────────────────────────┘                  │
                                                   ▼
                                    data/projects/<id>/:
                                    annotator.db, images/, logs/events.jsonl
```

## Components

| Component | File | Responsibility | State |
|---|---|---|---|
| Start script | `run.py` | One command, started with any Python from 3.8. First checks that it is in the complete Kontur folder; it never downloads Kontur itself. Finds a 64-bit Python 3.11, or downloads a private one: on Windows the official 3.11.9 package into `.setup/python-3.11.9` (SHA-512 checked), elsewhere with uv into `.setup/python` (uv is kept in `.setup/uv`). With it, creates `.venv311`, installs `requirements.txt` there, then starts the server with that environment's Python and passes on any options. Renames an environment that does not work or has no pip, and says why; never deletes it. Saves the fingerprint of the installed `requirements.txt` in `.venv311/kontur-installed.txt`, only after a complete install | works on two Windows computers, with an installed and with a downloaded Python 3.11: all three models load; uv on macOS and Linux not tested |
| Server | `app/server.py` | Routes; `--data`, `--port`, `--sam`; background model warm-up; opens one project at a time; `X-Project` guard | built |
| Projects | `app/projects.py` | Registry `<data>/projects.json`, with each project's type (boxes / outlines; older ones "mixed"); create, rename, delete (move to `trash/`); list, restore and permanently delete trashed projects; card summaries; a pre-projects data folder registered as project "." | built |
| Store | `app/store.py` | Classes, images, annotations in SQLite; image files; geometry validation and clamping; EXIF rotation applied on upload; images PNG cannot hold are converted (`png_ready`, `to_grey`); class rename | built |
| Export | `app/export.py` | One zip with the chosen formats: COCO JSON, YOLO detection dataset, YOLO segmentation dataset, Pascal VOC XML, PNG masks, CSV, preview JPEGs with labels drawn; optional photos; optional only-labelled | built, verified |
| Event log | `app/events.py` | Append-only JSONL, one event per line | built |
| UI | `app/static/index.html`, `app.css`, `app.js` | Navigation bar; home page (`#/`) with project cards and the new-project dialog (name and type); Trash page (`#/trash`); workspace (`#/p/<id>`): canvas, the tools of the project's type, panels, upload, undo, logging, class picker, suggestions panel, export dialog, folder upload (picker + recursive drop, batches of 12) | built |
| Models | `app/models.py` | `ClickSegmenter`: MobileSAM, one cached image embedding, click/box → mask → polygon. `Detector`: YOLO11n (its names, read from its model file, matched to the user's labels) or YOLOE-11s (the user's labels as text prompts, with automatic decoys and best guesses). All warm up in the background at start; all model work takes turns through one lock (`INFERENCE_LOCK`). | built, measured |
| Picker groups | `app/detector_groups.json`, built by `app/make_detector_groups.py` | COCO's official groups for the optional picker shortcuts: a data file with COCO's 80 names. It only groups the shortcuts; without it, they would be listed under "Other" | built |
| Evaluation | `eval/evallib.py` + `01_build_eval_set`, `01b` (class-balanced study set), `02_model_quality`, `03_effort_study`, `05_new_domain_kvasir` notebooks | COCO val2017 subsets; simulated-click SAM evaluation, COCO mAP and P/R for both detectors, YOLO→SAM outline IoU; effort analysis from a study data folder's database and log; the same AI on medical images (05) | built, run |
| Own training (optional) | `training/train_yolo11n_coco.ipynb` + `eval/04_scratch_vs_pretrained.ipynb` | Train YOLO11n from scratch (B) and fine-tuned (C), then compare both with the pretrained one (A). The app does not use B or C | written; training paused, no results |

## Projects

```
<data>/projects.json         registry: projects [{id, name, folder, kind, created_at,
                             last_opened}], open, next_id (numbers are not given to
                             new projects twice)
<data>/projects/<id>/        one project: annotator.db, images/, logs/events.jsonl
<data>/trash/<id>-<time>/    a deleted project, kept until it is restored or deleted
                             forever: project/ (the pre-projects project: its
                             annotator.db, images/ and events log) and trashed.json
                             (name, type, dates; missing in older trash)
<data>/logs/server.jsonl     project and Trash events, and model loading while no
                             project is open
```

A data folder from before projects (`annotator.db` directly in `<data>`) is
registered as a project with folder `.`, so old data keeps its layout. The two
effort-study folders (`eval/studies/data_study`, `data_study2`) have that same
layout and open the same way with `--data`.

**Project type (`kind`).** `boxes` shows Edit, Box and AI box; `outlines` shows
Edit, Outline and AI outline. Projects without a type (older ones and the study
folders) are `mixed` and show Edit, Box, Outline and AI outline.

**One project is open at a time.** `POST /api/projects/{id}/open` swaps the
server's `store` and `log` to that folder; the models stay loaded. While none is
open, project routes answer 409. While a project is open, the browser's calls carry
`X-Project`, except event-log uploads, image display and export downloads. A
middleware refuses calls naming a project that is no longer open, because image
ids restart at 1 in each project. Image uploads are checked again once the files have
arrived, and all of them are saved in that same project.

**Late answers.** An action in the browser remembers where it started (`here()`). After
waiting for the server, it checks whether that image (`stillOn`) or project
(`sameProject`) is still open. Undo lists are cleared when a project is left.

**Navigation.** `#/` = home page, `#/trash` = Trash page, `#/p/<id>` = workspace.
New project: name and type → class picker (opens because there are no classes) →
file chooser → labelling.

## Data model

| Table | Fields |
|---|---|
| `classes` | id, name (unique), colour (each class gets one that no other class in the project has) |
| `images` | id, file (stored name), name (upload name), width, height, added_at |
| `annotations` | id, image_id, class_id, kind (`box` / `polygon`), points (JSON, image pixels), source (`manual` / `sam` / `yolo` / `yolo+sam`), created_at, updated_at |
| `last_ids` | name (table), id: the highest number saved before a delete, so that numbers are not used again. Made when something is first added or deleted, not when a project is opened |

**Geometry.** Everything is in image pixels: floats, with the origin at the top-left
corner of the top-left pixel. A box is two corners `[[x1, y1], [x2, y2]]`; a polygon
is its vertices, unclosed. The store clamps points to the image and rejects shapes
under one pixel.

## The one coordinate mapping

The canvas draws the image at scale `V.s`, shifted by `(V.tx, V.ty)` CSS pixels.
`toImage(clientX, clientY)` in `app.js` is the only screen-to-image conversion, and
every tool calls it:

    image_x = (clientX − canvas.left − V.tx) / V.s

The canvas has no border or padding, so its bounding rectangle is exactly its
drawing area. The October tool had a 1px border offset from exactly this. Device
pixel ratio is applied only when drawing, never in the mapping.

## API

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | The UI. Adds each file's last-changed time to the addresses of `app.css` and `app.js` (`?v=...`), so the browser loads the new file after an update |
| GET / POST | `/api/projects` | List projects with card summaries and the open one; create one `{name, kind}` (`kind`: `boxes` or `outlines`) |
| PUT / DELETE | `/api/projects/{id}` | Rename; delete (moves the folder to `trash/`) |
| POST | `/api/projects/{id}/open`, `/api/projects/close` | Open a project (returns its state); close it (home page) |
| GET / DELETE | `/api/trash` | List trashed projects; delete **all** of them for good |
| POST | `/api/trash/{name}/restore` | Move a trashed project back to Projects |
| DELETE | `/api/trash/{name}` | Delete one trashed project for good. `{name}` must be an existing `<id>-<YYYYmmdd>-<HHMMSS>` trash folder |
| GET | `/api/projects/{id}/thumb/{image_id}` | One of the project's photos, for the mosaic on its card |
| GET | `/api/state` | The open project, its classes and images, with annotation counts |
| POST / DELETE / PUT | `/api/classes`, `/api/classes/{id}` | Add a class; delete an unused class; rename |
| GET | `/api/classes/coverage` | Per class: YOLO11n's own name for it (or none); YOLOE always |
| GET | `/api/ai/catalogue` | Optional picker shortcuts: the names YOLO11n was trained on, read from its weights at run time and grouped by `detector_groups.json` (no label list in the code) |
| POST | `/api/images` | Upload one or more images (multipart `files`) → `added` and `rejected`. A file that cannot be read, converted or saved is rejected, and the rest continue |
| GET / DELETE | `/api/images/{id}/file`, `/api/images/{id}` | Image file; delete an image with its labels |
| GET | `/api/images/{id}/annotations` | Annotations of one image |
| POST / PUT / DELETE | `/api/annotations`, `/api/annotations/{id}` | Create; change class or points; delete |
| GET | `/api/ai/status` | Model name, device, last encode time |
| POST | `/api/ai/prepare` | Embed an image ahead of the first click |
| POST | `/api/ai/segment` | Clicks (+ labels) and/or a box → `{polygon, score, area, decode_ms, encode_ms}`; HTTP 503 if the model is unavailable |
| GET | `/api/ai/detectors` | The two detectors and Auto: label, weights, open-vocabulary or not, state, load time |
| POST | `/api/ai/detect` | `{image_id, model: yolo11n \| yoloe \| auto, conf}` → suggestions `{box, score, class_id, class_name}` (plus `matched_as` or `guess: true` where they apply), ms, number of searches, unsupported classes, ignored objects. Auto adds `detector` to each suggestion, `used` (which model looked for which labels) and `failed` (models that could not run) |
| POST | `/api/events` | A batch of interaction events |
| GET | `/api/export/formats` | The export formats the dialog offers |
| GET | `/api/export?formats=coco,yolo_det&images=1&only_labelled=0` | The export zip with just those formats; no `formats` = all seven |

## Interaction log

Each project's `logs/events.jsonl`, one object per line. Each line carries:

- `ts`: server time, seconds
- `t`: browser time, milliseconds
- `session`, `mode` (manual / assisted), `image`
- `event`, plus that event's fields

Events:

- `session_start`, `image_open`, `image_leave` (with `ms_open`)
- `click`: every mouse press on the canvas, with button, tool and image x/y
- `key`, `tool`, `class_pick`, `mode`
- `ann_create`: kind, class, number of points, source, ms since the image opened
- `ann_update` (move / reshape / reclass), `ann_delete`, `undo`, `draft_cancel`
- AI (Phase 3): `ai_ready`, `ai_click` (label 1/0), `ai_box`, `ai_result`,
  `ai_accept`, `ai_discard`
- Suggestions (Phase 4): `sug_run`, `sug_accept`, `sug_reject`,
  `sug_accept_all`, `sug_conf`, `sug_auto`, `sug_guesses`, `det_change`
  (`sug_accept` and `sug_reject` say whether it was a guess and, with Auto, which
  `detector` found it)
- Server events: `upload`, `delete_image`, `export`, `ai_load`, `ai_prepare`,
  `ai_segment`, `ai_detect`, `ai_error`, `project_open`
- Server events in `<data>/logs/server.jsonl`: `project_create`, `project_delete`,
  `project_restore`, `project_purge`, `trash_empty`

## Suggestion flow

1. An image opens in assisted mode (or S is pressed) → `/api/ai/detect` with the
   selected detector at confidence 0.15. **Auto** (`Detector.route`, `_detect_auto`)
   first splits the labels: YOLO11n gets those it knows, YOLOE gets the rest (and a
   second label for the same YOLO11n name). Only the models that are needed run, one
   after the other. If both run, all of YOLO11n's names are decoys for YOLOE, the
   user's known labels too, and "ignored" comes from YOLO11n if it worked. If one
   model fails, the other's results are still returned.
2. With YOLOE, the server adds decoy names only if at least one label is a name
   YOLO11n knows. For each label YOLO11n does not know, it also returns up to 3 of
   its best boxes, marked `guess`:
   - **only new labels:** one search; guesses are boxes below 0.15;
   - **new labels together with other names** (known labels or decoys): a second
     search for the new labels alone. All its boxes are guesses, whatever their
     score, except repeats (same label, IoU > 0.5) of a first-search suggestion.

   Each label list has its own Ultralytics predictor, because changing the names
   makes Ultralytics build a new one, which is slow. `Detector` keeps the two used
   most recently. The text encoder is attached only while names are embedded, so
   the predictors do not copy it. `searches` (1 or 2) is returned and logged with
   `ai_detect`; `ms` is the total of both searches.
3. The browser shows suggestions above the slider's confidence, and guesses
   wherever the slider is (unless "Best guesses" is off). It hides any that an
   existing same-class annotation already covers (IoU > 0.7). **Accept all** skips
   guesses.
4. Accepting one in a **boxes** project saves the detector's box
   (`source = yolo`). Otherwise its box goes to `/api/ai/segment` → a polygon,
   saved with `source = yolo+sam` (or the box, with `source = yolo`, if SAM
   returns no outline or is unavailable).

## Click-to-segment flow

1. The image opens in assisted mode → `/api/ai/prepare` → the SAM image encoder
   runs once, and the embedding is cached until another image is prepared.
2. A click or box → `/api/ai/segment` with **all** prompts for this object so far
   → only the prompt decoder runs.
3. The mask becomes the largest piece's outline, simplified to about 1 px → shown
   as a dashed proposal.
4. Enter, or a click on the next object → `POST /api/annotations` with
   `source = sam` and `kind = polygon`; in a **boxes** project, `kind = box` with
   the outline's tightest box. From then on it is an ordinary, editable annotation.

## File layout

```
AI annotator/                 (the app is called Kontur)
├── app/
│   ├── server.py  projects.py  store.py  export.py  events.py  models.py
│   ├── detector_groups.json  make_detector_groups.py   (groups for the picker shortcuts)
│   └── static/  index.html  app.css  app.js
├── weights/                  mobile_sam.pt, yolo11n.pt, yoloe-11s-seg.pt, mobileclip_blt.ts (pretrained, as downloaded; not in git)
├── eval/                     evallib.py + notebooks 01, 01b, 02, 03, 04 (A vs B vs C; not run yet), 05 (new domain); script 06 (failure cases, from saved results)
│   ├── data/                 downloaded annotations and images (not in git)
│   ├── results/              tables and charts the notebooks write (05: kvasir/; 06: failures/; 04 will add scratch_vs_pretrained/)
│   └── studies/              data_study/ (pilot), data_study2/ (balanced): read by notebook 03; never delete
├── training/                 train_yolo11n_coco.ipynb (B from scratch, C fine-tuned, 80 classes; GPU; how to run: README);
│                             data/ (COCO, not in git); trained/ (our weights) and results/ (evidence)
│                             are empty until a run finishes
├── docs/                     GUIDE, phase, design, architecture, tech, changes, report (+ figures/)
├── report/                   the report's Word and PDF files and their source (local only, not in git)
├── data/                     created at run time: projects.json, projects/<id>/, trash/ (not in git)
├── archive/satellite/        October satellite labeller, with its own README (local only, not in git)
├── .venv311/                 Python 3.11 environment, created by run.py (not in git)
├── .setup/                   Python 3.11 (and uv on macOS/Linux), only if run.py had to download it (not in git)
├── run.py                    sets up and starts Kontur with one command
└── README.md  requirements.txt  LICENSE
```
