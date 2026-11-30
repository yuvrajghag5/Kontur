# Kontur: an AI-assisted image annotation tool

**AI Vision, exam project**  
M.Sc. Applied Data Science & AI, SRH, 3rd semester, WS 2026/27  
Student: Yuvraj  
Examiner: Prof. Binh Vu  
Submitted: 30 November 2026  
Source code: https://github.com/yuvrajghag5/Kontur  
Annotated dataset: https://drive.google.com/drive/folders/1xDF5nAjzztzUKcuEg29C6LKl2V05P5n1?usp=sharing  
Models (Hugging Face): none of our own; the pretrained models are linked in section 4

---

## Abstract

Labelling images for computer vision is slow, especially when each object needs an
exact outline. **Kontur** is a local web app in which users choose their own images and
labels and draw boxes or outlines. MobileSAM turns a click or a box into an outline.
YOLO11n suggests objects from 80 known classes, and YOLOE looks for any label the user
types. By default, *Auto* chooses between these two detectors for each label. The user
decides what to save and can export the labels in standard formats.

We tested the models on COCO photos and, as a new domain, on medical images of polyps.
MobileSAM's mean IoU rose from 0.57 after one click to 0.77 after five on COCO, and from
0.36 to 0.81 on polyps. In our main labelling study, AI assistance reduced the actions
per found object by about 90%. It was also 2.1× faster per found object, but only 1.2×
without a timing rule that we added after seeing the data. More objects were found (80%
against 71%), but the outlines were slightly less exact (IoU 0.78 against 0.82), and
there were more wrong labels (6 against 4). The study was small and did not use AI
outline. Manual labelling always came first, and the only participant had built Kontur.

At the default setting, YOLO11n found 80% of large COCO objects but only 18% of small
ones. At that setting, YOLOE first showed no polyps. After we added "best guesses", the
boxes shown covered 73% of the polyps, but only 28% of those boxes were right. The guesses
were designed and tested on the same images. Auto was added later, and its accuracy has
not been measured. AI can do much of the drawing, but people still need to check its
work and look for missed objects. Kontur does not learn from the user's labels.

---

## 1. Introduction

### 1.1 Problem, users and idea

Computer vision models learn from labelled images, but labelling is slow. A box needs
one drag of the mouse, while an outline needs many clicks. In our main study, labelling
by hand took about 40 actions (clicks and key presses) and 21 seconds for each object
that was labelled correctly (7.3). A dataset can need thousands of objects.

Kontur is for a student, a researcher or a small team who needs a **small, custom
dataset** and wants to label it on an ordinary laptop without a cloud account. It is
built for one person at a time and has no team features. **Users choose their own images
and labels**, such as *cup*, *dragon fruit* or *polyp*. We tested Kontur on everyday
photos, medical images and a few dragon fruit photos, not on every kind of image.

**The human decides, the model draws.** The user can click an object, and MobileSAM [1]
finds its outline. Or YOLO11n [3] or YOLOE [4] suggests boxes for the user's labels.
Proposals look different from saved labels, and saved labels can be edited or deleted.
Mistakes are still possible, especially when many suggestions are accepted at once
(8.2). *Kontur* is German for *outline*.

### 1.2 How the requirements are met

| Requirement (brief, exam rules and scope email) | How Kontur meets it | Section |
|---|---|---|
| Upload and label images; save and export labels | Image and folder upload; boxes and outlines; labels saved on the server; seven export formats | 2, 3 |
| At least one model helps **inside** the app | MobileSAM outlines objects; YOLO11n and YOLOE suggest them | 3.3–3.5 |
| Evidence of model quality **and** effort saved | Tests on COCO and medical images; timed manual and assisted labelling | 6–8 |
| Justify features, models and technology | The problem each feature solves, and why we chose each model and technology | 3–5 |
| Cite pretrained models and libraries; run models in our own code, without hosted AI services | All are cited. The three models run in Kontur's own server; images are not sent to an AI service | 4, 5, References |
| Do not fork or wrap an annotation tool | Canvas, editing, storage and export are Kontur's own code | 5 |
| Work with any image domain | Users choose their own images; special TIFFs are converted. Not every domain was tested, and some file types are not supported | 5.2, 8.4 |
| Labels defined by the user, not hard-coded | Projects start empty. Optional shortcuts come from YOLO11n's model file; a data file with COCO's names only groups them | 3.5 |
| AI still helps with new images and classes | SAM does not need class names, and YOLOE looks for typed labels. Both have limits: most polyp boxes shown were wrong | 3.5, 7.4–7.5 |

---

## 2. Kontur at a glance

### 2.1 What the user sees

One command, `python run.py`, sets up Kontur the first time and starts its server. The
user then opens the app in a browser. The script is written to start with any Python
from version 3.8 and to set up a separate Python 3.11. If Python 3.11 is missing on
Windows, it downloads the official version; this worked on a second laptop (8.4). The
first run needs the internet for the packages and models.

The **Projects page** (Figure 1) is the first page. Below its introduction, it shows each
project's images, labels and progress. The **workspace** (Figure 2) has the images on the
left, the open image in the middle, and
the labels and suggestions on the right. The user switches between **Manual** mode (no
AI) and **Assisted** mode. Deleted projects go to the Trash page, where they can be
restored or deleted for good.

![The Projects page](figures/figure1_projects.png)

*Figure 1: the top of the Projects page. The project list starts below the introduction.
The page says that nothing is saved until the user accepts it, but starting another
object with the AI tool also saves the open proposal (3.3).*

![The workspace in Assisted mode](figures/figure2_workspace.png)

*Figure 2: the workspace of a Boxes project in Assisted mode, after four suggestions
were accepted. They are now saved as "person" boxes in the label's colour. The panel on
the right shows that Auto used YOLO11n to look for "person" and ignored the bus, which
is not one of the project's labels. The panel says "0 found" because its count goes down
as suggestions are accepted. Photo: sample image from Ultralytics [3].*

### 2.2 How it is built

