# Project Phases

AI Vision — exam project. **Due Monday 30 November 2026, 23:59** (extended by one day;
the professor's scope note of 28 Nov: general-purpose, user-defined labels not
hard-coded, AI that helps on new image types and classes).
An AI-assisted image annotation web application.

## The goal, in one paragraph

A user uploads images of any kind into a browser-based tool, types their own
labels, and marks the objects with boxes or outlines. Instead of tracing every
outline by hand, they click on an object and a segmentation model draws the
outline, or they accept boxes a detector has already proposed. Labels are saved
and exported in the formats the user picks (COCO, YOLO, Pascal VOC, PNG masks,
CSV and more). The project must also **prove** the assistance
helps: how accurate the models are, and how much time and how many clicks they
save compared with labelling by hand.

## Direction (decided 17 Nov 2026)

- **Photos first.** The October satellite mode is archived intact in
  `archive/satellite/` (kept locally, not in the public repository). It may come
  back as a second image type if there is time after Phase 5.
- **The main evidence is measured on a COCO val2017 subset**, which has exact
  ground-truth masks and boxes. Since 28 Nov, medical images (Kvasir-SEG) also
  test a new domain (Phase 5c).
- The October satellite click log is kept as a record, but it is **not** the
  exam's evidence: its manual baseline is only 56 labels, and the masks it
  produced no longer exist (see `changes.md`, "Direction change").

## Status at a glance

