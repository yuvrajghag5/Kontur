# Technology Choices

Every choice has a reason. The brief requires each to be justified in the report:
what problem it solves for the user, and why this model or approach. So the reason
is written down next to the choice.

> **Status, 29 Nov 2026.** Every choice below is in use in the built, working
> app or in the evaluation. Our own training (Phase 5b) is optional and paused;
> the app does not use it.

## Summary

| Layer | Choice | Phase | State |
|---|---|---|---|
| Language | Python 3.11 (`.venv311`) | all | in code |
| Start | `run.py`, using only Python's own library; if Python 3.11 is missing, it downloads the official 3.11.9 package (Windows) or uses uv 0.13.7 (macOS, Linux) | 4n | in use; the Windows download works on a second laptop; uv on macOS and Linux is not tested |
| Web back end | FastAPI + Uvicorn | 1 | in code |
| Front end | Plain HTML + JavaScript + Canvas 2D, no framework, no build step | 1 | in code |
| Storage | SQLite (Python standard library) + image files on disk | 1 | in code |
| Image handling | Pillow (EXIF rotation, masks, converting special TIFFs); NumPy scales 32-bit images to grey | 1–2, 4l | in code |
| Export formats | COCO JSON, YOLO detection + segmentation datasets, Pascal VOC XML, PNG masks, CSV, preview JPEGs; the user picks | 2, 4f | in code |
| Projects | One folder per project + a JSON registry (name, type) | 4d, 4i | in code |
| Model library | Ultralytics (for both models below) | 3–4 | in code (P3) |
| Click-to-segment | **MobileSAM** (SAM 2.1-tiny via `--sam`) | 3 | in use; encode 0.83 s, click 0.07 s (CPU) |
| Auto-suggest | **YOLO11n** (COCO, 80 classes) **and YOLOE-11s** (open vocabulary), chosen in the UI | 4 | in use; 0.06 s / 0.19 s per image (CPU) |
| UI type | IBM Plex Sans / Sans Condensed / Mono; Big Shoulders Display for the name and headings (4e); Google Fonts, falling back to system fonts | 4, 4e | in code |
| Runtime | PyTorch 2.14.1, CPU build | 3–4 | in use |
| Evaluation | pycocotools, numpy, matplotlib | 5 | installed |

---

## Python 3.11, not 3.14

The machine's default Python is 3.14, for which PyTorch has no CUDA build. 3.11 has
the widest library support. This was found on several earlier projects on this
machine. Users do not have to install 3.11 themselves: `run.py` sets it up (next
section).

## One command: a start script, not Docker

The submission must "run with one command (e.g. docker compose up)", so Docker is an
example, not a rule. `python run.py` works with any Python from 3.8. It always creates a
Python 3.11 environment, installs the packages in it and starts Kontur there. It uses
only Python's own library, because it runs before anything is installed.

**Python 3.11 without installing it.** Python's own `venv` can only make an
environment for the version that runs it, so Python 3.14 cannot make a 3.11 one. The
script first looks for a 64-bit Python 3.11 (PyTorch has no 32-bit version). If there is
none, it downloads one into the project folder, without changing the computer's own
Python versions:

- **Windows: the official Python 3.11.9** (by the Python Software Foundation, from
  nuget.org). It needs no installation or administrator rights and can create
  environments. The version is fixed, and its SHA-512 is checked before it is unpacked.
  *Why not uv here:* on a second laptop, Windows security blocked uv's Python. The
  official one worked there (`changes.md` 4n §7–8), but other computers may block it
  or a package.
- **macOS and Linux: uv** (not tested). It is a small package that pip can install, it
  does not need administrator rights, and it can both download Python and create the
  environment. It is fixed at version 0.13.7, so a new release cannot change the setup;
  on 29 Nov it was over three weeks old.

*Not Conda:* it would have to be installed first.

**The environment is not "activated".** Activating only makes a terminal use the
environment's Python. `run.py` runs that Python directly, which does the same job and
does not depend on the terminal.