![Kontur's architecture, with its AI tool and suggestion paths](figures/figure3_architecture.png)

*Figure 3: Kontur's architecture and the two ways the AI helps. All models run in Kontur's own server.*

When a shape is finished, accepted or changed, the server saves it at once. Saved labels
are still there after the browser is closed, but an unfinished shape or unsaved AI
proposal is lost. Both are also lost if the user changes image or switches to another
tool. The models run behind the app's own API, so they are part of the app, not a
separate script.

**How the AI fits in.** The browser does not run any models. It uses Kontur's own API:

- **AI outline / AI box:** opening an image in Assisted mode prepares it for MobileSAM
  (`/api/ai/prepare`). Each click or box goes to `/api/ai/segment`. MobileSAM makes a
  mask, and OpenCV turns it into an outline. The browser shows this outline, or the
  smallest box around it in a Boxes project, as an unsaved proposal.
- **Suggestions:** `/api/ai/detect` runs YOLO11n, YOLOE or both and returns boxes. When
  the user accepts one, a Boxes project saves the box. An Outlines project first sends
  the box to `/api/ai/segment`, then saves the outline (or the box if SAM cannot make
  an outline).

Labels are saved in SQLite through `/api/annotations`. Export reads them from there.

### 2.3 Example: one project, start to finish

This is an example, not a measured result. The user creates an **Outlines** project with
the labels *cup*, *keyboard* and *stapler*, adds a folder of images and switches to
Assisted mode. **Auto** uses YOLO11n for *cup* and *keyboard*, and YOLOE for *stapler*.
The user presses **A**, checks and accepts the correct boxes, including one stapler
guess, and rejects a wrong guess. MobileSAM turns the accepted boxes into outlines. For
a cup that was missed, the user clicks it, adds its handle with **Shift+click** and
saves it with **Enter**. The user then corrects one outline in **Edit** mode and exports
the dataset as COCO JSON with its images.

---

## 3. Features, and the problem each one solves

This section describes the final app. Section 6.6 says which version each test used.

### 3.1 Projects with a type

**Problem.** Users may label several datasets over several sessions. Kontur must also
know what to save and what the AI should look for.

**Solution.** Every new project follows the same order: **name and type → labels →
images → labelling**. A **Boxes** project has the tools Edit, Box and AI box; an
**Outlines** project has Edit, Outline and AI outline. **Why:** the type comes first
because it decides the tools and what the AI saves. Labels come before images because
the detectors only suggest the project's labels. Older projects, including the study
data, have no type and keep every tool. Project types were added after the studies.

### 3.2 A fair manual mode

**Problem.** A poor manual tool would make the AI look better than it is.

**Solution.** Manual mode is a complete tool without AI. Users can draw boxes or
outlines, depending on the project type. They can edit, delete, undo, zoom and pan, use
keyboard shortcuts, and get a warning about likely duplicates. **Why:** both modes share
the same labelling tools, so the manual half does not use a weaker tool. **But AI was not
the only difference in our studies:** the two halves used different images, and manual
always came first (8.4).

### 3.3 AI outline and AI box

**Problem.** Tracing outlines by hand takes many clicks.

**Solution.** The user presses **A** and clicks an object or drags a box around it.
MobileSAM shows an outline or, in a Boxes project, the smallest box around it. Either
action starts a **new** object and first saves the open proposal, so users should check
it before starting the next object. **Shift+click** adds a missing part and
**right-click** removes a wrong one. **Enter** saves, **Esc** discards, and **Backspace**
takes back the last click (or the box).

**Why this way.**
- **SAM does not need class names.** It was trained on 1.1 billion masks without them
  [2], so it can be used on new kinds of objects. It is not always right: on polyps, one
  click was often not enough, while a box or more clicks worked much better (7.4).
- **The slow encoder runs once** when an image is opened in Assisted mode. Each click or
  box then runs only the fast decoder while that image stays prepared. The medians on our
  CPU were 0.83 s for the encoder and 0.07 s per click.
- **One click can have several meanings**, such as a shirt or a whole person. SAM
  therefore gives three masks, and Kontur keeps the one SAM scores highest [2].
- **The result can be edited.** OpenCV traces the mask's largest part, and the
  Douglas–Peucker algorithm [13] simplifies the outline. Holes are ignored.
- **Manual tools do not need the models**, so they still work if a model cannot load.

### 3.4 Suggestions and Auto

**Problem.** With AI outline, the user still has to find every object.

**Solution.** In Assisted mode, a detector looks for the project's labels when an image
opens, unless the user switches this off. Normal suggestions are dashed yellow boxes
with a score. With the AI tool selected (**A**), clicking one on the image accepts it.
Right-clicking rejects it, unless a proposal is open: then it removes part of the
proposal. The buttons in the Suggestions panel work with any tool. In an Outlines
project, SAM turns an accepted box into an outline; if it cannot, the box is saved. A
Boxes project saves the detector's box. **Accept all** accepts every normal suggestion
shown, but never best guesses. The confidence slider (35% by default) only filters
suggestions the model has already found, starting at 15%. It does not change the
guesses.

By default, **Auto** chooses a model for each label and shows which one it used:

| The project's labels | What Auto uses |
|---|---|
| All known to YOLO11n, such as *cup* and *keyboard* | YOLO11n |
| All new to YOLO11n, such as *stapler* and *dragon fruit* | YOLOE |
| Both kinds, such as *bicycle* and *dragon fruit* | Both; the results are shown together |

If two labels match the same YOLO11n name, such as *cup* and *cups*, YOLOE looks for the
second one. If one model fails, the other's results are still shown. If YOLO11n cannot
load, YOLOE looks for every label. Users can also choose one model themselves. **Why:**
users should not need to know which model knows which label. Overlapping boxes from
different models are both kept, so that one model's mistake cannot hide the other's
correct box.

### 3.5 User-defined labels, decoys and best guesses

**Problem.** A general-purpose tool must not choose the labels, and users need to know
which model can look for them.

**Labels.** Projects start empty, and users type their own labels. The code has no fixed
list of labels. YOLO11n's names, read from its model file, are optional shortcuts; a data
file with COCO's names only groups them. Badges show which model can look for each label:
**E** for YOLOE (any text) and **11n** if YOLO11n knows the name. A badge does not mean
that the object will be found. Objects outside the project's labels are not suggested,
but may be listed as ignored.

**Decoys.** YOLOE gives each box the best match from the names it receives. With only a
few names, it might call a dog a *chair*. Extra names, called decoys, can prevent this.
If YOLOE runs alone and at least one label is known to YOLO11n, the decoys are the YOLO11n
names that match none of the user's labels. If Auto needs both models, all YOLO11n names
are decoys for YOLOE. **If all labels are new, there are no decoys**, because in the
medical test they made correct polyp boxes disappear (7.4).

**Best guesses.** YOLOE's score can be very low for a new label even when its box is
right. For each label YOLO11n does not know, Kontur therefore shows up to three dotted
boxes marked "guess". Each must be accepted separately. If all labels are new, guesses
are the best boxes below 15%. If new labels are searched together with other names,
those names can hide them. Kontur then **searches again for the new labels alone**. Every
box it adds from this search is a guess, even with a high score, because there are no
other names to prevent wrong matches. Boxes that repeat a first-search suggestion are
removed.

**Why, and limits.** The medical test led to best guesses and to turning decoys off when
all labels are new. The second search came from an ordinary project with *bicycle* and
*dragon fruit*, where no guesses appeared. Later tests **check that fix, not how accurate
guesses are** (7.5). Only 28% of the polyp boxes shown were right, and the second search
takes extra time. **Kontur does not learn from the user's labels.**

### 3.6 Proposals look different from saved labels

**Problem.** Users may trust the AI too much (*automation bias* [14]). In our pilot
study, two wrong "person" labels were saved with *Accept all*; one mostly covered a
backpack (8.2).

**Solution.** Normal suggestions are yellow with a moving dashed edge; guesses have a
dotted edge and the word "guess". An unsaved AI outline or box has a **moving white
dashed edge** and a light fill in its label's colour. Saved labels use their label's
colour, and their edges do not move. With the AI tool selected, the edge of the
suggestion under the mouse becomes solid and stops moving. The same happens when the
mouse is over a suggestion in the panel. Movement also stops if the operating system is
set to reduce motion. **Why:** users should see what is not saved yet. We added the
moving edges *after* both studies and have **not tested whether they make users check
more carefully**.

### 3.7 Export

**Problem.** Different training tools need different formats.

**Solution.** The user chooses one or more formats and downloads one zip. Images are
included by default:

| Format | Holds |
|---|---|
| COCO JSON [7]; CSV | Boxes and outlines |
| YOLO detection; Pascal VOC XML [12] | Boxes (including the bounding boxes of outlines) |
| YOLO segmentation; PNG masks | Outlines only (box labels are left out, with a warning) |
| Images with labels drawn | Pictures for checking, **not for training** |

**Why:** the training formats keep labels separate from the images. Otherwise, a model
could learn the drawn lines instead of the objects. Each YOLO format has its own images
and labels when the images are included, because Ultralytics replaces `images/` with
`labels/` to find an image's labels. Both YOLO formats use the same images for training
and validation, so users must split them first (8.4). An earlier export used another
folder for outlines, so Ultralytics would not have found them.

### 3.8 The interaction log

**Problem.** The brief asks for evidence that AI saves effort.

**Solution.** Each project logs events such as clicks on the image, main key presses,
changes to labels, accepted and rejected suggestions, and model times. Events from the
browser also record the mode. The log does not contain everything; for example, it does
not save the position of every suggestion. **Why:** active time and actions can be
calculated again from the same data. But a log is not automatically right: we had to fix
actions that were not counted and time that was counted twice (6.3).

### 3.9 The models take turns

During the effort study, YOLOE took up to 5.3 s and SAM's encoder up to 10 s. They usually
took 0.19 s and 0.83 s when measured one at a time. A likely cause is that both competed
for the CPU. All models now share **one lock**, so only one runs at a time. When automatic
suggestions are on, the browser asks for them before SAM's encoding. This works in the
app, but was added **after** the study. We did not repeat the study, so we do not know how
much time it saves.

---

## 4. Model choices

In our setup, all three pretrained models run **locally on the CPU**, without further
training. The laptop has an RTX 3050 with 4 GB of memory, but the installed PyTorch only
uses the CPU. Kontur should also work on laptops without such a card, so we chose small
models. Missing model files are downloaded; `docs/tech.md` lists the files and the start of each fingerprint.

**Public model links.** Kontur does not use a model of our own, so there is none to
share. These public files are exact copies of the ones Kontur uses: their SHA-256
fingerprints match (checked on 29 November 2026).

- **MobileSAM** (`mobile_sam.pt`): https://huggingface.co/dhkim2810/MobileSAM
- **YOLO11n** (`yolo11n.pt`): https://huggingface.co/Ultralytics/YOLO11
- **YOLOE-11s** (`yoloe-11s-seg.pt`): https://huggingface.co/jameslahm/yoloe
- **All four files**, including YOLOE's text encoder (`mobileclip_blt.ts`; we found no
  exact copy of it on Hugging Face): https://github.com/ultralytics/assets/releases/tag/v8.4.0