| Phase | What it produces | State |
|---|---|---|
| 0. Setup | `.venv311` (Python 3.11), all packages in `requirements.txt`; seven docs + `GUIDE.md` | **done**; torch is the CPU build (everything runs on CPU) |
| 1. Manual annotation core | Upload, canvas, boxes + polygons, classes, edit/delete, undo, zoom/pan, save, interaction log | **done, run and used** (17 Nov; both studies on 25 Nov) |
| 2. Export | COCO JSON, YOLO txt, PNG masks, one zip | **done, verified** (17 Nov: COCO and YOLO boxes agree to 0.0004 px) |
| 3. AI assist: click-to-segment | One click (+ more clicks to refine) → object outline, via MobileSAM | **done, run and measured** (mIoU 0.57 after 1 click → 0.77 after 5) |
| 4. AI assist: auto-suggest | YOLO11n **or** YOLOE (selector) proposes boxes; accept → SAM turns the box into a polygon; plus the UI redesign | **done, run and measured** (AP 0.49 / 0.44) |
| 4b. Class picker + AI transparency | Choose classes first; coverage badges; YOLOE decoys; "ignored" line; rename | **done, run** (used in the balanced study, 25 Nov) |
| 4c. Model turn-taking | One lock for all model work; suggestions before encode | **done, confirmed working by Yuvraj** (25 Nov) |
| 4d. Projects + home page | Home → new project → classes → photos → label; one folder per project; old data kept in place | **done, run by Yuvraj** (25 Nov) |
| 4e. Kontur: name, look, folders, motion | New name; hero with looping demo; card mosaics; delete on every card; folder upload (picker + drop); marching-ants AI proposals; reduced motion respected | **done, run by Yuvraj** (25 Nov) |
| 4f. Export dialog | Choose formats: COCO, YOLO detection, YOLO segmentation, Pascal VOC, PNG masks, CSV, photos with labels drawn; include photos; only labelled photos | **done, run by Yuvraj** (25 Nov: "looks fine") |
| 4g. No hard-coded labels | Detector names read from the model at run time; picker shortcuts grouped by COCO's supercategories from a data file | **done, tested by Yuvraj, pushed** (`69ebb3c`, groups in `07cfe32`) |
| 4h. New-domain fixes | Decoys only when a label is familiar; up to 3 "best guesses" per custom label | **done, measured** (eval/05 part D), pushed `07cfe32` |
| 4i. Project type at creation | Boxes or Outlines; toolbar shows only that type's tools; Select → Edit, Polygon → Outline | **done, tested and approved by Yuvraj** (28 Nov; 2 bugs found in testing, both fixed) |
| 4j. Navigation bar + Trash page | Projects · Trash; restore, delete forever, empty trash | **done, tested and approved by Yuvraj** (28 Nov) |
| 4k. Guesses in mixed projects | Known and new labels together: YOLOE searches a second time, for the new labels alone; its boxes are all guesses | **works in Yuvraj's first app test** (29 Nov: bicycle + dragon fruit, 0 guesses before, 3 and 1 after on his two photos) **and in eval/05 part F** (same polyp results as "polyp" alone); Accept all leaves guesses alone (Yuvraj's test; the log shows no test with mixed labels, see `changes.md` 4k §6) |
| 4l. Special TIFFs, "images" wording | CMYK, LAB and 32-bit TIFFs are converted; one bad file no longer stops an upload; the app says "images" instead of "photos" | **TIFF fix works in Yuvraj's app test** (29 Nov: 6 of 7 test files added, only the broken one rejected); after Phase 4m, the export window shows the new wording |
| 4m. Browser loads updated files | The page adds each file's last-changed time to its address, so the browser does not use an old saved copy after an update | **works in Yuvraj's test** (29 Nov: after a restart and a refresh, the export window shows the new wording) |
| 4n. One-command start | `python run.py`, with any Python from 3.8: sets up its own Python 3.11 environment (downloads 3.11 if needed), installs the packages in it and starts Kontur there | first version (needed Python 3.11) **worked in the main project**; **new version: a fresh install with an installed Python 3.11 works and loads all three models** (29 Nov); **on a second laptop, Windows blocked uv's Python; with the official Python 3.11.9, which `run.py` now downloads, the install works and all three models load** (29 Nov, `changes.md` 4n §7–8) |
| 4o. Auto detector, label colours | Auto uses YOLO11n for labels it knows and YOLOE for the rest, together if needed (the default); every label in a project has its own colour | **work in Yuvraj's app test** (29 Nov; what the log shows: `changes.md` 4o §4); Auto's accuracy with both kinds of label is not measured |
| Bug fixes after submission | Wrong-image and wrong-project saves, Undo, reused numbers, uploads, YOLO `data.yaml`, how notebook 03 opens the study data | **written 30 Nov; Yuvraj reports that all tests passed** (the logs found show only some of them); made after the submission on 29 Nov (GitHub was at `e61a0ed`); `changes.md`, "Bug fixes after submission" |
| 5. **Evaluation (graded)** | Model quality on COCO; effort saved, manual vs assisted | **done** (`eval/01`, `01b`, `02`, `03`; pilot + balanced study). Results: `changes.md` Phase 5 §4, `eval/results/`. **Notebook 03 re-run 28 Nov** (pilot and balanced): it reproduces the documented results. `effort_per_image.csv` and `effort.png` are old; use the `_pilot` and `_balanced` files |
| 5b. Own training: scratch vs pretrained | `training/train_yolo11n_coco.ipynb` trains YOLO11n from scratch (B) and fine-tuned (C) on all 80 COCO classes; `eval/04_scratch_vs_pretrained.ipynb` compares them with the pretrained A on all 5,000 COCO val2017 images | **paused, no results**: data on the data lab (RTX A6000); runs stopped 27 Nov before finishing, checkpoints kept there; optional now (COCO-only side experiment) |
| 5c. New-domain evaluation | `eval/05_new_domain_kvasir.ipynb`: SAM clicks + box, YOLOE zero-shot "polyp", YOLOE→SAM, on Kvasir-SEG (medical); side by side with COCO; part D = the app with the Phase 4h fixes; part E = example pictures; part F = a known and a new label together | **done**: A–E run 28 Nov (results: `changes.md` Phase 5c §4 and 4h §4); all re-run with part F on 29 Nov: A, B and D quality results unchanged (part F: Phase 4k §5) |
| 5d. Failure cases | `eval/06_failure_cases.py`: what goes wrong, how often, and pictures; from saved results, without running a model | **done** (29 Nov): matches notebook 03's numbers of wrong labels and missed objects; `changes.md` Phase 5d; report 7.6. Yuvraj has reviewed the judged causes; he has not run the script himself yet |
| 6. Report and submission | Report, demo, source, citations | **in progress**: outline in `report/outline.md`, sections 1–10 drafted in `report/report.md`, with the evaluation (§6–8) and failure cases written; §1–5 rewritten for any kind of image; abstract written; references looked up online; 23-page Word and PDF drafts made, with both screenshots (29 Nov; Yuvraj said that this version looked good); result-number checks passed; **PDF built again with the corrections** (29 Nov, 24 pages, local only; replaces the 23-page version), approved by Yuvraj, but not ready to submit yet; the rules on AI help, the file format and the image terms still to be checked (due **Mon 30 Nov 23:59**) |
| 7. Satellite mode back in (optional) | Archived mode as a second image type | only if time allows |

