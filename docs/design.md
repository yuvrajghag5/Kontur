# Design

What is being built, for whom, and why. The *why* behind the decisions.
For the tools see `tech.md`; for how the pieces fit see `architecture.md`.

> **29 Nov 2026:** the annotator (named **Kontur**) is built and evaluated, on
> everyday photos and on a new domain (medical images). Decisions 1–6 and 9–19
> apply to it. Decisions 7–8 belong to the archived satellite mode
> (`archive/satellite/`, local only, not in the public repository) and are kept
> as history.

## The problem

Labelling images for computer vision is slow, repetitive work. Drawing a careful
polygon around one object takes dozens of clicks; a dataset has thousands of
objects. Most of that effort goes on things a pretrained model can already
roughly see — the outline of a car, the position of a person.

## Who it is for

Someone building a small, custom dataset — a student, a researcher, a small
team — who needs boxes or masks on a few hundred to a few thousand images of any
kind, with their own labels, on an ordinary laptop (no GPU needed) and without a
cloud budget.

## The idea

**The human decides, the model draws.** The user's job shifts from tracing
outlines to pointing at objects and approving or correcting what the model
proposes. Every suggestion stays editable, so the model never has the final say.

## Constraints

| Constraint | Source | Consequence |
|---|---|---|
| **Must not fork or wrap existing annotation tools** (CVAT, Label Studio, VIA, LabelMe, Roboflow, etc.) | The brief | The canvas, shape editing, storage and export are written from scratch. This is a deliberate choice forced by the rules, not reinventing the wheel by accident. |
| Pretrained models and libraries allowed **if cited** | The brief | Models are used pretrained; every one is cited in README and report. |
| AI must be **integrated**, not a separate script | The brief | Models run behind the app's own API and respond to clicks live. |
| Must **prove** it helps | The brief | Interaction logging is built in from Phase 1; evaluation is its own phase. |
| **No hosted AI services**; models must run in our own code | Rules email | All three models run in Kontur's own server process. |
| **General-purpose:** any image domain, user-defined labels that are not hard-coded, and AI that helps with new images and labels | Scope email, 28 Nov | Decisions 15 and 16; every project has its own labels; tested on medical images. `phase.md`, "Requirements check", lists what is met and the remaining gaps. |
| 4 GB GPU (RTX 3050) | Hardware | Only small model variants. See `tech.md`. |
| Runs locally | Practical | No cloud account needed by the marker; no image leaves the machine. |

## Key decisions and trade-offs

### 1. Two kinds of assistance, not one

- **Click-to-segment** (promptable segmentation) helps with *any* object, even
  classes the model has never been trained on. It saves the most clicks on
  polygons.
- **Auto-suggest** (detection) saves the user from even pointing. YOLO11n suggests
  only the classes it was trained on. YOLOE can look for any label the user types,
  but is less reliable on unfamiliar ones (decision 16).

Together they cover both cases: many objects get proposed automatically; anything
missed can be outlined by clicking it or dragging a box around it. Either alone
leaves an obvious gap.

*Trade-off:* the models compete for memory and time. All are small variants
(MobileSAM, YOLO11n, YOLOE-11s) that run on a CPU, one at a time.

### 2. A real manual mode, not a strawman

The effort-saved number is only meaningful if the manual baseline is a fair,
usable tool (shortcuts, undo, polygon editing). The comparison is the same tool
with AI on versus off — so the only difference measured is the AI.

### 3. Logging built in from the start

Time and clicks are recorded per image and per object from Phase 1. Evaluation
then reads from the log rather than from a stopwatch, which is more accurate and
repeatable.

*Trade-off:* a little extra work early; saves redoing the manual baseline later.

### 4. Suggestions are visibly different from accepted labels

Proposed shapes are drawn dashed and must be accepted. This prevents unchecked
model output silently entering the dataset — the main risk of AI-assisted
labelling is that people stop looking.

### 5. Standard export formats