We also prepared an **optional experiment** to train YOLO11n from scratch and to
fine-tune it. Training was stopped before it finished. The experiment has **no results**
and is not part of the app or its evaluation.

### 4.1 MobileSAM

SAM [2] turns clicks or boxes into masks without needing class names. MobileSAM [1]
keeps its prompt decoder but replaces the largest image encoder (ViT-H, 632 million
parameters) with a TinyViT encoder [8] of about 5.8 million. It supports positive and
negative clicks and boxes. **Alternatives:** we expected SAM ViT-L and ViT-H to be too
slow for our CPU, but did not time them. SAM 2.1-tiny [5] is newer and available as a
start option, but we did not evaluate it.

### 4.2 YOLO11n

YOLO11n [3] is the smallest YOLO11 detector and is pretrained on COCO's 80 classes [7].
It was trained on COCO's 118,000 training images, so we could test it on validation
images it was not trained on. It took a median of 0.06 s per image and had a higher AP
than YOLOE in our COCO test (0.488 against 0.441). The test had only 100 images, so small
differences may come from the sample. **Limits:** it only knows its 80 classes (six of
the 12 labels in our first real project). At 35% confidence, it found only 18% of small
COCO objects (7.6).

### 4.3 YOLOE

YOLOE-11s [4] is an *open-vocabulary* detector, so it can look for names such as
*stapler* or *polyp* without new training. Its MobileCLIP text encoder [6] turns names
into numbers that can be compared with areas of the image. Its training data includes
Objects365 [9]. It took a median of 0.19 s per image for one search in the COCO test.
**Limits:** its highest *polyp* score was only 0.046, and only 28% of the polyp boxes
shown with best guesses were right. These numbers come from one kind of medical image
and one label. **Alternatives:** YOLO-World [10] also accepts text, but we chose the newer
YOLOE without comparing their quality. We expected Grounding DINO [11] to be too slow for
our CPU, but did not time it.

### 4.4 Why two detectors, and Auto

YOLO11n was faster and more accurate in our COCO test, while YOLOE can look for any label.
Neither is best for every label. With *bicycle* and *dragon fruit*, YOLO11n alone cannot
look for *dragon fruit*, while YOLOE alone would also be used for *bicycle*, which YOLO11n
knows. Auto uses both, which takes longer. **We tested the detectors separately, not
Auto**, so its accuracy with both kinds of label is not measured. We did not check YOLOE's
training data for overlap with COCO, so we do not call its COCO result zero-shot.

---

## 5. Technology stack

### 5.1 Overview

| Layer | Choice | Main reason |
|---|---|---|
| Language | Python 3.11 | Our packages are fixed to versions for Python 3.11 |
| Server | FastAPI + Uvicorn | Checks request data, supports uploads and has a page for trying the API |
| Interface | HTML, CSS, JavaScript and one main 2D canvas | Our own labelling interface, without a build step |
| Storage | SQLite + image files, one folder per project | No separate database server; projects are easy to move |
| Images and outlines | Pillow, NumPy, OpenCV | Pillow reads and converts images, NumPy scales 32-bit images, and OpenCV traces masks |
| Models | PyTorch + Ultralytics | One library loads all three models |
| Evaluation | pycocotools, NumPy, pandas, Matplotlib | Standard COCO metrics, analysis and figures |

### 5.2 Main decisions

- **Coordinates:** every tool uses the same function to turn a mouse position into image
  pixels, including zoom and movement. Labels are stored in image pixels and converted
  for export if needed. This avoids an error from our earlier satellite tool, where a
  canvas border shifted the clicks.
- **Projects:** image numbers start at 1 in every project. Requests for project data
  therefore include the project number, and the server refuses them if that project is
  no longer open. This helps prevent a late AI answer from reaching the wrong project.
  Event-log uploads, image display and export downloads are not checked this way.
- **Images:** Kontur applies EXIF rotation and stores JPEG uploads as JPEG and other
  images as PNG. CMYK and LAB TIFFs become RGB, and 32-bit images are scaled to 8-bit
  grey, so users should keep their originals. 16-bit grey images are unchanged and may
  look very dark. If one file fails, Kontur is designed to reject only that file. The app
  test covered an unreadable file, but not an error while saving. PDF, HEIC and DICOM
  files must be converted first.
- **Ultralytics** [3] is a model library, not an annotation tool. We do not use its
  automatic annotation function. Prof. Binh Vu confirmed on 25 November 2026 that
  Ultralytics is allowed. Our own code adds the click rules, Auto, decoys, best guesses,
  second search and mask outlines. Kontur and Ultralytics both use AGPL-3.0.

### 5.3 Deliberately not used

- **CVAT, Label Studio, VIA and LabelMe:** the brief does not allow existing annotation
  tools to be forked or wrapped.
- **React or Vue, Konva or Fabric.js, Streamlit or Gradio:** not needed here, or less
  suitable for our own labelling canvas. Flask would also work, but we would have to add
  request checks ourselves.
- **Hosted AI services:** not allowed by the exam rules; they would also send the user's
  images to another company.
- **Docker:** only an example in the submission checklist. `run.py` gives us one start
  command without it, but has only been tested on Windows (8.4).

---

## 6. Evaluation method

**Key results (KPIs).** These are measured results, not targets. The numbers in brackets
are the sections with the details.