Archived history: phases 1a–1e (satellite labeller, 22–26 Oct) are in
`changes.md` and `archive/satellite/`.

## Requirements check (29 Nov 2026)

All of the professor's requirements, checked against the **code** and saved results.
Sources: the brief, the exam-project rules email, and the scope email of 28 Nov.

**The brief**

| Requirement | Status | How (phase) |
|---|---|---|
| Web application that makes labelling faster and easier with vision models | **met**; the size of the saving has limits (Phase 5 §4) | 1–4 |
| Users can upload images and label them | **met** | 1, 4e, 4i, 4l |
| At least one model helps during annotation, inside the app | **met** (three models) | 3, 4 |
| Annotations are saved and can be exported | **met** (saved at once; seven export formats) | 1, 2, 4f |
| Evidence: model quality **and** effort saved | **met**; small studies with one participant | 5, 5c |
| Justify features, models and stack | **written** (§1–10); submitted 29 Nov | 6 |

**The rules**

| Rule | Status | Evidence |
|---|---|---|
| Open-source libraries as building blocks | **followed** | `requirements.txt`; the professor confirmed Ultralytics (25 Nov) |
| Pretrained models are downloaded, run in our own code and cited | **followed** | `app/models.py`; `README.md` credits |
| No finished tool configured, adapted or wrapped | **followed** | Canvas, editing, storage, export and the AI workflow are Kontur's own code; no annotation tool is used |
| No hosted AI services | **followed** | No AI service is called in `app/`; images are processed on the computer. The internet is used for model downloads and Google Fonts |

The emails do not say whether AI help with **writing** code or the report is allowed or
must be declared. AI help was used for both, so Yuvraj needs to check this with the
professor or in the course rules.

**The scope email (28 Nov)**

| Requirement | Status | Notes |
|---|---|---|
| Any image domain; no assumed dataset | **met, with limits** | No fixed dataset. Tested on everyday photos, medical images and dragon fruit photos, not on every domain. Special TIFFs are converted and work in the app test (Phase 4l); some file types are not supported (below). The interface says "images" |
| User-defined labels per project | **met** | Users can add, rename and delete labels in each project (a label in use cannot be deleted). New projects start empty |
| Labels not hard-coded in the source code | **met; the optional shortcuts could be questioned** | No code uses a fixed list of label names. But `app/detector_groups.json` contains COCO's 80 names, to group optional shortcuts. Labels work without it. A few names also appear as examples in comments and messages |
| AI helps with new image types and new classes | **met, with limits** | MobileSAM can outline objects without knowing their class, but needs a clear prompt. YOLOE can search for any typed label, but many guesses are wrong (28% of polyp boxes were right). Neither learns from the user |