Standard formats (the first were COCO JSON, YOLO txt and PNG masks; decision 14
lists how the user now picks), so the output trains real models without
conversion. "Usable output" in the brief means usable by other tools.

### 6. Browser front end, Python back end

The models are Python; the annotation surface needs to be interactive and
visual. A browser canvas is the most direct way to draw and edit shapes, and a
Python API keeps the models where their libraries are.

### 7. Optional: satellite imagery (Phase 7, optional)

The same tool could label Sentinel-2 imagery for the Deep Learning course
project. Not part of the core design until the lecturer confirms it fits the
brief, and it must not delay the core phases.

### 8. The first assist is a measuring instrument, not a model

For satellite land cover, the selection was already good (one click caught
357,547 of 360,000 px on Arabia). What held the user up was deciding *which
class* a zone is. So the first AI assistance proposes a class from three standard
spectral indices, summarised over the whole year, and shows the numbers. It never
assigns, and says "borderline" or "mixed selection" rather than inventing
confidence. It reads only the image already on screen and is a fixed formula, so
labels made with it remain self-made: a ruler, not a labeller.

Every assignment logs whether the human agreed with the suggestion. Together with
the earlier manual-only log, that gives a manual-versus-assisted comparison
measured on real work.

### 9. Photos first, satellite archived (17 Nov 2026)

The brief asks for an *image* annotation platform where *computer vision models*
help, with uploads, standard exports and measurable evidence. Ordinary photos fit
all four directly. The October satellite tool did not:

- It had no upload and no standard export.
- Its assistance was a fixed index formula, not a model.
- Its evidence could not be scored: its only "manual" data was 56 early labels,
  and the masks were later deleted.

So the photo annotator comes first. The satellite tool is kept intact and may
return as a second image type.

### 10. Evidence on COCO, measured two separate ways

(A new domain was added on 28 Nov: decision 16.)

- **Model quality.** Measured automatically against exact ground truth, using the
  standard protocols:
  - for SAM: IoU after k simulated clicks, and the clicks needed to reach 85% and
    90% IoU;
  - for YOLO: COCO mAP.
- **Effort saved.** Measured on real labelling sessions in the same app, manual
  versus assisted mode. Time and clicks per object come from the log, and the
  quality of each final annotation is scored against COCO ground truth, so that
  "faster" is never bought with "worse".

The two measurements answer different questions, and neither stands in for the
other.

### 11. Projects, and a fixed order to start one (Phase 4d)

A real dataset is labelled over many sessions, and one person often has several.
So the app opens on a **home page of projects**, and a new project follows one
order: **name and type → classes → images → labelling** (the type was added in
Phase 4i: decision 17).

- **Classes come before images** on purpose: the detectors only ever suggest the
  project's classes (decision from Phase 4b), so the AI is set up before the
  first image opens.
- **Each card shows progress** (images labelled out of total), so the home page
  answers "where was I?".
- **Delete first moves a project to the Trash**, so a misclick costs nothing. The
  Trash page (Phase 4j) can restore it. Only **Delete forever** and **Empty trash**
  erase it, after a confirmation.

*Trade-off:* one project open at a time. That is fine for a single-user local tool.

### 12. A name and a look that say what the tool does (Phase 4e)

**Kontur** is German for *outline*, which is what the model draws. The headline
says the whole idea in three lines: *Point at it. The model traces it. You decide.*
The home page shows it as a looping demo (click → trace → save) rather than
explaining it in text.

### 13. Motion only where it carries meaning (Phase 4e)

The colour rule (yellow = the AI proposes, cobalt = you decided) is extended to
motion: **anything the AI proposes moves** (marching dashed edges on suggestions
and on an open outline), **saved labels stand still**. Unsaved model output can
therefore be told apart from accepted labels at a glance, the risk the pilot
study showed ("Accept all" let wrong outlines in). Other motion is short and
functional: cards enter, dialogs open, a drop zone appears. With the system
"reduce motion" setting on, all of it is off.

### 14. Export: the user picks the formats (Phase 4f)