| KPI | Result | What it means |
|---|---|---|
| Detection (mAP) | **0.488** | YOLO11n on 100 COCO images, against 0.441 for YOLOE. This is mAP@[0.5:0.95], called AP below (7.2) |
| Outlines (mean IoU) | **0.77** | MobileSAM on 300 COCO objects after five simulated clicks, up from 0.57 after one. Polyps: 0.81 after five (7.1, 7.4) |
| Time saved | **2.1× faster** | Per found object: 21.3 s manual, 10.0 s assisted. Only 1.2× without the timing rule added later (7.3) |
| Actions saved | **About 90%** | Per found object: 40.4 manual, 3.9 assisted (7.3) |
| Objects found | **80%** | Assisted, against 71% manual. But outline IoU was 0.78 against 0.82, with 6 wrong labels against 4 (7.3) |
| Failure case: small objects | **18% found** | YOLO11n at 35% on COCO, against 80% of large ones. For polyps, only 28% of the boxes shown were right (7.4, 7.6) |

The manual and assisted results are from the balanced study. It was small, its only
participant had built Kontur, manual always came first, and AI outline was not used (8.4).

The evaluation asks four questions: how good are the models (6.2), does the assistance
save effort and at what cost (6.3), does the AI help with a new kind of image and label
(6.4), and when does it fail (6.5)? The model tests use the app's own code
(`app/models.py`), including its mask-to-polygon step, on a laptop CPU (Intel Core
i7-12700H).

*IoU* (intersection over union) is the overlap between two shapes: 0 means none, 1 means
identical. *Precision* is the share of proposed boxes that are right. *Recall* is the
share of real objects that are found. *F1* combines both. *Average precision* (AP)
averages ten IoU limits from 0.5 to 0.95; AP50 and AP75 use only 0.5 or 0.75.

### 6.1 Data

- **COCO val2017** [7]: 100 images for the model tests, and 20 other images for each of
  the pilot and balanced studies (10 manual, 10 assisted). The three sets do not overlap,
  and 15 practice images were left out. YOLO11n was trained on *train*2017, not on these
  images.
- **Kvasir-SEG** [17]: 100 random medical images with experts' outlines of 109 polyps.
  "Polyp" is not a COCO class.

Random choices use fixed seeds (2026, and 2027 for the balanced study). We did not check
YOLOE's training data for overlap with COCO. Its COCO result shows how well it works
**with class names as text**, not that the objects or images were new to it.

### 6.2 Model quality

**MobileSAM.** Like RITM [15] and SimpleClick [16], we simulate a careful user. The first
click is at the point deepest inside the object. Each further click is at the deepest
point of the largest error: positive for a missing area, negative for background. We
record IoU after each of five clicks, and separately from the object's true box. The COCO
test uses 300 random objects of at least 16×16 pixels. **NoC@85** and **NoC@90** are the
mean numbers of clicks needed for 85% or 90% IoU. An object that never reaches the target
counts as 5, so NoC looks better than with a higher limit. It must be read with the share
that reaches the target and cannot be compared directly with published results that use
another limit, such as 20.

**Detectors.** YOLO11n knows COCO's 80 classes, and YOLOE gets their names as text. We
calculate AP with pycocotools from boxes above 1% confidence. We calculate precision,
recall and F1 at 35%, the default slider setting. A box is right if its class matches and
its IoU is at least 0.5. Up to 150 correct suggestions per detector are also sent to SAM,
and the outlines are compared with the true ones.

### 6.3 Effort study

**Task.** One participant, the author and developer of Kontur, outlined every *person,
car, bicycle, dog* and *chair* of at least 32×32 pixels. Manual mode (10 images) always
came first. Assisted mode used YOLOE on 10 other images. The **pilot** used random
images and had very different class mixes. The **balanced study**, our main study, used
four images per class (two per half) and at most five objects to label per image. The
number of objects per class still differed between its halves. **AI outline was not used
in either study.** The assisted labels were accepted YOLOE suggestions that SAM turned
into outlines. In the balanced study, missed objects on two images were also drawn by
hand.

**Measures.** An object is **found** if it has a label of the right class with an IoU of
at least 0.5. Time per found object is the total active time divided by the found
objects; time per required object is calculated in the same way. Actions are labelling
clicks, key presses and panel clicks, but not zooming or panning with the mouse. Outline
IoU is the mean for found objects. A **wrong label** matches no object of its class.
Smaller objects are optional: labelling them correctly is neither required nor wrong.

**Four rules changed or were added during the analysis.** Each fixes a measurement error,
but some were chosen after the results were known:

1. Panel clicks count as actions. Before, *Accept all* appeared as 0 clicks.
2. Results are grouped by study half, not by the logged mode. On two assisted images,
   missed objects were drawn by hand in manual mode; this is part of assisted work.
3. Time from leaving an image until returning to it is not counted, because work on other
   images during that time was already counted.
4. Results are also compared by class, because averages hid the different class mixes.

Separately, any pause over 30 s counts as 30 s. **The third rule changes the main result
a great deal**, so 7.3 also gives both studies' speed-ups without it.

### 6.4 New domain

The only label was *polyp*, except in the test of known and new labels. SAM used the same
method as on COCO, on 109 polyp regions of at least 16×16 pixels. We tested YOLOE before
the changes, with and without decoys. After the changes, we scored what the app shows:
normal suggestions from 35%, plus guesses. A box is right if its IoU is at least 0.5, and
correct boxes were also sent to SAM. *Bicycle + polyp* tested the second search. **The
result after the changes is not an independent test:** we designed the best guesses after
seeing YOLOE's results on these same 100 images.

### 6.5 Failure cases

`eval/06_failure_cases.py` uses saved results and labels and runs no model. It counts the
objects found by size, kinds of wrong boxes, SAM outlines with IoU below 0.5, and
outlines that are worse after five clicks than after one. COCO calls outlined areas under
32×32 pixels small, and areas of at least 96×96 large. The script also checks how each
wrong study label was accepted and whether it was changed. It stops unless its numbers of
wrong labels and missed objects match notebook 03.

**The causes of the 13 wrong labels are a judgement, not a measurement.** They were judged
from the images after the results were known. An AI assistant (Claude) suggested them.
The author, who also made the labels, reviewed them and changed one. There was no
independent check. All causes are saved in `failure_cases.json`. Examples in Figure 9
follow fixed rules; those in Figure 11 were chosen by hand.

### 6.6 Which version of Kontur was tested

| Test | Version |
|---|---|
| COCO model quality (7.1–7.2) | 25 Nov; not re-run on the final version |
| Effort studies (7.3) | 25 Nov, **before** models took turns, project types, best guesses, the second search and Auto. The analysis was re-run on 28 Nov; no images were labelled again |
| Polyps, before and after the changes (7.4) | 28 Nov; re-run on 29 Nov after the second search was added, with the same quality results. "After" includes best guesses |
| Bicycle + polyp (7.5) | 29 Nov, with the second search |
| Failure cases (7.6) | Saved results from the versions above |

**Auto was added after all these tests**, which used one chosen detector at a time. They
do not measure Auto.

---

## 7. Results

### 7.1 MobileSAM on everyday photos

**Table 1.** MobileSAM on 300 COCO objects: mean IoU.

| Objects | 1 click | 3 clicks | 5 clicks | Box |
|---|---|---|---|---|
| **All (300)** | **0.57** | **0.73** | **0.77** | **0.78** |
| Large (92) | 0.59 | 0.79 | 0.83 | 0.84 |
| Medium (133) | 0.57 | 0.73 | 0.78 | 0.77 |
| Small (75) | 0.54 | 0.64 | 0.70 | 0.72 |