*Why not Docker:* the server accepts connections only from the same computer
(127.0.0.1), so it would need a change to work in a container. Docker would also need
its own image, storage for projects and models, and long builds to test, one day before
the deadline. *Trade-off:* the user needs some Python (3.8 or newer) and Git, and only
Windows has been used; Docker would depend less on the computer. It is possible future
work.

## FastAPI

The models are Python, so the server is Python.

- Typed request models reject bad input before it reaches the store.
- `/docs` lets the AI routes be tried without the UI.
- Multipart upload comes built in.

*Not Streamlit or Gradio:* their widgets decide the interaction, and annotation *is*
the interaction, so a custom drawing canvas fights them. *Not Flask:* it would
work, but FastAPI's validation saves code.

## Plain JavaScript + Canvas 2D

The annotation surface is the product and has to be written for this project; the
brief forbids wrapping annotation tools.

- A single canvas, with one view transform, gives full control over drawing,
  hit-testing and zoom.
- There is exactly one screen-to-image mapping, which the October tool showed
  matters.
- No framework and no build step. Node native builds fail on this machine (no
  Visual Studio build tools).

## SQLite

One file, no server, part of Python. Enough for a single-user local tool, and easy
to query during evaluation. It holds three tables: classes, images, annotations.

## Pillow

Uploads are decoded once, EXIF orientation is applied, and the corrected image is
stored. A phone photo then has the same orientation in the browser, in the stored
coordinates and in the export. Pillow also rasterises polygons into the PNG masks.

**Image types.** JPEGs are stored as JPEG and everything else as PNG, which browsers
and the models can read. PNG cannot hold CMYK, LAB, 32-bit integer or float images, so
they are converted first (Phase 4l):

- **CMYK and LAB → RGB**, with Pillow.
- **32-bit integer and float → 8-bit grey**, scaled with NumPy from the lowest to the
  highest value. *Not Pillow's own `convert("L")`:* it cuts off every value outside
  0–255. In a small test, a smooth ramp of 16 shades was left with at most 2.
  *Trade-off:* the stored copy loses the original numbers, and one extreme value can
  hide the rest.

These conversions passed small tests outside the app and one upload test in it
(Phase 4l §4). Other types PNG can hold, including 16-bit grey, are stored unchanged. Pillow does
not open PDF, and HEIC and DICOM need extra packages.

**OpenCV: both packages have the same fixed version (5.0.0.93).** Kontur lists
`opencv-python-headless`, and Ultralytics also installs `opencv-python`. Both use the
same `cv2` folder, so the one installed last is used. Only the first had a fixed
version, so a fresh install used 5.1.0.95 while the main project used 5.0.0.93. Kontur
uses OpenCV to turn masks into outlines, so `requirements.txt` now fixes both.

## Export: the user picks the formats

"Usable output" means usable by other tools without conversion. Different tools
want different formats, so the user ticks the ones they need (Phase 4f):

- **COCO JSON** is the standard for detection and instance segmentation. It is
  loadable by `pycocotools`, which Phase 5 also uses.
- **YOLO detection** and **YOLO segmentation** each have their own `images/` (if
  images are included), `labels/` and `data.yaml`. They are separate because
  Ultralytics finds labels by swapping `images/` for `labels/`; one shared folder
  would always serve the boxes. Both use the same images for training and
  validation, so users must split them first.
- **Pascal VOC XML** serves older detectors and TensorFlow Object Detection.
- **PNG masks** suit semantic segmentation.
- **CSV** suits spreadsheets and quick analysis.
- **Images with labels drawn** are for people (checking, sharing, report
  figures), never for training: a model needs the clean image plus the label
  as numbers.

Every image keeps one export name across all formats.

## Projects: one folder each, not a project column

Each project is its own folder with the old layout (`annotator.db`, `images/`,
`logs/`), listed in `projects.json`. *Not* a `project_id` column in every
table: that would have changed the store, every query and the evaluation
notebooks three days before the deadline. With folders, `Store` and `EventLog`
did not change, old data and the study folders keep working as they are, and
deleting a project is one folder move to `trash/`. The Trash page can restore it
or delete it for good.

