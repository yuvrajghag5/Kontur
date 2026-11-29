# How AI-assisted annotation works in Kontur

A user guide to the **AI outline** tool (called **AI box** in Boxes projects) and
the AI's **suggestions**. It explains what the models do, how to use them well,
how fast they are, and what they cannot do.

## In one sentence

You point at an object, and a segmentation model draws its outline. You check it,
correct it with a few more clicks if needed, and save it with the class you choose.

## What the AI does, and what it does not

| It does | It does not |
|---|---|
| Find the **edges** of whatever you click: a cat, a cup, half a sofa, a shadow | Know **what** the object is. You pick the class. |
| Give the object's outline (a polygon), or the tight box around it in a Boxes project | Save anything by itself. Nothing is saved until you save it. |
| Work on objects it has never seen in training ("segment anything") | Run in **manual** mode. Manual mode has no AI at all, so it is a fair baseline for the evaluation. |

The model is **MobileSAM**, a small, fast version of Meta's **Segment Anything**
(SAM). SAM was trained on SA-1B: 11 million images with 1.1 billion object
masks. That is why it can outline almost anything.

## What happens inside, step by step

```
open an image ──► 1. ENCODE (once per image)          the slow part
                     the image encoder turns the whole picture into a
                     compact "embedding" and keeps it in memory

click ─────────► 2. DECODE (every click)               the fast part
                     the prompt decoder combines the embedding with your
                     clicks (+ object / − not object) or your box and
                     predicts a mask: which pixels belong to the object

               ► 3. MASK → POLYGON
                     keep the largest piece, trace its edge,
                     simplify to about 1 pixel

               ► 4. PROPOSAL (dashed outline on screen)
                     save it (Enter, or click the next object) / correct it /
                     discard it (Esc)
```

**Why the split matters.** The encoder is the expensive step, and it runs once
per image. Every click after that reuses the stored embedding, so each correction
is cheap.

**Why one click can be ambiguous.** A click on a shirt could mean the shirt or
the whole person. For a single click, SAM gives three candidate masks and the
tool keeps the one SAM itself scores highest. If it picks the wrong one, add a
click (Shift+click) or take a part away (right-click).

## Using it

0. The app opens on **Projects**. Open a project's card, or start a **New
   project**: name it, choose **Boxes** or **Outlines**, type its labels in the
   picker, then add images.
1. Switch **Mode** to **assisted** (top right). The banner on the image shows
   "loading the AI model" the first time, then "reading this image".