![SAM outline quality by number of clicks and object size](../eval/results/sam_iou_vs_clicks.png)

*Figure 4: MobileSAM's mean IoU after 1–5 simulated clicks, by object size (number of
objects in brackets). The grey lines mark 85% and 90%.*

Correction clicks help: mean IoU rises from 0.57 after one click to 0.77 after five,
about the same as from one box (0.78). Small objects are harder (0.70 after five clicks,
against 0.83 for large ones). Many outlines still need editing: 52% of objects reach 85%
IoU within five clicks (NoC@85 = 3.45), and 34% reach 90% (NoC@90 = 4.09). Reading an
image takes a median of 0.83 s, and each click 0.07 s.

### 7.2 Suggestions on everyday photos

**Table 2.** Suggestions on 100 COCO images.

| | YOLO11n | YOLOE (class names as text) |
|---|---|---|
| AP | **0.488** | 0.441 |
| AP50 / AP75 | **0.643** / **0.524** | 0.607 / 0.476 |
| AP, small / medium / large objects | **0.249** / **0.541** / **0.701** | 0.206 / 0.488 / 0.644 |
| Precision at 35% | **0.775** | 0.702 |
| Recall at 35% | **0.486** | 0.448 |
| F1 at 35% | **0.597** | 0.547 |
| False alarms per image at 35% | **0.97** | 1.31 |
| Median time per image | **0.06 s** | 0.19 s |
| Mean IoU of SAM's outline from a correct box | 0.79 | 0.78 |
| ... outlines with IoU ≥ 0.75 | 71% | 70% |

![Precision and recall of both detectors across the confidence slider](../eval/results/detectors_pr.png)

*Figure 5: precision and recall as the confidence slider moves from 15% to 90%. The
larger dots mark the default, 35%.*

YOLO11n is better and faster on its own classes, while YOLOE can also look for other
labels. At 35%, both miss **more than half** of the objects, mostly small ones (7.6), so
users must still look for missed objects. YOLO11n's AP of 0.488 is above its published
0.395 for all of val2017 [3]. Our 100-image sample does **not** show that our model is
better. Both detectors used the same images, but small differences could still come from
the sample.

### 7.3 Effort: manual against assisted

**Table 3.** The two effort studies, after the rules in 6.3. Each half has 10 images.

| | Pilot: manual | Pilot: assisted | Balanced: manual | Balanced: assisted |
|---|---|---|---|---|
| Objects required | 30 | 26 | 21 | 20 |
| Objects found | 23 (77%) | 17 (65%) | 15 (71%) | 16 (80%) |
| Seconds per found object | 24.4 | **6.8** | 21.3 | **10.0** |
| Seconds per required object | 18.7 | **4.4** | 15.2 | **8.0** |
| Actions per found object | 41.4 | **0.5** | 40.4 | **3.9** |
| Outline IoU (found objects) | 0.765 | 0.784 | 0.824 | 0.784 |
| Wrong labels | 1 | 2 | 4 | 6 |

![Time, actions and outline IoU in the balanced study](../eval/results/effort_balanced.png)

*Figure 6: the balanced study. The charts show the time and number of actions per
found object (lower is better) and outline IoU (higher is better).*

**Balanced study (main result).**
- **Time:** assisted labelling took 10.0 s per found object instead of 21.3 s, which is
  **2.1× faster** (1.9× per required object).
- **This depends on the rule for revisited images.** Without it, four assisted images
  each get 30 s of time spent away from them, and assisted labelling is only **1.2×
  faster** (17.5 s per found object). We added the rule after seeing the data, but the
  log's clock supports it. The assisted part lasted **161 s**. With the rule, the image
  times add up to 160 s; without it, they add up to **280 s**, more time than passed. The
  rule does not change the manual half. The numbers without the rule leave out two
  leftover events from the pilot's browser session, which would wrongly add another 30 s.
- **Actions:** 3.9 per found object instead of 40.4, about **90% fewer**. Of the 63
  assisted actions, 49 were clicks used to draw missed objects by hand on two images.
- **Quality:** more objects were found (80% against 71%, so 16 of 20 against 15 of 21),
  but the outlines were slightly less exact (0.78 against 0.82), and there were more
  wrong labels (6 against 4).

**Pilot.** Assisted labelling was **3.6× faster** per found object, but found **fewer
objects** (65% against 77%). This speed-up also depends on the rule for revisited
images: without it, the pilot was **2.9× faster** (8.4 s per found object). Every
assisted label was an accepted suggestion. The class mixes make the overall IoU
misleading. For *person*, the outlines were about equally good (0.82 manual, 0.81
assisted), but assisted labelling found fewer people (14 of 20 against 17 of 21).

**Table 4.** Balanced study by class: found / required objects, and mean outline IoU.

| Class | Manual: found | Assisted: found | Manual: IoU | Assisted: IoU |
|---|---|---|---|---|
| Bicycle | 2 / 2 | 3 / 3 | 0.85 | 0.87 |
| Car | 5 / 5 | 3 / 4 | 0.86 | 0.84 |
| Chair | 2 / 4 | 4 / 6 | 0.82 | 0.69 |
| Dog | 1 / 2 | 3 / 3 | 0.91 | 0.89 |
| Person | 5 / 8 | 3 / 4 | 0.76 | 0.66 |

Each mean in Table 4 uses only one to five found objects, so it can suggest patterns but
not prove them. Assisted outlines were similar for bicycle, car and dog, but less exact
for chair and person. These objects are often thin, cluttered or partly hidden, which may
make them harder for SAM.

### 7.4 New domain: medical images

**Table 5.** MobileSAM on COCO objects and polyps: mean IoU, and the result for the
85% target.

| | 1 click | 2 | 3 | 5 | Box | Reach 85% within 5 clicks | NoC@85 |
|---|---|---|---|---|---|---|---|
| COCO (300 objects) | 0.57 | 0.65 | 0.73 | 0.77 | 0.78 | 52% | 3.45 |
| **Polyps (109)** | **0.36** | **0.64** | **0.72** | **0.81** | **0.85** | **74%** | **3.01** |

![MobileSAM on COCO photos and on polyps](../eval/results/kvasir/sam_iou_vs_clicks.png)

*Figure 7: MobileSAM on COCO photos and polyps. The dotted line shows the result for
polyps from one box.*

One click is much worse on polyps than on COCO (0.36 against 0.57): half the polyps score
below 0.2. In the examples, SAM often outlined a bright reflection or almost the whole
camera view. One correction click fixes most of this. At two and three clicks, polyps
score just below COCO objects; at five clicks, and from a box, they score higher. A box is
the best way to start on these images (0.85).

**Before the changes**, YOLOE's highest *polyp* score was **0.046**, so the app showed no
polyp suggestions at 35%. **Without decoys**, AP was 0.23. Counting boxes from 1%
confidence, 58 images had a box, and the highest-scoring one was a polyp in **43 of these
58**. **With decoys**, as the app worked then, AP fell to 0.03. Only 12 images had a polyp
box, and the highest-scoring one was right in 6. YOLOE gave other areas names such as
*person*, *orange* and *cake*, which the app dropped. YOLOE's **order** was more useful
than its **scores**. We therefore added best guesses and turned decoys off when all
labels are new (3.5).

**Table 6.** What the app shows for "polyp" on the 100 images. "After" was measured
on the images that led to the changes (6.4).