## Big Shoulders Display (4e)

A tall, condensed display face, used only for the name *Kontur*, headings and
project names. It gives the app a recognisable voice while the working UI stays
in IBM Plex. Open Font License, from Google Fonts.

## Ultralytics as the model library

All three models load through one library: MobileSAM with its SAM `Predictor`,
YOLO11n with `YOLO`, and YOLOE with `YOLOE`. Weights download on first use.
Its SAM predictor computes the image embedding once (`set_image`) and then answers
each click from the cache. That is exactly the "encode once, decode per click"
pattern click-to-segment needs.

Ultralytics is a **model library**, not an annotation tool, so using it is within
the rules (pretrained models and libraries are allowed if cited). It is
AGPL-licensed, which is fine for coursework, and is cited.

**Confirmed with the examiner.** The course rule allows libraries and local
pretrained models, but not finished tools that are only configured. Ultralytics
also ships an auto-annotation function (`auto_annotate`), which this project does
not use, so its status was asked about explicitly. Prof. Binh Vu replied by email
(25 Nov 2026): **"Ultralytics is allowed."**

## The exam rules, and how Kontur follows them

| Rule | In Kontur |
|---|---|
| Open-source libraries are building blocks | FastAPI, Pillow, OpenCV, PyTorch and Ultralytics load, process or serve data. They are not annotation tools |
| Pretrained models run in our own code, not through a hosted API | MobileSAM, YOLO11n and YOLOE are downloaded and then run in Kontur's server (`app/models.py`). Images are not sent to an AI service |
| No finished tool that is configured or wrapped | The canvas, editing, projects, storage, export and event log are Kontur's own code. So is the AI workflow: click rules, turning masks into outlines, decoys, best guesses and the second search |

The internet is used to download the models and to load the interface fonts from
Google Fonts. If the fonts cannot load, the page uses system fonts.

## Model weights: the app uses them as downloaded

The app uses all its models **pretrained, exactly as published**. Ultralytics downloaded
each weights file the first time it was needed (17 Nov 2026, first server
starts); on 27 Nov they were moved, unchanged, into `weights/`. The app now
gives Ultralytics the full path to each file, so a missing file is downloaded
straight into `weights/`. YOLOE's text encoder is handed to YOLOE by the app
too: Ultralytics would otherwise look for it by bare name in the folder the
server runs from (and reload all 600 MB on every class change). **None of the
models in the app was trained or fine-tuned by us.** The fingerprints below let
anyone check the recorded files against the official ones.

| File | Model | Size | SHA-256 (first 16) | Source |
|---|---|---|---|---|
| `mobile_sam.pt` | MobileSAM | 40.7 MB | `6dbb90523a35330f` | Ultralytics assets release |
| `yolo11n.pt` | YOLO11n, COCO | 5.6 MB | `0ebbc80d4a7680d1` | Ultralytics assets release |
| `yoloe-11s-seg.pt` | YOLOE-11s | 27.8 MB | `8e439445c87338b7` | Ultralytics assets release |
| `mobileclip_blt.ts` | MobileCLIP text encoder (for YOLOE) | 600 MB | `a67804d1b0f07b8b` | Ultralytics assets release |

*Why doesn't the app use our own YOLO11n?* Ultralytics already trained it on COCO
train2017 (118k images), and the evaluation measures that official model on COCO
val2017 images it was not trained on. A **separate, optional experiment** (Phase
5b) asks what those pretrained weights are worth: it trains YOLO11n from scratch
(B) and fine-tuned (C) on a GPU. It was started on 27 Nov and stopped before the
runs finished, so it has no results. Fine-tuning on a user's own Kontur exports
would be more useful for the app; it is future work.

## MobileSAM for click-to-segment (Phase 3)

**Problem it solves:** a polygon is the most click-expensive annotation. A
promptable segmentation model turns one click, or a box, into a full outline, and
works on any object, not just trained classes.

**Why MobileSAM:** it keeps SAM's prompt decoder but replaces the heavy ViT-H image
encoder with a small distilled one (TinyViT, about 5M parameters). The installed
torch is the CPU build, and on a CPU the encoder is the slow part, run once per
image.