**Submitted on 29 Nov** (Yuvraj). Bugs were fixed on 30 Nov (`changes.md`, "Bug fixes
after submission"). The rest of this section, including the checklist, shows the state
before the submission.

**The app was final on 29 Nov.** Yuvraj confirmed that everything works, and no more app
changes are planned. The report describes this version.

**Submission checklist** (from the professor; due Monday 30 Nov, 23:59)

| # | What | Status | Still to do |
|---|---|---|---|
| 1 | **Report** (Moodle): problem and users, features, architecture, models and any fine-tuning, evaluation with failure cases, limits, references | sections 1–10 written; §1–5 rewritten; Yuvraj said that the earlier version looked good; evaluation written (§6–8), with failure cases (7.6); result-number checks passed; corrected PDF built (29 Nov, 24 pages) and approved by Yuvraj; links added and PDF built again the same evening (new version not reviewed by him yet); not submitted yet | check the rules on AI help, the file format and the image terms; submit |
| 2 | **Source code** (link): README with setup and usage | written | test it with a fresh copy |
| | ... runs with one command (e.g. `docker compose up`) | works on two Windows computers, with an installed and with a downloaded Python 3.11 (with the fixed OpenCV version); all three models load | use the app and start it a second time on the second laptop; a new clone of the final version. Docker is the professor's example, not a requirement; it would be extra if there is time |
| | ... scripts to reproduce the evaluation | notebooks 01, 01b, 02, 03 and 05, the script 06 (failure cases), plus the study data; order now in the README | none for these; notebook 04 cannot be reproduced (training not finished) and the report does not use it |
| 3 | **Demo video** (Moodle): upload, AI-assisted labelling, correction, export | recorded by Yuvraj (29 Nov, local only); not reviewed by Claude | check that it shows an AI label being corrected; upload it to Moodle |
| 4 | **Exported annotation** (link): one dataset labelled with Kontur, in a standard format with its images | exported (29 Nov: 6 images, 9 outlines) and shared on [Google Drive](https://drive.google.com/drive/folders/1xDF5nAjzztzUKcuEg29C6LKl2V05P5n1?usp=sharing); the folder opens without signing in. Its files are valid, but the check found problems with two potted plant labels (`changes.md`, Phase 6) | decide whether to fix those labels; submit the link and keep the Kontur project |

**Work left, apart from the report and the checklist above** (items 1, 2, 3 and 5 are done)

| # | Item | Why | Needed? |
|---|---|---|---|
| 1 | **Update GitHub** | The updates of 29 Nov add Phases 4k–4o (second search, TIFF fix, new wording, browser fix, `run.py`, Auto and label colours), the fixed OpenCV version, the new results, the failure-case analysis (5d) and the updated docs; approved by Yuvraj | **done** with this update |
| 2 | **TIFF upload bug** | **Fixed, and works in the app test** (Phase 4l §4) | **done** |
| 3 | **Test Accept all** with guesses | **Works in Yuvraj's test** (29 Nov): guesses must be accepted one by one. The log does not show a test with a known and a new label together, but the code skips all guesses the same way | **done**; mixed labels optional |
| 4 | **Test a fresh install** with `run.py` | Works: finding Python 3.11, new environment, package install, first start, and loading all three models. On a second laptop, also: downloading the official Python 3.11.9, and the fixed OpenCV version. No log or output from a fresh install shows the app being used or a second start, and the final version has not been tested in a new clone | recommended: a last check from the GitHub link |
| 5 | **Say "images" instead of "photos"** in the app | **Changed** (Phase 4l). Yuvraj found "photo" only in the export window; after Phase 4m, he confirmed that it is fixed | **done** |
| 6 | **Remove the stored COCO names** (`detector_groups.json`) | Leaves no stored label list to question; the 80 shortcuts would still come from the model, but all under "Other" | optional; Yuvraj decides |
| 7 | Training B/C and notebook 04 | Extra experiment; using pretrained models is allowed | optional |

Not supported: PDF, HEIC and DICOM files (convert them to images first), and
multi-page TIFFs (only the first page is used). 16-bit greyscale TIFFs can be saved as
PNG, but how they look and how well the AI works on them is not tested.

---

## Phase 1 — Manual annotation core

**Goal.** A tool that works with no AI at all. It is the manual baseline the AI is
measured against in Phase 5, so it must be a fair, usable tool, not a
deliberately clumsy one.

**Features.**
- Upload one or many images (drag-and-drop or file picker); list them; open one.
- **Box** tool (drag) and **polygon** tool (click points; Enter, or a click on the
  first point, closes it).
- A class list per project (add classes in the UI); number keys 1–9 pick a class.
- Select, recolour (change class) and delete annotations.
- Undo (Ctrl+Z).
- Zoom (wheel) and pan (drag with the right button, or Space + drag).
- Every change is saved to the server immediately.
- **The interaction log from day one:** every click, key, tool use and per-image
  time goes to the project's `logs/events.jsonl`, tagged with the session's mode
  (manual or assisted). Phase 5 depends on it.

**Done when.** Upload an image, label it fully by hand, restart the server, and
the labels are still there and export correctly.

## Phase 2 — Export

COCO JSON (boxes + polygon segmentation), YOLO detection txt + `data.yaml`, and
PNG masks (class index per pixel), all in one zip.

**Done when.** `pycocotools` loads the exported JSON, and a YOLO txt line
re-projects onto the drawn box.

## Phase 3 — AI assist: click-to-segment

One left-click on an object → MobileSAM returns a mask → it is shown as a dashed
proposal polygon. More left-clicks add to it; right-clicks remove. Enter accepts it
with the current class; Esc discards it. A drawn box can also be the prompt.

**Speed.** The image encoder runs once when an image opens, and its embedding is
cached; each click then runs only the light decoder.

## Phase 4 — AI assist: auto-suggest

On demand (a button or key), YOLO11n proposes boxes for the 80 COCO classes, shown
dashed. Accept or reject each with one key. Accepting can also run SAM with the box
as prompt, giving a polygon. A confidence slider controls what is shown.

## Phase 5 — Evaluation (graded deliverable)

Two separate questions, measured separately, on a COCO val2017 subset (about 100
images, with exact masks and boxes).

**(a) How good are the models?** These are automated scripts that Yuvraj runs.
- **SAM, click-to-segment:** the standard interactive-segmentation protocol.
  - The first simulated click goes at the point inside the object farthest from
    its edge. Each next click goes at the centre of the largest error region:
    positive where the object is missed, negative where it spills over.
  - Report mean IoU after 1, 3 and 5 clicks, and NoC@85 / NoC@90: the clicks
    needed to reach 85% / 90% IoU.
  - Also report IoU when SAM is prompted with the ground-truth box.
- **YOLO, auto-suggest:** COCO mAP@0.5 and mAP@[.5:.95] with `pycocotools`, plus
  precision and recall at the confidence the UI uses.

**(b) How much effort does it save?** These are real labelling sessions in the app.
- Split the subset into two halves. Label half A in manual mode and half B in
  assisted mode. Ideally a second person does A assisted first, then B manual,
  which would help balance practice and image difficulty. (Not done: there was one
  person, manual first, so practice may have favoured assisted.)
- From the log, per object: seconds, clicks, and the IoU of the final annotation
  against ground truth. That way faster is never bought with worse.
- Supporting number: polygon vertices in the ground truth (≈ clicks to trace by
  hand) against NoC from (a).

**Done when.** Both tables exist, the protocol is written down, and the result is
reported honestly, including where the AI is slower or wrong.

## Phase 6 — Report and submission

Justify every feature, model and technology: what problem it solves and why this
choice. Use `changes.md` for the issues-and-fixes material, the Phase 5 tables as
results, and credits for every pretrained model and library.

## Open questions

1. Report length and format, and whether a live demo is expected: unknown.
2. Solo or team: assumed solo.