| | Before the changes | **After the changes** |
|---|---|---|
| Images with a polyp box shown | 0 | **98** |
| First box shown is a polyp (of all 100 images) | 0% | **59%** |
| Polyps found (recall) | 0% | **73%** |
| Boxes shown that are polyps (precision) | – | **28%** |
| Boxes shown per image | 0 | 2.81 |
| SAM outline IoU from a correct box (mean) | – | 0.84 (85% score ≥ 0.75) |

![Eight examples of polyp suggestions](../eval/results/kvasir/suggestions_examples.png)

*Figure 8: eight example images. Green shows the expert's outline, yellow a correct
box, red dashes a wrong box, and cyan SAM's outline from a correct box. The examples
include failures on purpose; they are not a random sample. Images: Kvasir-SEG [17].*

A correct box usually leads to a good outline, but **about 7 in 10 boxes shown are
wrong**. Users must check each guess, so *Accept all* is designed to leave them out.

### 7.5 Known and new labels together

Section 7.4 used one label, so it missed a problem that we found in an ordinary project
with *bicycle* (known to YOLO11n) and *dragon fruit* (new).

**Table 7.** Dragon fruit guesses in the app, on two photos. We read these numbers from
the project's log. The project was later deleted, so the original log no longer exists.

| Version and labels | Photo 1 | Photo 2 |
|---|---|---|
| Before the fix, bicycle + dragon fruit | 0 | 0 |
| Before the fix, dragon fruit only | 3 | 1 |
| **After the fix (second search), bicycle + dragon fruit** | **3** | **1** |

Removing *bicycle*, which also turned the decoys off, brought the guesses back. This
shows that having the known label in the project hid the guesses. After the fix, the user
accepted three of the four guesses. Their scores were 5.9%, 0.8% and 7.1%, below even the
lowest slider setting (15%).

On the 100 medical images, *bicycle + polyp* gave the same polyp results as *polyp* alone
in all six shared measures, including 73% recall and 28% precision. There were no false
bicycle boxes. This confirms the fix, but is **not** new evidence that guesses are
accurate, because the second search is for *polyp* alone. The two searches took a median
of 0.91 s per image, against 0.19–0.20 s for one search earlier in the same run. We do not
know why this was over four times as long. In the dragon fruit test, two searches took
0.63–0.74 s. Times also varied between runs.

### 7.6 Failure cases

#### Detectors: small objects are usually missed

**Table 8.** Share of COCO objects found at 35%, by size (100 images, 690 objects).

| | Small (287) | Medium (235) | Large (168) |
|---|---|---|---|
| YOLO11n | **18%** (51) | 64% (150) | 80% (134) |
| YOLOE | **21%** (59) | 54% (128) | 73% (122) |

**This is the main reason for the low recall:** 42% of all the objects are small. YOLOE
finds slightly more small objects than YOLO11n, but fewer medium and large ones.

**Table 9.** What the wrong boxes at 35% are.

| Kind of mistake | YOLO11n (97) | YOLOE (131) |
|---|---|---|
| No matching COCO object | 44 (45%) | 74 (56%) |
| Right class, but a repeat or a box that does not fit | 41 (42%) | 43 (33%) |
| Right place, wrong class | 12 (12%) | 14 (11%) |

A wrong box is "right class" if its IoU with an object of that class is at least 0.1.
This is checked first. Otherwise, it is "right place, wrong class" if its IoU with an
object of another class is at least 0.5. All other wrong boxes have no matching COCO
object.

![Detector mistakes on COCO images](../eval/results/failures/detector_failures.png)

*Figure 9: detector mistakes at 35%. Left: for both models, the same image has the most
missed small objects, such as books on the shelves (23 missed objects each, 21 of them
small). Middle: the highest-scoring box in the right place but with the wrong class: a
cup called "bowl" and a sandwich called "pizza". Right: the highest-scoring box with no
matching COCO object: a jug called "vase" (89%) and a round prohibition sign called
"stop sign" (90%). Images: COCO [7].*

Similar things are confused, such as a cup and a bowl, and a high score does not mean that
a box is right: the wrong "stop sign" scored 90%. But COCO does not label every object,
and some cases depend on the definition (the jug could be called a vase). The number of
real mistakes may therefore be lower.

#### MobileSAM: it outlines the wrong area

**Table 10.** Poor SAM outlines (IoU below 0.5), and outlines that got worse.

| | COCO (300 objects) | Polyps (109) |
|---|---|---|
| Poor after 1 click | 117 (39%) | 73 (67%) |
| Poor after 5 clicks | 28 (9%) | 9 (8%) |
| Poor from a box | 21 (7%) | 3 (3%) |
| Worse after 5 clicks than after 1 | 57 (19%) | 8 (7%) |
| ... by more than 0.05 IoU | 23 (8%) | 5 (5%) |

![MobileSAM on eight polyps, from the worst first click to the best](../eval/results/kvasir/sam_examples.png)

*Figure 10: SAM on eight polyps, from the worst first click to the best. Green is the
expert's outline, magenta SAM's outline from one click (white dot), and cyan its outline
from a box. One click can select a tiny bright reflection (top row, second), almost the
whole camera view (top row, third; bottom row, first) or a neighbouring fold (top row,
fourth). Images: Kvasir-SEG [17].*

One click does not say how much to select. Five clicks or a box make poor outlines much
less common. But **more clicks do not always help:** 19% of COCO outlines are worse after
five simulated clicks than after one, and 8% lose more than 0.05 IoU. Small objects fail
more often: after five clicks, 12 of 75 small objects (16%) are poor, against 11 of 133
medium (8%) and 5 of 92 large ones (5%).

#### Effort studies: wrong labels that were saved

**Table 11.** The 13 wrong labels of both studies together, by judged cause (6.5).

| Cause | Manual (5) | Assisted (8) |
|---|---|---|
| The outline does not fit the object | 2 | **5** |
| The wrong object | 0 | 1 |
| COCO labels it differently or not at all | **3** | 2 |

- **AI labels mostly failed because of their outlines** (five of eight).
- **Five of the 13 "wrong" labels may be acceptable**, because COCO labels them
  differently or not at all. Three were made by hand: two people on magazine covers,
  which COCO labels as books, and an armchair. Two were AI labels of people whom COCO does
  not label: one in a framed photo and one in a bus window. We still count all five as
  wrong under the same rule. The number of wrong labels may therefore look too high in
  both modes.
- **Seven of the eight wrong AI labels came from *Accept all*.** The eighth was accepted
  from the list, with a YOLOE score of 72%. **None was changed after it was saved.** Their
  scores were 36–84%, so the score did not reliably warn the user.
- **Missed objects:** the assisted halves missed nine of 26 objects in the pilot and four
  of 20 in the balanced study. The manual halves missed seven of 30 and six of 21. A
  "missed" object may have a label whose outline does not match it well enough. In the
  pilot, the user labelled nothing that the detector had missed. In the balanced study,
  the user drew missed objects by hand on two images.

![Six labels counted as wrong in the effort studies](../eval/results/failures/effort_failures.png)

*Figure 11: six of the 13 labels counted as wrong, with the saved label in red and
COCO's outlines in green. Top: AI labels that do not fit: one that mostly covers what
COCO labels a backpack, two riders with their motorbikes in one outline, and a messy
outline around a chair. Bottom: labels where COCO has a different label or none: a person
in a framed photo (none), a person on a magazine cover (book) and an armchair (couch).
Images: COCO [7].*

#### New labels: many wrong guesses

On the polyp images, YOLOE's boxes and best guesses find 80 of the 109 polyps, so **29
are missed**. Of the 281 boxes shown, **201 are wrong**.

**Table 12.** The main failures, and what the user can do.