Different tools read different formats, so the export asks rather than dumping
everything. Each format says what it holds and what it is for, and the dialog
warns before a choice drops something (outline formats skip boxes; YOLO without
photos cannot train).

**Labels are exported as separate files, not drawn on the images.** A model
trains on the clean photo plus the label as numbers. Boxes burned into the
pixels would teach it the coloured rectangles and could never be edited. Drawn-on
images are still offered, marked "for viewing, not training".

### 15. No built-in label list in the code (Phase 4g)

Kontur has to work for any kind of image, so **each project has its own labels,
typed by the user**. YOLO11n's names are only optional shortcuts. The app reads
them from the model file. Their groups come from a data file built from COCO's own
categories (`app/detector_groups.json`). It contains COCO's 80 names, but only
groups the optional shortcuts: without it, they would all be listed under "Other",
and typed labels would still work. Label names in comments and messages are only
examples.

*Trade-off:* there is no synonym list any more. YOLO11n no longer understands
"table" as "dining table"; YOLOE can still look for "table".

### 16. Help with new labels, shown as guesses (Phase 4h)

On medical images, every YOLOE score for "polyp" was below 0.05, so the app showed
nothing, although the top box was a polyp in 43 of the 58 images where YOLOE
returned a box. The decoy names made it worse. So:

- **Decoys are used only when at least one label is a name YOLO11n knows.**
- **For each label YOLO11n does not know, YOLOE offers up to 3 best guesses.** They
  look different (dotted, marked "guess"), and Accept all never accepts them.
- **Known and new labels together: two searches (Phase 4k).** Each possible box
  keeps only its best-scoring name, so other labels or decoys can hide every box of
  a new label. YOLOE therefore also searches for the new labels alone. Nothing
  guards that search against wrong names, so all its boxes are guesses, whatever
  their score. Known labels keep their decoys in the first search. *Trade-off:*
  slower suggestions, and possible wrong guesses on images without the new object.
  On 100 medical images, "bicycle" + "polyp" gave the same polyp results as "polyp"
  alone and no false bicycle boxes, but took a median of 0.91 s per image
  (`changes.md`, Phase 4k §5). How often wrong guesses appear when the object is
  absent is not measured.

*Trade-off* (measured with "polyp" as the only label): the app now finds 73% of
the polyps, but only 28% of the boxes it shows are polyps. The user has to check each guess. Kontur does **not** learn from
the user's labels.

### 17. The project's type decides the tools (Phase 4i)

A new project asks what will be labelled, **Boxes** or **Outlines**, and shows only
the tools for that type. In a Boxes project the AI also saves boxes. Older projects
and the study folders have no type and keep every tool, so nothing already
measured changes.

### 18. Special TIFFs are converted, and one bad file never stops the rest (Phase 4l)

A tool for any image domain also has to handle print files (CMYK, LAB) and scientific
images (32-bit numbers), but PNG cannot hold them. Kontur makes a copy that can be
shown: colour images become RGB, and numbers become grey, from the lowest value (black)
to the highest (white). If an image still cannot be read or saved, only that file is
rejected.

*Trade-off:* the stored copy loses the original 32-bit numbers, and each image is
scaled separately. That works for drawing outlines by eye, but not for measuring
values, so users should keep their original files.

### 19. Auto chooses the model for each label (Phase 4o)

Users think in labels, not in models. Before, someone with *bicycle* and *dragon
fruit* had to know that only YOLOE covers both, and gave up YOLO11n's better results
for *bicycle*. **Auto**, now the default, gives each label to the model that suits it
and shows the results together. It also says which model was used, so the choice is
not hidden. The two single models can still be chosen.

*Trade-off:* with both kinds of label, both models run, which is slower. Boxes from
different models can overlap. Kontur keeps both: one model's mistake could otherwise
hide the other's correct box. The user decides.

## What is deliberately out of scope

- Multi-user accounts, permissions, review workflows.
- Video annotation and object tracking.
- Training or fine-tuning models inside the app (possible later stretch goal:
  active learning).
- Cloud deployment.