2. Press **A**, or click **AI outline** (**AI box** in a Boxes project).
3. Pick the class: **1–9 / 0** for the first ten, or **/** to find or add any
   class by name (type it, then press **Enter** or click **+**). You can also pick it *after* the outline appears and before
   saving; the open outline takes the new class.
4. **Click on the object.** A dashed outline appears.
5. Fix it if needed:
   - **Shift+click** a part it missed: adds to *this* object.
   - **Right-click** a part it wrongly took: removes it.
   - **Backspace** takes back your last click.
6. **Click the next object.** The previous outline is saved automatically. Or
   press **Enter** to save, or **Esc** to throw it away.
7. For small, thin or cluttered objects, **drag a box** around the object instead
   of clicking. A box is the clearest prompt SAM can get.

In a Boxes project the steps are the same, but the **tight box** around the
object is saved instead of its outline.

After saving, it is an ordinary label: you can drag its points or corners in
**Edit** mode (V), change its class, delete it, or undo (Ctrl+Z).

### Tips

- Click near the **middle** of the object, not on its edge.
- One plain click = one object. To build up one object from several clicks, hold
  **Shift**.
- If the outline covers two objects that touch, right-click on the one you did
  not mean.
- On unfamiliar images (for example medical ones), one click often picks the
  wrong area: drag a box, or expect to add a second click.
- People, animals, vehicles and furniture work best. Glass, reflections, very thin
  things (cables, chair legs) and tiny objects are harder: use a box, or draw a
  polygon by hand.

## Suggestions: the AI finds objects for you

The AI outline needs you to point. **Suggestions** go one step further: a
detector looks at the whole photo and proposes boxes, already named with your
classes. They appear as dashed **yellow** boxes; yellow always means "the AI
proposes this".

1. In assisted mode, suggestions run when an image opens (switch this off in the
   Suggestions panel), or press **S**.
2. Select the AI tool (**A**), then **click a suggestion** on the image to accept
   it. In a Boxes project its box is saved. In other projects SAM outlines the
   object inside the box, so you get an outline, not just a box. **Right-click** a
   suggestion to reject it, unless a proposal is open: then right-click removes
   part of the proposal. The buttons in the Suggestions panel work with any tool.
3. **Shift+Enter** accepts every suggestion shown, **except guesses** (below).
4. The **confidence slider** hides weak guesses. Moving it is instant: the
   detector already returned its suggestions above 15%. It does not change which
   guesses are shown.
5. Suggestions you have already labelled disappear by themselves.

### Your classes decide what the AI looks for

- A new project starts by asking what you will label (the class picker).
  Suggestions only ever use those classes.
- Each class shows two small badges:
  - **11n**, lit, when YOLO11n can suggest it;
  - **E** for YOLOE, which can suggest any name.
- If YOLO11n knows your label under a slightly different spelling (other case,
  spacing, or a plural), you see its name next to yours.
- Kontur has no built-in label list: your labels are whatever you type. The
  optional shortcuts are the names YOLO11n was trained on, read from its model file
  and grouped by COCO's own categories (a data file).
- If the detector sees something that is *not* one of your classes, it is not
  suggested, but the panel says so ("Ignored: dog ×2"). One click adds it as a
  class.
- When at least one of your labels is a name the fast detector knows, YOLOE is
  also given the other names it knows as "decoys", so an everyday object outside
  your labels gets its own name and is left out instead of being forced into your
  nearest label. When **all** your labels are new (a medical or product project),
  decoys are switched off: on such images they made YOLOE call real targets by
  everyday names and drop them (measured in notebook 05).
- **Best guesses.** For a label no detector was trained on, YOLOE's confidence is
  low even when it is right. In notebook 05 every "polyp" score was below 5%, yet
  without decoys the top box was a polyp in 43 of the 58 images where YOLOE
  returned any box. So for each such label Kontur shows **up to 3 of its best
  boxes per image**, dotted and marked "guess", wherever the slider is. If all
  your labels are new, these are boxes below 15%.
  **Most can be wrong:** on those images ("polyp" was the only label) 28% of the
  boxes shown were polyps.
  **Accept all never accepts guesses**: check each one. Switch them off with "Best
  guesses for your own labels" in the Suggestions panel.
- **Known and new labels together** (for example *bicycle* and *dragon fruit*).
  Other names can hide the new label's boxes, so YOLOE searches **twice**: first
  for all your labels (with any decoys), then for the new labels alone. Nothing
  guards the second search against wrong names, so **all its boxes are guesses,
  even with a high score**. It can add wrong guesses to images without the
  object, and suggestions take longer.

### Which detector?

**Auto (the default)** chooses for each label, so you do not have to switch:

| Your labels | What Auto uses |
|---|---|
| Only labels YOLO11n knows, such as *bicycle* and *cup* | **YOLO11n** only (fast) |
| Only labels it does not know, such as *dragon fruit* | **YOLOE** only |
| Both kinds, such as *bicycle* and *dragon fruit* | **Both:** YOLO11n looks for *bicycle*, YOLOE looks for *dragon fruit*, and the results are shown together (slower) |

The panel says which model looked for which labels. Each suggestion has a badge:
**11n** if YOLO11n found it, **E** if YOLOE did. If one model is not available, the
panel says so and still shows the other one's suggestions. Best guesses work as
described above, for the labels YOLOE looks for.

You can also choose one model for all your labels:

| | YOLO11n | YOLOE |
|---|---|---|
| Suggests | Only its 80 COCO classes (person, car, chair, tv, ...), when your label is the same name | **Any label you add**: cupboard, lamp, mirror, ... (new kinds of labels may only get guesses) |
| Speed | Faster | Slower |
| Accuracy | Better on common COCO objects | Good on clear names, more false alarms on vague ones |
| Best when | Your classes are everyday COCO objects | Your classes are your own |

If you choose YOLO11n and it cannot suggest some of your classes, the panel lists them.

## How fast it is

Measured on this laptop, CPU only (notebook 02, models run one at a time):

| Step | When | Time |
|---|---|---|
| Downloads (SAM 40 MB, YOLO models, YOLOE's 600 MB text encoder) | very first start only | depends on the internet |
| Load the models | each server start, **in the background** | SAM 4 s, YOLO11n 2.5 s, YOLOE 6.7 s |
| Suggestions | when a photo opens | **0.06 s** (YOLO11n), **0.19 s** (YOLOE) |
| Encode the image for SAM | once per photo, after the suggestions | **0.83 s** (median) |
| Each click or box | every prompt | **0.07 s** (median) |

What changed along the way:

- **The 61 s first wait** in the first test came from the download, loading the
  model and the first encode, all at once. Since 17 Nov the models load when the
  server starts.
- **The models fought over the processor.** In the effort study (25 Nov) they still
  ran side by side, and suggestions took up to 5 s and the encode up to 10 s. Since
  25 Nov they **take turns**: suggestions first, then the encode. The time any
  request waited for its turn is logged as `wait_ms`.

**With the GPU** (RTX 3050), everything would be several times faster still. The
installed PyTorch is the CPU-only build; see `tech.md`.

## Reading the screen: what moves, and why

Anything the AI **proposes** is yellow and has a slowly **moving dashed edge**
(dotted for guesses): suggestion boxes, and a proposal you have not saved yet. Once you accept it, it
becomes an ordinary label in its class colour and **stands still**. So a glance
tells you what is saved and what is only a proposal. (With your system's
"reduce motion" setting on, nothing moves; the yellow dashes still mark
proposals.)

## Exporting: label files, or images with labels drawn

**Export** asks which formats you want. The training formats (COCO, YOLO, Pascal
VOC, PNG masks, CSV) keep the image clean and store each label as numbers, which
is what a model learns from. **Images with labels drawn** is for looking at your
work or sharing it, not for training.

## What is recorded, and why

Every AI step is logged in the project's `logs/events.jsonl`:

- clicks with their label,
- each model answer with its time and SAM's own score,
- each save (`ai_accept`, with how many clicks it took and how long),
- each discard.

Together with manual-mode sessions, this is the raw data for the evaluation: how
many clicks and how many seconds per object, with and without the AI.

## Which images can I use?

**JPEG, PNG, WebP, BMP, GIF and TIFF** images, of any subject. Animated GIFs and
multi-page TIFFs use only the first image. PDF, HEIC and DICOM are not supported:
convert them to PNG or JPEG first. If an image cannot be read, only that image is left
out; the rest are still added, and a message says how many were not.

Kontur labels, shows and exports its **own copy** of each image, and some special
TIFFs change when they are copied:

- **CMYK and LAB** (often used for printing) become ordinary RGB. Colours can look
  slightly different, because colour profiles are not used for this conversion.
- **32-bit integer and float** (scientific images) become 8-bit grey. The lowest value
  becomes black and the highest white; missing values also become black. **The
  original numbers are not kept**, so keep your original files. Each image is scaled
  separately, so the same grey in two images may stand for different values. One
  extreme value (such as a "no data" code of −9999) can make the rest hard to see.

The width and height stay the same, so labels also fit the original image (unless its
metadata says to rotate it). **16-bit greyscale** images are stored unchanged; how they
look and how well the AI works on them has not been tested. They may look very dark.

## Limits, said plainly

- **One piece per outline.** If SAM's mask has several separate pieces, only the
  largest is kept, because one click means one object.
- **Holes are ignored** (a doughnut becomes a disc). This matches COCO's polygon
  format.
- **SAM does not name things.** Names come from you, or from a detector's
  suggestion.
- **The AI does not learn from your labels.** It works the same on your last
  image as on your first.
- **The encode runs on the CPU** unless a CUDA build of PyTorch is installed.

## Model credits

- **MobileSAM:** C. Zhang et al., *Faster Segment Anything: Towards Lightweight
  SAM for Mobile Applications*, 2023.
- **Segment Anything:** A. Kirillov et al., ICCV 2023.
- **YOLO11:** G. Jocher and J. Qiu, Ultralytics YOLO11, 2024 (software).
- **YOLOE:** A. Wang et al., *YOLOE: Real-Time Seeing Anything*, 2025.
- All are loaded through the **Ultralytics** library (AGPL-3.0).