| Failure | What Kontur does | What the user should do |
|---|---|---|
| Small objects are missed | The slider can show less certain suggestions (from 15%); AI outline and the manual tools work on any object | Look for small objects, even if the AI finds others |
| A similar class is suggested | Only suggests the user's labels; a suggestion can be rejected, and a saved label's class can be changed | Check the label as well as the box |
| SAM outlines too little or too much | Correction clicks, box prompts and moving outline points | Start with a box; check the outline before saving it |
| Wrong labels are saved with *Accept all* | Proposals look different from saved labels; guesses are never included | Check each suggestion before using *Accept all*, and the outlines after |
| Most guesses for a new label are wrong | Marks them as guesses; each one must be accepted separately | Use them as hints for where to look |

Table 12 describes the final version. **We have not tested whether these features prevent
the mistakes** (8.2).

---

## 8. Discussion and limits

### 8.1 What the results support

**AI reduced manual work in these sessions**, from about 40 actions per found object to 4
in the balanced study. Assisted labelling was also faster, but **how much faster is less
certain** (8.4). Speed had a cost. The pilot found fewer objects. The balanced study
found more, but its outlines were less exact. Both assisted halves had more wrong labels.
The results do **not** show that assisted labels are as good as manual ones.

SAM also worked on the medical images with a clear prompt: a box, or more than one click.
YOLOE can help with a new label and often ranked a correct box first, but **its
confidence cannot be trusted there**. Best guesses make correct boxes visible, along with
many wrong ones.

### 8.2 Automation bias

In the pilot, all 22 accepted suggestions came from *Accept all* (pressed nine times), and
the user did not outline objects the detector had missed. Two wrong "person" labels were
saved this way: one mostly covered a **backpack**, and the other only about a quarter of a
person. One image had no labels because its only required person was not suggested. In
the balanced study, 21 of the 24 accepted suggestions came from *Accept all*.

Across both studies, seven of the eight wrong AI labels came from *Accept all*, but so did
43 of all 46 accepted suggestions. These numbers do **not** show that *Accept all* causes
more mistakes than accepting suggestions one by one. They show that mistakes can stay in
the dataset when saved labels are not corrected. This is consistent with automation bias
[14], but one session cannot prove the cause.

Kontur makes proposals look different, leaves guesses out of *Accept all* and offers tools
for missed objects. **We have not tested whether the new features make users check more
carefully.** The moving edges and guesses were added after both studies, and *Accept all*
still accepts all normal suggestions at once.

### 8.3 The AI was slow during the study

In the balanced study, YOLOE took 0.3–5.3 s per image and SAM's encoder 0.9–10 s. When
measured one model at a time, they usually took 0.19 s and 0.83 s. They probably competed
for the CPU. This waiting is part of the assisted times in Table 3. The models now take
turns (3.9), but we did not repeat the study, so we do not know how much time this saves.
The later second search adds time again.

### 8.4 Limits of the evidence

**Effort studies**
- **The only participant developed Kontur** and knew what it was meant to show. Other
  users may be slower or check the suggestions differently.
- **Manual always came first**, so practice may have made the measured speed-up **too
  large**. The balanced study began about 20 minutes after the pilot, with the same person.
- **Each half used different images.** Images were balanced by class, but objects were
  not (person: 8 manual, 4 assisted). Each study had only 20 images, and we did not run
  significance tests. One or two objects can change the percentages noticeably.
- **Some rules were chosen after seeing the data.** The revisit rule changes the
  speed-up from 1.2× to 2.1× in the balanced study, and from 2.9× to 3.6× in the pilot.
  The log supports it, but rules should be fixed before a study.
- **AI outline was not used in either study**, so the effort it saves was not measured.
  The assisted results cover accepted suggestions and, in the balanced study, some
  objects drawn by hand.
- **The app has changed since** (6.6). The studies used the class picker, but say nothing
  about the effect of features added later.

**Model tests and failure cases**
- The COCO results use 100 images and 300 SAM objects, and NoC stops at five clicks.
  They were not re-run on the final version.
- Simulated clicks use the true outline to find the largest error. Real users do not have
  that information and may click less well.
- COCO does not label every object, so some boxes counted as wrong may be right. We did
  not check YOLOE's training data for overlap with COCO. Times come from one laptop's CPU
  and vary between runs.
- The causes of the 13 wrong labels are a judgement without an independent check (6.5).
  They are examples and do not show how common each cause is. The failure analysis does
  not cover Auto or the final version as a whole.

**New domain**
- We tested one kind of medical image and one label, so the results cannot show that
  Kontur works equally well in *every* domain. Known and new labels were tested together
  with only one label of each kind.
- **The best guesses were designed and measured on the same 100 images**, so 73% recall
  and 28% precision may not apply to new images. All images contain a polyp, so we did
  **not** measure guesses when the object is **absent**. Up to three guesses per new label
  can appear even then.
- We did not measure time saved on medical images. Kontur is **not a medical device**, and
  these results say nothing about its use for diagnosis.

**The app**
- **Auto's accuracy with both kinds of label is not measured.** In a small app test, it
  chose the right model for each label in all 18 runs (median 0.74 s, 0.60–1.45 s). This
  shows that the choice works, not that the suggestions are right. Auto with only known or
  only new labels was not in that log.
- **Special images have limits.** In our app test, all five special but valid TIFFs (CMYK,
  LAB, float, 32-bit integer and 16-bit) were added, and only a deliberately broken file
  was rejected. All five came from one photo, so real print or scientific files may behave
  differently. Conversion loses the original 32-bit values, and one extreme value can hide
  the rest. We did not test how well the AI works on 32-bit or 16-bit images. Section 5.2
  lists other limits.
- **Labels are matched by name, not meaning.** Auto sends *mouse* (the animal) to
  YOLO11n, which uses that name for a computer mouse. A clearer name, such as *house
  mouse*, goes to YOLOE. Labels that YOLO11n knows never get best guesses, even on
  unusual images. These limits were found by reading the code and were not tested.
- **Outline editing is limited.** Saved outline points can be moved, but not added or
  deleted.
- **YOLO exports have no separate validation set.** Training and validation use the same
  images. Without a split, the validation scores will look too good.
- **Some original logs no longer exist.** We read the dragon fruit, TIFF and Auto results
  from their logs before the projects were deleted. The TIFF test files still exist.
- ***Accept all* did not accept guesses in our app test.** The log does not show a test
  with known and new labels together, but the code skips those guesses in the same way.
- **COCO's 80 names are stored in one data file.** It only groups optional shortcuts;
  users' labels do not depend on it.
- **The installation was tested on only two Windows computers.** On ours, a fresh copy
  used the Python 3.11 already there. On a second laptop without it, Windows security
  blocked the Python that an earlier version downloaded with uv. `run.py` now downloads
  the official Python 3.11.9, which worked there. On both, the packages were installed and all
  three models loaded. On the second laptop, using the app and a second start were not
  recorded. Windows security may still block Python or a package on other computers.
  Kontur has only been run on Windows, so the uv download for macOS and Linux is not
  tested.

### 8.5 What this means for users

For everyday objects, users should start with suggestions, look for missed (especially
small) objects, and check each label and outline. On a new kind of image, they should
start with a **box** or expect to add correction clicks. For new labels, guesses are places
to look, not answers. **Kontur does not learn from the user's labels**, so its suggestions
will not improve as labelling goes on.

---

## 9. Development story: problems and fixes

In October 2026, the project was a tool for labelling satellite images. It had no upload
or standard export, its help came from a fixed formula rather than a vision model, and
its labels could not be checked against reliable ground truth. In November, we archived
it and started a new photo annotator. We kept ideas such as one coordinate conversion and
an interaction log, but not the code.

