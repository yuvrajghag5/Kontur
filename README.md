# Kontur — AI-assisted image labelling

AI Vision course, exam project ("AI annotator"). **Due Monday 30 November 2026, 23:59.**
*Kontur* is German for *outline*: the model traces it, you decide.

A web application for labelling images with boxes and outlines, where computer
vision models do most of the drawing and the human checks and corrects. Labels are
saved as you work, organised in projects, and export in the formats you choose:
COCO JSON, YOLO detection, YOLO segmentation, Pascal VOC, PNG masks, CSV, or
photos with the labels drawn on.

> **Status (30 Nov 2026):** the project was submitted on 29 Nov. On 30 Nov, bugs found
> by reading the code were fixed. Yuvraj reports that all tests passed, but the logs
> found show only some of them (`docs/changes.md`, "Bug fixes after submission"). The
> studies and saved results did not change. The points below are from 29 Nov, updated
> for the submission.
> - **Built and working:** projects (Boxes or Outlines), user-defined labels (no
>   built-in label list), manual tools, AI outline (MobileSAM), suggestions
>   (YOLO11n, YOLOE or Auto, which picks one for each label; "best guesses" for new
>   labels), seven export formats, a Trash page, and the evaluation.
> - **Evaluated on COCO** (model quality, two effort studies) **and on a new domain**
>   (medical images, `eval/05`).
>   Notebook 03 was re-run on 28 Nov and reproduced the effort results below.
> - **Own training (optional):** started, then paused; no results yet.
> - **Requirements:** every technical requirement has a working solution. Limits and
>   remaining work are in `docs/phase.md`, "Requirements check".
> - **Starts with one command, with any Python from 3.8:** `python run.py` (see "Run
>   it"). It sets up its own Python 3.11.
> - **Fresh install (29 Nov, Windows):** `run.py` found the installed Python 3.11,
>   installed the packages and started Kontur, and all three AI models loaded.
> - **Second Windows laptop, without Python 3.11 (29 Nov):** Windows security blocked
>   the Python that an earlier version of `run.py` downloaded. The new version downloads
>   the official Python 3.11.9. With it, the packages (with the fixed OpenCV version)
>   were installed, Kontur started and all three models loaded. **Not recorded there:**
>   using the app and a second start.
> - **Auto and the label colours work in the app test** (29 Nov, Phase 4o). How accurate
>   Auto is with both kinds of label has not been measured.
> - ***Accept all* leaves guesses alone** (app test). The log does not show a test with
>   a known and a new label together; the code treats those guesses the same way.
> - **The evaluation is written,** including the failure cases (`eval/06_failure_cases.py`).
> - **The report is written** (`docs/report.md`). Its PDF (kept locally) was built
>   again on 29 Nov with the latest corrections and links to the code, dataset and
>   models.
> - **Demo video:** recorded (kept locally, for Moodle). **Dataset:** exported and
>   [shared on Google Drive](https://drive.google.com/drive/folders/1xDF5nAjzztzUKcuEg29C6LKl2V05P5n1?usp=sharing).
>
> **Headline results:**
> - **Models** (100 COCO val images): SAM mIoU 0.57 after 1 click → 0.77 after 5;
>   YOLO11n AP 0.49, YOLOE AP 0.44.
> - **Effort, balanced study:** assisted labelling **2.1× faster per object** with
>   **~90% fewer actions** (3.9 vs 40.4) and more objects found (80% vs 71%), at
>   slightly lower outline IoU (0.78 vs 0.82).
> - **Effort, pilot:** 3.6× faster (2.9× without the timing rule below), but fewer
>   objects found (65% vs 77%).
> - **AI outline was not used in either study:** the assisted labels were accepted
>   suggestions and, in the balanced study, some objects drawn by hand.
> - **Limits of the effort studies:** one person (who also built Kontur), 20 images
>   each, and manual always first, so practice may make the assisted speed-up look
>   too large. The 2.1× also depends on a timing rule added after seeing the data
>   (1.2× without it). The log's clock supports the rule: without it, the image times
>   add up to 280 s, but the assisted part lasted only 161 s (`docs/changes.md`,
>   Phase 6).
> - **New domain (Kvasir-SEG polyps):** SAM 0.81 after 5 clicks, 0.85 from a box;
>   with best guesses, suggestions find 73% of polyps (before: none shown; measured
>   on the same images that led to this change). Only 28%
>   of the boxes shown are polyps, so each guess must be checked. Adding a label
>   YOLO11n knows ("bicycle") gives the same polyp results, but suggestions are
>   slower.
> - **Failure cases:** at 35%, YOLO11n finds 80% of large COCO objects but only 18% of
>   small ones. Of the 8 wrong AI labels in the effort studies, 7 came from *Accept all*
>   (as did 43 of all 46 accepted suggestions), and none was changed after it was saved.
> - Details are in `docs/changes.md`, Phase 5 §4, Phase 5c §4 and Phase 5d.

## Run it

**You need:** [Python](https://www.python.org/downloads/) (**any version from 3.8**) and
[Git](https://git-scm.com/downloads) (it downloads Kontur and one of its packages).
You do **not** need to install Python 3.11: `run.py` sets it up. (On some computers,
Windows security may block it; see the table below.)

**1. Download Kontur** (once):

```powershell
git clone https://github.com/yuvrajghag5/Kontur.git
cd Kontur
```

**2. Start it with one command:**

```powershell
python run.py
```

(If Windows cannot find `python`, use `py run.py`.)

**3. Open http://127.0.0.1:8000** in your browser. Wait until the terminal says that
the AI outline and both suggestion models are ready; the manual tools work before
then. Press **Ctrl+C** in the terminal to stop Kontur.

Kontur's packages are pinned for **Python 3.11**, so it always runs in its own Python
3.11 environment, whatever version you start it with. `run.py`:

1. **finds Python 3.11** (64-bit) on your computer. If there is none, it downloads a
   private copy into the `.setup` folder: on Windows the official Python 3.11.9 from
   nuget.org, elsewhere with [uv](https://docs.astral.sh/uv/). Your own
   Python versions are not changed;
2. **creates the environment** `.venv311` with it;
3. **installs `requirements.txt`** inside that environment;
4. **starts Kontur** inside it. You do not need to activate it yourself.

`run.py` only works **inside the complete Kontur folder** from step 1. It never downloads
Kontur itself: on its own, for example in an empty folder, it stops before it creates
or downloads anything. During step 3, "Cloning ... ultralytics/CLIP" is one of the
packages (YOLOE uses it), not Kontur.

**The first run needs internet and takes a while:** it installs the packages and then
downloads the AI models (about 675 MB). Later, the same command just starts Kontur,
unless `requirements.txt` has changed. If a run is interrupted, run the command again.
After setup, the models run on your computer; internet is only used for the page's
fonts (without it, the page uses system fonts).

On macOS or Linux, use `python3 run.py`. **Kontur has only been run on Windows**; macOS
and Linux are not tested. *The installation worked and loaded all three models on two
Windows computers: one with Python 3.11 already installed, and one where `run.py`
downloaded it.*

| Problem | What to do |
|---|---|
| "The setup needs Python 3.8 or newer" | Install any newer Python, then run the command again |
| "Windows security ... blocked it" or "An Application Control policy has blocked this file" | This is not an internet problem. First make sure that you have the newest version of Kontur: older versions downloaded a different Python. If it is still blocked, use another computer; on a work or school computer, ask its IT team. Please do not turn Windows security off for Kontur |
| Python 3.11 could not be downloaded or unpacked, or the environment could not be created (and it was not blocked) | Check the internet connection, then run the command again. If it still fails, install 64-bit Python 3.11 yourself; `run.py` will find it |
| "run.py only works inside the complete Kontur folder" | Clone the whole repository (step 1) and run `run.py` inside its folder |
| "Git is needed" | Install Git, open a new terminal, then run the command again |
| The packages could not be installed | Check the internet connection, then run the command again |
| Port 8000 is already in use | Run `python run.py --port 8001`, then open http://127.0.0.1:8001 |
| ".venv311 cannot be used" | Usually nothing to do (the message gives the reason): `run.py` renames it to `.venv311-old-<time>` and makes a new one. You can delete the old folder later. Projects are not affected; they are in `data/` |

### Where your data is

The app opens on the **Projects** home page. Data lives in `data/`, created on
first run:

- `projects.json`: the list of projects
- `projects/<id>/`: one project: `annotator.db` (classes, images, annotations),
  `images/`, and `logs/events.jsonl` (the interaction log)
- `trash/`: deleted projects; they stay here until you restore them or delete
  them forever on the Trash page
- Data from before projects (`annotator.db` directly in `data/`) shows up as
  "My first project" and stays where it is.
- The effort studies are kept separately in `eval/studies/data_study/` (pilot)
  and `eval/studies/data_study2/` (balanced). Notebook 03 reads them; never
  delete them.

For tests, use a separate data folder so real labels and the log stay clean:

```powershell
python run.py --data C:\temp\annotator-test --port 8001
```

## Using it

- **Projects:** the home page lists every project with its progress. **New
  project** (or N): name it and choose **what you will label** → type your labels
  → add images → label.
  - **Boxes:** the toolbar shows **Edit · Box · AI box**. An AI click finds the
    object and saves its tight box; accepting a suggestion saves its box.
  - **Outlines:** the toolbar shows **Edit · Outline · AI outline**; the export
    also gives boxes and masks.
  - **Edit** (V): click a label to select it, drag to move it,
    drag its corners or points to reshape it, 1–9 to change its class, Backspace
    to delete it.
  - Projects from before types existed (and the study data) keep all tools.

  "Projects" at the top left goes back. Every card has rename and delete
  buttons; delete moves the project to the Trash.
- **Trash:** open **Trash** in the navigation bar on the home page. **Restore**
  brings a project back. **Delete forever** and **Empty trash** ask first, then
  erase from the disk; this cannot be undone.
- **Add images** (any kind): **Add images** or **Add folder** (every image in it,
  subfolders too), or drop images and folders anywhere on the page. Other files are
  skipped and counted, and so are images that cannot be read; the rest are still
  added. Use JPEG, PNG, WebP, BMP, GIF or TIFF files; PDF, HEIC and DICOM are not
  supported (see [docs/GUIDE.md](docs/GUIDE.md)).
- **Box (B):** drag a rectangle. **Outline (P):** click points; Enter, a
  double-click or a click on the first point closes it. **Edit (V):** click a
  shape, then drag it, or drag its corners or points. Only the tools of the
  project's type are shown.
- **Classes:** pick one with keys 1–9 or a click; add new ones in the right-hand
  panel. In Edit mode, a number key re-classes the selected shape.
- **Fix mistakes:** Ctrl+Z undoes, up to every change made on the image. Backspace
  removes the last outline point while drawing, or deletes the selected shape. Esc
  cancels.
- **Navigate:** wheel to zoom at the cursor; right-drag or Space+drag to pan; F to
  fit; ← / → for the previous / next image.
- **Mode:** *manual* or *assisted*, recorded with every logged event. Manual
  mode has no AI at all; assisted adds the AI tools.
- **AI outline / AI box (A, assisted mode only):**
  - Click an object: MobileSAM finds it and shows a dashed proposal. A Boxes
    project saves the proposal's box; other projects save its outline.
  - Clicking the next object saves the previous proposal.
  - **Shift+click** adds a missed part; **right-click** removes a part.
  - Dragging a box finds the object inside it.
  - **Enter** saves, **Esc** discards, **Backspace** takes back a click.

  The full guide is in [docs/GUIDE.md](docs/GUIDE.md). The model loads in the
  background when the server starts. If `weights/mobile_sam.pt` (about 40 MB) is
  missing, the first start downloads it there. To try SAM 2.1-tiny instead, run
  `python run.py --sam sam2.1_t.pt`.
- **Suggestions (assisted mode):** a detector proposes boxes named with your
  classes, drawn dashed in yellow.
  - Choose the detector in the Suggestions panel: **YOLO11n** (80 COCO classes,
    fast), **YOLOE** (any class name you add, slower) or **Auto** (the default).
  - **Auto** chooses for each label: YOLO11n if it knows the label, YOLOE if it does
    not. If your labels need both (for example *bicycle* and *dragon fruit*), both
    run and their results are shown together, which takes longer. The panel says
    which model looked for which labels, and a badge (`11n` or `E`) on each
    suggestion shows which one found it.
  - With the AI tool selected (**A**), click a suggestion on the image to accept it.
    A Boxes project saves the detector's box; in other projects SAM turns it into an
    outline. Right-click a suggestion to reject it, unless a proposal is open: then
    right-click removes part of the proposal. The buttons in the Suggestions panel
    work with any tool.
  - **S** suggests again; **Shift+Enter** accepts all of them (never the guesses).
  - The slider sets the lowest confidence shown.
  - **Best guesses for your own labels:** for a label no detector was trained on
    (e.g. a medical or product class), YOLOE's confidence means little, but its
    best boxes can still be useful. For each such label, up to 3 of its best boxes
    are shown per image, dotted and marked "guess", wherever the slider is. In a
    project with only new labels these are boxes below 15% confidence. If the
    project also has labels YOLO11n knows, YOLOE searches a second time for the new
    labels alone, and every box it adds is a guess (this makes suggestions slower).
    Many guesses are wrong, so check each one.
  - If missing, the first start downloads `yolo11n.pt`, `yoloe-11s-seg.pt` and YOLOE's text
    encoder.
- **Choosing classes:** a new project opens the **class picker** (step 2 of a
  new project).
  - **Type your own labels**: any names, for any kind of image. Labels belong to
    the project; none are built in. YOLOE can search for any label you type,
    but may miss objects or be wrong. MobileSAM can outline objects without knowing
    their label, but may need more clicks or a box.
  - Optional shortcuts: the names the fast detector YOLO11n was trained on, read
    from its model file, grouped by COCO's official categories (a data file,
    `app/detector_groups.json`, built from COCO's annotations by
    `app/make_detector_groups.py`). Picking one lets YOLO11n suggest it too.
  - Badges show which detector covers each class: `11n` and `E`.
  - Reopen the picker with **Edit classes**. Double-click a class to rename it.
  - The AI only ever suggests your classes. Objects it sees outside them are
    listed as "ignored", with a button to add them.
- **Classes:** as many as you like. **1–9, 0** pick the first ten. **/** finds or
  adds any class by name. The **+** in that box adds exactly what you typed, or
  picks the class if it already exists. A near-duplicate annotation of the same
  class triggers a warning.
- **Export:** the Export button opens a dialog. Tick the formats you need,
  and you get one zip with just those:
  - **COCO JSON** `coco/annotations.json`: boxes and outlines
  - **YOLO detection** `yolo-detect/` (images, labels, data.yaml): boxes
  - **YOLO segmentation** `yolo-segment/` (images, labels, data.yaml): outlines
  - **Pascal VOC XML** `voc/Annotations/`: boxes
  - **PNG masks** `masks/`: outlines, pixel value = class index
  - **CSV table** `labels.csv`: one row per label
  - **Images with labels drawn** `preview/*.jpg`: each label in its class
    colour with a name tag, for checking and sharing. Not for training: a
    model needs the clean image plus the label file.

  Options: include the photos (on by default; the YOLO datasets need them), and
  only photos that have labels. `classes.txt` and a `README.txt` describing the
  zip are always included. The dialog remembers your last choice.

## Evaluation (Phase 5)

**To reproduce the results**, first start Kontur once (above), so that the packages
and models are there, then stop it. The notebooks are in `eval/` and run inside
**VS Code** with its Python and Jupyter extensions: open a `.ipynb` file, choose
**Select Kernel → `.venv311`** at the top right, then **Run All**. Run them in this
order:

| Order | Notebook | What it gives you | Report |
|---|---|---|---|
| 1 | `01_build_eval_set` | COCO images and the random sets (**needed for 2–4**) | 6.1 |
| 2 | `01b_build_balanced_study` | The balanced study's images (**needed for 4**) | 6.1 |
| 3 | `02_model_quality` | Model quality on COCO (about 15 min) | 7.1–7.2 |
| 4 | `03_effort_study` | Effort results: run it with `RUN = "pilot"`, then again with `RUN = "balanced"` | 7.3 |
| 5 | `05_new_domain_kvasir` | Medical images, best guesses, known and new labels together; can run on its own (it compares with `eval/results/model_quality.json`, which is included) | 7.4–7.5 |
| 6 | `06_failure_cases.py` | Failure cases: numbers and figures. A script, not a notebook: run `.venv311\Scripts\python.exe eval/06_failure_cases.py`. It runs no model, takes a few seconds, and needs the files from steps 1 and 2 | 7.6 |

- **You do not need to label anything again for notebook 03.** The labels and logs of
  both studies are in `eval/studies/`. Skip its protocol, which explains how they were
  collected, and only run the cells. Never label in those two folders.
- **The random sets use fixed seeds**, so the same images are chosen each time. Quality
  numbers should match the report; **times depend on the computer**. Running a notebook
  replaces its files in `eval/results/`.
- **If a download is blocked**, the notebook says where to save the file yourself; then
  run the cell again.
- **Notebook 04 cannot be reproduced yet:** it compares our own trained models, and
  that training is not finished. The report does not use it.
- **The dragon fruit numbers (report, Table 7) cannot be reproduced from saved files:**
  the project's log was deleted. `docs/changes.md`, Phase 4k §4, says how to repeat the
  test.

What each notebook does:

1. `01_build_eval_set.ipynb`: COCO val2017 subsets (downloads 241 MB of
   annotations once).
2. `02_model_quality.ipynb`: SAM, YOLO11n and YOLOE quality. Automatic, about
   15 min on CPU.
3. `01b_build_balanced_study.ipynb`: the class-balanced study set (4 images per
   class, split evenly), used for the main effort study. The first, random study
   is kept as the pilot.
4. `03_effort_study.ipynb`: the timed manual vs assisted session. The protocol is
   at the top. Set `RUN = "balanced"` or `"pilot"`.
5. `04_scratch_vs_pretrained.ipynb`: compares the pretrained YOLO11n with the two
   we train ourselves (next section). Not run yet: it needs finished training runs.
6. `05_new_domain_kvasir.ipynb`: **does the AI still help on a new kind of image
   and a new class?** MobileSAM (same click protocol as 02) and YOLOE with the
   typed label "polyp" on Kvasir-SEG medical images, which no model here was
   trained on. Downloads 46 MB once; about 5–10 min on CPU, plus part F. Results in
   `eval/results/kvasir/`. Part F tests a known and a new label together.

7. `06_failure_cases.py` (a script): **what goes wrong, and how often?** It uses the
   saved results: objects missed by size, kinds of wrong boxes, poor SAM outlines, and
   the wrong labels of both effort studies (with how each AI label was accepted). It
   stops unless its numbers of wrong labels and missed objects match notebook 03. The
   study data is only read, never changed. The causes of the wrong labels are a
   judgement from looking at the images: suggested by Claude (AI), reviewed by Yuvraj
   (who also made the labels) and listed in the script. Results in
   `eval/results/failures/`.

Results are written to `eval/results/`.

## Training our own YOLO11n (Phase 5b, on a GPU)

> **Status: optional and paused.** Training B and C was started on the university
> data lab (27 Nov) and stopped before the runs finished. There are no trained
> weights or comparison results in this repository yet. The steps below describe
> how to run it.

Kontur suggests objects with YOLO11n **pretrained** on COCO by Ultralytics: the
file `weights/yolo11n.pt`. To measure what those pretrained weights are worth,
`training/train_yolo11n_coco.ipynb` trains the **same network ourselves, on the
same 80 COCO classes**, and `eval/04_scratch_vs_pretrained.ipynb` compares the
three. All three do exactly the same job:

| | Model | Starts from | Trained by |
|---|---|---|---|
| A | YOLO11n, the one Kontur uses | `weights/yolo11n.pt` as downloaded | Ultralytics (evaluated only) |
| B | YOLO11n **from scratch** | **random weights** (`yolo11n.yaml`) | us |
| C | YOLO11n fine-tuned | a copy of `weights/yolo11n.pt` (only read) | us, same data, epochs and batch as B |

Train and val come from COCO train2017, the test from COCO val2017, so no model is
compared on images it was trained or tuned on:

| Split | From | Used for |
|---|---|---|
| val | 1,000 random train2017 images, chosen first | picking the best epoch |
| train | every other train2017 image with an object (~116k) | training B and C |
| test | all 5,000 COCO val2017 images: the official benchmark | only the comparison in `eval/04` |

A sanity check comes for free: on the official benchmark, A should score close
to Ultralytics' published 0.395 AP.

**On the data lab:**

1. Clone the repository and run `pip install -r requirements.txt` (this same file).
   Then check the GPU is visible:
   `python -c "import torch; print(torch.cuda.is_available())"` must print `True`.
2. Open `training/train_yolo11n_coco.ipynb`. In **Settings**, `DATA_DIR` is where
   COCO is downloaded (default `training/data/`; or set the environment variable
   `KONTUR_DATA` so both notebooks find it). Then run the cells in order:
   - **Steps 1–4 (data):** annotations (241 MB), then every image it needs (about
     18 GB; images already downloaded are reused), then the YOLO labels.
   - **Quick check** (optional, ~1 min): one tiny epoch of B and C, to catch
     problems before the long run.
   - **Train B**, then **Train C**: each trains **inside the notebook**, with
     YOLO's live progress bar under the cell. Both use the same settings: 50
     epochs, batch 64, the same 30,000 train images (`TRAIN_FRACTION`), and no
     data-loading workers (`WORKERS = 0`; the data lab's `/dev/shm` is only
     64 MB). About 4 h each on the RTX A6000.
   - **Summary:** both runs' final numbers. Each run's best weights and curves
     are copied into `trained/` and `results/` automatically when it ends.

   **Interrupted?** Run the same *Train* cell again: an unfinished run continues
   from its last saved epoch; a finished run is skipped.
3. Open `eval/04_scratch_vs_pretrained.ipynb` and Run All.

**What it writes when it finishes:**

| Folder | Holds | In git |
|---|---|---|
| `training/data/` | COCO annotations, images, YOLO labels, `coco80.yaml` | no (large, re-downloadable) |
| `training/runs/` | Ultralytics' full training logs and checkpoints, and each run's `.log` | no |
| `training/trained/` | **our** weights: `yolo11n_B_scratch_coco.pt`, `yolo11n_C_finetune_coco.pt` (~5 MB each) | **yes** |
| `training/results/` | GPU, versions, settings and hours (`environment.json`); the image ids of every split (`dataset.json`); each run's curves, confusion matrix and settings | **yes** |
| `eval/results/scratch_vs_pretrained/` | metrics per model, `comparison.csv`, `per_class_ap.csv` (80 classes), `ap_per_class.png`, `scratch_vs_pretrained_per_class.png`, `learning_curves.png` | **yes** (raw detections: no) |

## Folder layout

| Folder / file | Holds |
|---|---|
| `app/` | The app: Python server (`server.py`, `models.py`, …) and the browser UI (`static/`) |
| `weights/` | The four pretrained weight files (MobileSAM, YOLO11n, YOLOE-11s, YOLOE's text encoder). Downloaded at first start, not in git |
| `eval/` | All evaluation: notebooks 01, 01b, 02, 03, 04 (pretrained vs from scratch vs fine-tuned; not run yet) and 05 (new domain), the script 06 (failure cases), and `evallib.py`; `results/`; `studies/` (the two effort studies); `data/` (downloaded images and annotations, not in git) |
| `training/` | Optional, paused: `train_yolo11n_coco.ipynb` trains YOLO11n from scratch and fine-tuned (on a GPU). `trained/` (our weights) and `results/` (the evidence) are empty until a run finishes. See "Training our own YOLO11n" above |
| `docs/` | Project documents, below |
| `data/` | Created at run time, not in git: your projects (`projects.json`, `projects/<id>/`, `trash/`) |
| `run.py` | Sets up Python 3.11 and the packages, and starts Kontur, with one command |
| `.venv311/`, `.setup/` | Created by `run.py`, not in git: Kontur's Python environment, and the downloaded Python 3.11 (only if needed; uv too on macOS and Linux) |
| `requirements.txt` | Python dependencies |

The report is in `docs/report.md`. Its Word and PDF files (`report/`) have personal
details, so they are kept locally. So is the October satellite labeller
(`archive/satellite/`), which some documents mention. Neither folder is **part of this
repository**.

## Documents (`docs/`)

| File | Holds |
|---|---|
| `GUIDE.md` | How the AI assistance works, for users |
| `phase.md` | Phases, what "done" means, status table |
| `design.md` | What is built, for whom, and why: the key decisions |
| `architecture.md` | How the pieces fit: components, data flow, files, API |
| `tech.md` | Every technology choice with its reason, what was not used, the model weights |
| `changes.md` | Build log: what was built, what broke, how it was fixed |
| `report.md` | The exam report (its screenshots and architecture diagram are in `figures/`) |

## Credits

Libraries in use: FastAPI, Uvicorn, Pillow, Pydantic, OpenCV, PyTorch, and
Ultralytics (AGPL-3.0) for model loading. Setup, only if Python 3.11 is missing: on
Windows, the official Python 3.11.9 package (PSF licence); elsewhere, uv by Astral (MIT
or Apache-2.0).

Pretrained models, **used as downloaded** in the app (the files in `weights/` are
Ultralytics' official downloads from 17 Nov 2026; fingerprints in `docs/tech.md`,
"Model weights"). The app does not use the optional training experiment in
`training/`:

- **MobileSAM:** C. Zhang et al., *Faster Segment Anything: Towards Lightweight
  SAM for Mobile Applications*, arXiv:2306.14289, 2023.
- **Segment Anything** (the model MobileSAM distils): A. Kirillov et al., ICCV
  2023.
- **SAM 2** (optional): N. Ravi et al., *SAM 2: Segment Anything in Images and
  Videos*, arXiv:2408.00714, 2024.

- **YOLO11:** G. Jocher and J. Qiu, Ultralytics YOLO11, 2024 (software).
- **YOLOE:** A. Wang et al., *YOLOE: Real-Time Seeing Anything*,
  arXiv:2503.07465, 2025.

Datasets:

- **COCO 2017** (evaluation and the optional training): T.-Y. Lin et al.,
  *Microsoft COCO: Common Objects in Context*, ECCV 2014.
- **Kvasir-SEG** (new-domain evaluation): D. Jha et al., *Kvasir-SEG: A Segmented
  Polyp Dataset*, MMM 2020.

## Licence

Kontur is released under the **GNU AGPL-3.0** (see `LICENSE`), the same licence as
Ultralytics, which it uses to load and train its models.

The AGPL licence covers Kontur's code, not the COCO, Kvasir-SEG or other third-party
images in this repository. Those images remain under their owners' terms.

UI typefaces: IBM Plex Sans, Sans Condensed and Mono, and Big Shoulders Display
(SIL Open Font License),
loaded from Google Fonts. Without internet the page falls back to system fonts. No
existing annotation tool is used or wrapped: the canvas, editing, storage and
export are written for this project.