*Alternative:* SAM 2.1-tiny, which is newer but heavier. Switching is one start-up
option (`--sam sam2.1_t.pt`); the two were not compared.

## YOLO11n for auto-suggest (Phase 4)

**Problem it solves:** for common objects, the user should not even have to point.

**Why:** it is pretrained on COCO's 80 classes, which is also the evaluation
dataset. That makes its quality measurable directly with COCO mAP. The nano size
runs on CPU in well under a second per image.

## YOLOE-11s alongside it (Phase 4, added 17 Nov 2026)

**Problem it solves:** an annotation tool exists to label classes that a
pretrained model does not know. YOLO11n can never suggest "cupboard", "lamp" or
"mirror". Yuvraj's own first project had 12 classes, and YOLO11n covers 6 of
them.

**Why YOLOE:**

- It is open-vocabulary: the user's class names are turned into text embeddings
  (with a MobileCLIP text encoder), and the detector looks for matching regions,
  with no retraining.
- It is trained on far broader data than COCO (Objects365 and grounding
  datasets).
- It ships with Ultralytics, the same library and API as YOLO11n.

**Trade-off:**

- It is slower and larger.
- It is less accurate than YOLO11n on COCO's own classes.
- It gives more false alarms for vague names.

**Labels it is unsure about (Phase 4h).** For a new label, YOLOE's scores can be
very low even when a box is right (every "polyp" score was below 0.05). So for
labels YOLO11n does not know, Kontur also shows up to 3 best guesses, and it gives
YOLOE decoy names only when at least one label is a name YOLO11n knows. Results:
`changes.md`, Phase 5c §4 and 4h §4. When known and new labels are mixed, YOLOE
also searches for the new labels alone (Phase 4k). It uses Ultralytics' normal
`predict` twice. One search with our own box filtering could be faster, but it
would depend on Ultralytics' internal output format.

**Why both, behind a selector:** the user picks speed or coverage. The evaluation
measures both on the same COCO images: YOLOE is prompted with the 80 COCO names.

**Why Auto as well (Phase 4o, the default):** users should not have to know which
model knows which label. Auto chooses for each label, not for the whole project:
YOLO11n was better and faster on its own classes in our COCO test, and YOLOE covers
the rest. *Trade-off:* with both kinds of label both models run, so it is slower.
*Not one model for the whole project:* with "bicycle" and "dragon fruit", YOLO11n would
miss one, and YOLOE would be used for a label YOLO11n handles better. With only known
labels, Auto runs YOLO11n as before; with only new labels, it runs YOLOE as before. In a
small app test with both kinds of label, 18 Auto runs took a median of 0.74 s (Phase 4o
§4). Its accuracy there has not been measured.

*Not used:* YOLO-World (the same idea, older) and Grounding DINO (much heavier,
too slow on a CPU).

## Hardware

RTX 3050 laptop GPU with 4 GB. The installed torch is the CPU build, so the app
runs on the CPU. To check, run:

    .venv311\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available())"

It prints `False` for the CPU build; a CUDA build can be installed later. The small models are
chosen so that CPU is enough either way.

## Deliberately not used

| Not using | Why |
|---|---|
| CVAT, Label Studio, VIA, LabelMe, etc. | **Forbidden by the brief.** Forking or wrapping existing annotation tools is not allowed. |
| Canvas/drawing frameworks (Konva, Fabric.js) | Not needed for boxes and polygons. Fewer layers between the mouse and the pixel mapping. |
| SAM ViT-H / ViT-L, SAM 2 large | Too slow on CPU and too big for 4 GB alongside a detector. |
| React / Vue + npm build | Build toolchain overhead; Node native builds fail on this machine. |
| Streamlit / Gradio | Their widgets make a custom polygon-editing canvas awkward. |
| Cloud APIs for inference | Need accounts and send images off the machine. |
| The October satellite index rule as "the model" | A fixed formula, not a computer vision model. It is archived with the satellite mode. |