**Table 13.** Selected problems and how they were fixed.

| Found by | Problem | Fix |
|---|---|---|
| Reading the code | Choosing a class for the **next** shape changed the last one | Number keys change a shape only in Edit mode |
| First use | The first wait was **61 s** (download, model loading and first image) | Load the models in the background when the server starts |
| First use | Five clicks on five objects became **one** outline | A normal click starts a new object; Shift+click adds to the current one |
| Export dialog | Ultralytics would have read box labels instead of outlines | Export each YOLO format as a separate dataset |
| Effort study | The models slowed each other down (likely cause: competing for the CPU) | One model runs at a time |
| Professor's feedback | The code contained lists of class names | Store labels per project; read YOLO11n's names from its model file |
| Medical test | No polyp suggestions were shown | Best guesses, and no decoys when all labels are new |
| User test | A known label hid the guesses for a new one | Search again for the new labels alone |
| Requirements check | One special TIFF could stop the whole upload | Convert these images; if a file still fails, reject only that file |

**Three lessons stand out.** Using the app revealed problems that reading the code had
not, such as the 61 s wait. A test only covers the case it sets up: the medical test used
one label, so it could not find a problem that needs two. Measurements also need checking:
the event log revealed missing panel clicks and time that was counted twice.

---

## 10. Conclusion and future work

### 10.1 Conclusion

Kontur is an image annotation tool that runs locally and lets users choose their own
labels. MobileSAM turns clicks or boxes into outlines, while YOLO11n and YOLOE suggest
objects. Users decide what to save and can export it in standard formats.

In our balanced study, AI assistance reduced the number of actions by about 90% and was
2.1× faster per found object, but only 1.2× without the timing rule added later (7.3).
The study was small and did not use AI outline. Its only participant had built the tool,
and manual labelling always came first. The outlines were also slightly less exact, and
there were more wrong labels. On medical images, SAM worked well with a box or several
clicks, but YOLOE's confidence scores were not reliable for a new label. With best
guesses, the app found 73% of the polyps on the images used to develop them, but only
28% of the boxes shown were right.

**AI can do much of the drawing and can help with new images and labels. But people still
need to check its suggestions and look for what it missed.**

### 10.2 Future work

1. **Learn from the user's labels**, for example by using a labelled object as a visual
   example for YOLOE or fine-tuning a detector on labels exported from Kontur.
2. **Run a stronger effort study:** several people who did not build Kontur, each mode
   first for half of them, the same images used in both modes across participants, and
   rules fixed in advance. Use the current app and include a new domain.
3. **Test guesses on new images**, in more domains, and on images **without** the object.
4. **Help users check labels:** mark outlines with low SAM scores, add a review step, and
   test whether this reduces automation bias.
5. **Improve quality and speed:** avoid first-click masks that cover almost the whole
   image, compare SAM 2.1-tiny [5], find out why the second search is slow, and use a
   graphics card if there is one.
6. **Finish the training comparison and add more label types**, such as points, brush
   masks and whole-image tags.

---

## References

[1] C. Zhang, D. Han, Y. Qiao, J. U. Kim, S.-H. Bae, S. Lee, C. S. Hong. *Faster
Segment Anything: Towards Lightweight SAM for Mobile Applications.*
arXiv:2306.14289, 2023.

[2] A. Kirillov, E. Mintun, N. Ravi, H. Mao, C. Rolland, L. Gustafson, T. Xiao,
S. Whitehead, A. C. Berg, W.-Y. Lo, P. Dollár, R. Girshick. *Segment Anything.*
ICCV 2023.

[3] G. Jocher, J. Qiu. *Ultralytics YOLO11*, version 11.0.0, 2024. Software,
https://github.com/ultralytics/ultralytics, AGPL-3.0.

[4] A. Wang, L. Liu, H. Chen, Z. Lin, J. Han, G. Ding. *YOLOE: Real-Time Seeing
Anything.* arXiv:2503.07465, 2025.

[5] N. Ravi et al. *SAM 2: Segment Anything in Images and Videos.*
arXiv:2408.00714, 2024.

[6] P. K. A. Vasu, H. Pouransari, F. Faghri, R. Vemulapalli, O. Tuzel.
*MobileCLIP: Fast Image-Text Models through Multi-Modal Reinforced Training.*
CVPR 2024.

[7] T.-Y. Lin, M. Maire, S. Belongie, J. Hays, P. Perona, D. Ramanan, P. Dollár,
C. L. Zitnick. *Microsoft COCO: Common Objects in Context.* ECCV 2014.

[8] K. Wu, J. Zhang, H. Peng, M. Liu, B. Xiao, J. Fu, L. Yuan. *TinyViT: Fast
Pretraining Distillation for Small Vision Transformers.* ECCV 2022.

[9] S. Shao, Z. Li, T. Zhang, C. Peng, G. Yu, X. Zhang, J. Li, J. Sun.
*Objects365: A Large-Scale, High-Quality Dataset for Object Detection.* ICCV 2019.

[10] T. Cheng, L. Song, Y. Ge, W. Liu, X. Wang, Y. Shan. *YOLO-World: Real-Time
Open-Vocabulary Object Detection.* CVPR 2024.

[11] S. Liu et al. *Grounding DINO: Marrying DINO with Grounded Pre-Training for
Open-Set Object Detection.* ECCV 2024.

[12] M. Everingham, L. Van Gool, C. K. I. Williams, J. Winn, A. Zisserman. *The
Pascal Visual Object Classes (VOC) Challenge.* IJCV 88(2), 2010.

[13] D. H. Douglas, T. K. Peucker. *Algorithms for the Reduction of the Number of
Points Required to Represent a Digitized Line or its Caricature.* Cartographica
10(2), 1973.

[14] R. Parasuraman, D. H. Manzey. *Complacency and Bias in Human Use of
Automation: An Attentional Integration.* Human Factors 52(3), 2010.

[15] K. Sofiiuk, I. A. Petrov, A. Konushin. *Reviving Iterative Training with Mask
Guidance for Interactive Segmentation* (RITM). ICIP 2022.

[16] Q. Liu, Z. Xu, G. Bertasius, M. Niethammer. *SimpleClick: Interactive Image
Segmentation with Simple Vision Transformers.* ICCV 2023.

[17] D. Jha, P. H. Smedsrud, M. A. Riegler, P. Halvorsen, T. de Lange,
D. Johansen, H. D. Johansen. *Kvasir-SEG: A Segmented Polyp Dataset.* MultiMedia
Modeling (MMM) 2020.

**Software and fonts.** FastAPI and Uvicorn (MIT / BSD), Pydantic (MIT),
python-multipart (Apache-2.0), Pillow (MIT-CMU), OpenCV (Apache-2.0), PyTorch (BSD-3),
torchvision (BSD), Ultralytics (AGPL-3.0), Ultralytics' version of CLIP (AGPL-3.0), ftfy
(Apache-2.0), regex (Apache-2.0 and CNRI-Python), pycocotools (BSD-2), NumPy (BSD-3),
pandas (BSD-3), Matplotlib (PSF-based), SciPy (BSD), tqdm (MPL-2.0 and MIT), ipykernel
(BSD-3); IBM Plex and Big Shoulders Display (SIL Open Font License). Setup, only if
Python 3.11 is missing: on Windows, the official Python 3.11.9 package (PSF licence);
elsewhere, uv 0.13.7 by Astral (MIT or Apache-2.0).
