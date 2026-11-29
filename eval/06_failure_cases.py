"""06: Failure cases. What goes wrong, how often, and what it looks like.

    .venv311\\Scripts\\python.exe eval/06_failure_cases.py

It reads only saved results, so it runs no model and takes a few seconds:

- eval/results/       detections and SAM results (notebooks 02 and 05, included)
- eval/studies/       the labels and logs of both effort studies (included)
- eval/data/          COCO's annotations and images (run notebooks 01 and 01b first)

It writes eval/results/failures/: failure_cases.json and two figures. The study
databases are opened with immutable=1, so they are never changed.

Wrong labels are scored as in notebook 03: same class, mask IoU >= 0.5, best
first. The CAUSE of each one is a judgement from looking at the images, not a
measurement; it is listed in CAUSES below, so anyone can check it. The causes were
suggested by Claude (AI) and reviewed by Yuvraj, who also made the labels.
"""

import json
import re
import sqlite3
import sys
import textwrap
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pycocotools.coco import COCO

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
RES = ROOT / "eval" / "results"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else RES / "failures"
OUT.mkdir(parents=True, exist_ok=True)

CONF, IOU = 0.35, 0.5                       # the app's default slider; notebook 02 and 03's threshold
CLASSES = ["person", "car", "bicycle", "dog", "chair"]
MIN_AREA = 32 * 32
GREEN, RED, YELLOW = "#22c55e", "#ef4444", "#f4c21b"

OUTLINE = "outline does not fit the object"
OBJECT = "wrong object"
COCO_DIFFERS = "COCO labels it differently or not at all"
# (study, label id) -> cause, what the image shows
CAUSES = {
    ("pilot", "coco_000000255536", "manual"): (OUTLINE, "the right chair, but the gaps between its legs are filled in"),
    ("pilot", 34): (OUTLINE, "covers only about a quarter of a person"),
    ("pilot", 35): (OBJECT, "mostly covers what COCO labels a backpack"),
    ("balanced", "coco_000000031620", "manual"): (OUTLINE, "only the upper part of the person"),
    ("balanced", "coco_000000375278", "manual"): (COCO_DIFFERS, "people on magazine covers; COCO labels the magazines as books"),
    ("balanced", "coco_000000395701", "manual"): (COCO_DIFFERS, "an armchair; COCO labels it as a couch"),
    ("balanced", 22): (OUTLINE, "a messy outline across the chair, the person and the table"),
    ("balanced", 24): (OUTLINE, "the right chair, but the outline misses its back"),
    ("balanced", 26): (COCO_DIFFERS, "a person in a framed photo; COCO does not label them"),
    ("balanced", 33): (COCO_DIFFERS, "a person in a bus window; COCO does not label them"),
    ("balanced", 38): (OUTLINE, "a passenger together with parts of another rider and the motorbike"),
    ("balanced", 39): (OUTLINE, "two riders and their motorbikes in one outline"),
}

coco = COCO(str(ROOT / "eval/data/instances_val2017.json"))
NAMES = {c["id"]: c["name"] for c in coco.loadCats(coco.getCatIds())}
SETS = {"pilot": json.loads((ROOT / "eval/data/subsets.json").read_text()),
        "balanced": json.loads((ROOT / "eval/data/subsets_balanced.json").read_text())}
MODEL_IMAGES = SETS["pilot"]["model"]


def size_bin(area):
    return "small" if area < 32 ** 2 else "medium" if area < 96 ** 2 else "large"


def box_iou(a, b):                                    # [x, y, w, h]
    iw = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    ih = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = iw * ih
    return inter / (a[2] * a[3] + b[2] * b[3] - inter) if inter else 0.0


def poly_mask(points, h, w):                          # as evallib.polygon_to_mask
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [np.round(np.asarray(points, np.float64) - 0.5).astype(np.int32)], 1)
    return m.astype(bool)


def mask_iou(a, b):
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 0.0


# ---------------------------------------------------------------- 1. the detectors at 35%


def detector_failures(key):
    """Greedy matching per image and class, highest score first (notebook 02's rule)."""
    dets = defaultdict(list)
    for d in json.loads((RES / f"detections_{key}.json").read_text()):
        if d["score"] >= CONF:
            dets[d["image_id"]].append(d)
    real_n, found_n, kinds, examples = Counter(), Counter(), Counter(), defaultdict(list)
    missed = {}
    tp = fp = 0
    for i in MODEL_IMAGES:
        anns = coco.loadAnns(coco.getAnnIds(imgIds=i))
        real = [a for a in anns if not a["iscrowd"]]
        crowd = [a for a in anns if a["iscrowd"]]
        real_n.update(size_bin(a["area"]) for a in real)
        used = set()
        for d in sorted(dets[i], key=lambda d: -d["score"]):
            best, best_iou = None, IOU
            for a in real:
                if a["id"] not in used and a["category_id"] == d["category_id"]:
                    v = box_iou(d["bbox"], a["bbox"])
                    if v >= best_iou:
                        best, best_iou = a, v
            if best is not None:
                used.add(best["id"])
                found_n[size_bin(best["area"])] += 1
                tp += 1
            elif any(c["category_id"] == d["category_id"] and box_iou(d["bbox"], c["bbox"]) >= IOU for c in crowd):
                pass
            else:
                fp += 1
                same = max((box_iou(d["bbox"], a["bbox"]) for a in real if a["category_id"] == d["category_id"]), default=0)
                others = [(box_iou(d["bbox"], a["bbox"]), a) for a in real if a["category_id"] != d["category_id"]]
                other = max(others, key=lambda t: t[0], default=(0, None))
                kind = ("right class, but a repeat or a box that does not fit" if same >= 0.1 else
                        "right place, wrong class" if other[0] >= IOU else "no matching COCO object")
                kinds[kind] += 1
                examples[kind].append((d["score"], i, d, other[1] if kind == "right place, wrong class" else None))
        missed[i] = [a for a in real if a["id"] not in used]
    total = sum(real_n.values())
    return {"precision": tp / (tp + fp), "recall": tp / total, "wrong boxes": fp, "kinds of wrong box": dict(kinds),
            "found by size": {s: {"found": found_n[s], "real": real_n[s], "share": found_n[s] / real_n[s]}
                              for s in ("small", "medium", "large")}}, examples, missed, dets


# ---------------------------------------------------------------- 2. SAM


def sam_failures(path):
    d = pd.read_csv(path)
    out = {"objects": len(d), "IoU < 0.5 after 1 click": int((d["iou@1"] < .5).sum()),
           "IoU < 0.5 after 5 clicks": int((d["iou@5"] < .5).sum()), "IoU < 0.5 from a box": int((d["iou_box"] < .5).sum()),
           "worse after 5 clicks than after 1": int((d["iou@5"] < d["iou@1"] - 1e-9).sum()),
           "... by more than 0.05 IoU": int((d["iou@5"] < d["iou@1"] - 0.05).sum())}
    if "size" in d:
        out["size of objects < 0.5 after 5 clicks"] = dict(Counter(d.loc[d["iou@5"] < .5, "size"]))
        out["objects by size"] = dict(Counter(d["size"]))
    return out


# ---------------------------------------------------------------- 3. the effort studies


def study_failures(study, folder):
    S = SETS[study]
    half = {i: "manual" for i in S["effort_a"]} | {i: "assisted" for i in S["effort_b"]}
    base = ROOT / "eval/studies" / folder
    con = sqlite3.connect((base / "annotator.db").resolve().as_uri() + "?immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    cls = {r["id"]: r["name"].lower() for r in con.execute("SELECT * FROM classes")}
    images = [dict(r) for r in con.execute("SELECT * FROM images")]
    anns = [dict(r) for r in con.execute("SELECT * FROM annotations")]
    con.close()

    # how each AI label was accepted: the log has sug_accept just before its ann_create
    events = [json.loads(line) for line in (base / "logs/events.jsonl").read_text(encoding="utf-8").splitlines() if line]
    how, last = {}, None
    for e in sorted((e for e in events if "t" in e), key=lambda e: e["t"]):
        if e["event"] == "sug_accept":
            last = e
        elif e["event"] == "ann_create" and last is not None and e.get("source") in ("yolo", "yolo+sam"):
            how[e["ann"]] = {"how": last["how"], "score": last["score"]}
            last = None

    wrong, missed = [], []
    for img in images:
        cid = int(re.search(r"(\d{12})", img["name"]).group(1))
        if cid not in half:
            continue
        h, w = img["height"], img["width"]
        gts = [a for a in coco.loadAnns(coco.getAnnIds(imgIds=cid, catIds=coco.getCatIds(catNms=CLASSES)))]
        masks = {a["id"]: coco.annToMask(a).astype(bool) for a in gts}
        mine = [a for a in anns if a["image_id"] == img["id"]]
        mm = {a["id"]: poly_mask(json.loads(a["points"]), h, w) for a in mine}
        pairs = sorted(((mask_iou(mm[a["id"]], masks[g["id"]]), a["id"], g["id"]) for a in mine for g in gts
                        if NAMES[g["category_id"]] == cls[a["class_id"]]), reverse=True)
        ua, ug = set(), set()
        for v, x, y in pairs:
            if v >= IOU and x not in ua and y not in ug:
                ua.add(x)
                ug.add(y)
        for a in mine:
            if a["id"] in ua:
                continue
            manual = a["source"] == "manual"
            stem = f"coco_{cid:012d}"
            cause, note = CAUSES[(study, stem, "manual") if manual else (study, a["id"])]
            wrong.append({"study": study, "mode": half[cid], "image": stem, "label": cls[a["class_id"]],
                          "label id": a["id"], "drawn by": "hand" if manual else "YOLOE + SAM",
                          "accepted with": how.get(a["id"], {}).get("how"), "YOLOE score": how.get(a["id"], {}).get("score"),
                          "changed after it was saved": a["updated_at"] != a["created_at"], "cause": cause, "what it shows": note,
                          "_file": base / "images" / img["file"], "_points": json.loads(a["points"]), "_cid": cid})
        for g in gts:
            if not g["iscrowd"] and g["area"] >= MIN_AREA and g["id"] not in ug:
                missed.append({"study": study, "mode": half[cid], "image": f"coco_{cid:012d}",
                               "class": NAMES[g["category_id"]], "size": size_bin(g["area"])})
    return wrong, missed


# ---------------------------------------------------------------- figures


def crop(ax, im, x0, y0, x1, y1, pad=0.5, least=50):
    p = max(least, pad * max(x1 - x0, y1 - y0))
    ax.imshow(im)
    ax.set_xlim(max(0, x0 - p), min(im.shape[1], x1 + p))
    ax.set_ylim(min(im.shape[0], y1 + p), max(0, y0 - p))
    ax.axis("off")


def outline(ax, points, colour, lw=3):
    q = np.vstack([points, points[:1]])
    ax.plot(q[:, 0], q[:, 1], color=colour, lw=lw)


def rect(ax, b, colour, text=None, ls="-", lw=2.5):
    ax.add_patch(plt.Rectangle(b[:2], b[2], b[3], fill=False, ec=colour, lw=lw, ls=ls))
    if text:
        ax.text(b[0], b[1], text, fontsize=11, va="bottom", color="black", clip_on=True,
                bbox=dict(facecolor=colour, edgecolor="none", pad=1.5))


def effort_figure(wrong):
    pick = [("pilot", 35), ("balanced", 39), ("balanced", 22), ("balanced", 26),
            ("balanced", "coco_000000375278"), ("balanced", "coco_000000395701")]
    fig, axs = plt.subplots(2, 3, figsize=(15, 10))
    for ax, (study, ident) in zip(axs.flat, pick):
        f = next(x for x in wrong if x["study"] == study and ident in (x["label id"], x["image"]))
        im = cv2.cvtColor(cv2.imread(str(f["_file"])), cv2.COLOR_BGR2RGB)
        p = np.array(f["_points"])
        for a in coco.loadAnns(coco.getAnnIds(imgIds=f["_cid"], iscrowd=False)):
            for s in a["segmentation"]:
                outline(ax, np.array(s).reshape(-1, 2), GREEN, 1.5)
        outline(ax, p, RED)
        crop(ax, im, p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max())
        via = "drawn by hand" if f["drawn by"] == "hand" else {"all": "Accept all", "list": "accepted from the list"}.get(
            f["accepted with"], str(f["accepted with"]))
        ax.set_title(f"\"{f['label']}\" ({via})\n" + textwrap.fill(f["what it shows"], 42), fontsize=11)
    fig.suptitle("Labels counted as wrong: saved label (red) and COCO's outlines (green)", fontsize=14)
    plt.tight_layout()
    plt.savefig(OUT / "effort_failures.png", dpi=110)
    plt.close(fig)


def detector_figure(results):
    fig, axs = plt.subplots(2, 3, figsize=(16, 11))
    chosen = {}
    for row, (key, title) in enumerate((("yolo11n", "YOLO11n"), ("yoloe", "YOLOE"))):
        _, examples, missed, dets = results[key]
        i = max(missed, key=lambda k: (sum(size_bin(a["area"]) == "small" for a in missed[k]), -k))
        n_small = sum(size_bin(a["area"]) == "small" for a in missed[i])
        ax = axs[row, 0]
        ax.imshow(cv2.cvtColor(cv2.imread(str(ROOT / f"eval/data/images/coco_{i:012d}.jpg")), cv2.COLOR_BGR2RGB))
        for a in missed[i]:
            rect(ax, a["bbox"], RED, ls="--", lw=1.5)
        for d in dets[i]:
            rect(ax, d["bbox"], YELLOW, lw=1.5)
        ax.axis("off")
        ax.set_title(f"{title}: the image with the most missed small objects\n"
                     f"{len(missed[i])} missed ({n_small} small)", fontsize=11)
        chosen[f"{key}: most missed small objects"] = {"image": i, "missed": len(missed[i]), "small": n_small}
        for col, kind in ((1, "right place, wrong class"), (2, "no matching COCO object")):
            score, i, d, real = max(examples[kind], key=lambda t: (t[0], -t[1]))
            ax = axs[row, col]
            im = cv2.cvtColor(cv2.imread(str(ROOT / f"eval/data/images/coco_{i:012d}.jpg")), cv2.COLOR_BGR2RGB)
            x, y, w, h = d["bbox"]
            crop(ax, im, x, y, x + w, y + h)
            rect(ax, d["bbox"], YELLOW, f"{NAMES[d['category_id']]} {score:.0%}")
            extra = ""
            if real is not None:
                rect(ax, real["bbox"], GREEN, ls="--")
                extra = f"; COCO says: {NAMES[real['category_id']]}"
            ax.set_title(f"{title}: highest-scoring box with\n{kind}{extra}", fontsize=11)
            chosen[f"{key}: {kind}"] = {"image": i, "said": NAMES[d["category_id"]], "score": score,
                                        "COCO says": NAMES[real["category_id"]] if real is not None else None}
    fig.suptitle("Detector mistakes at 35% on COCO: suggestion (yellow), missed object (red, dashed), COCO's box (green, dashed)",
                 fontsize=13)
    plt.tight_layout()
    plt.savefig(OUT / "detector_failures.png", dpi=110)
    plt.close(fig)
    return chosen


# ---------------------------------------------------------------- run

det = {k: detector_failures(k) for k in ("yolo11n", "yoloe")}
wrong, missed = [], []
for study, folder in (("pilot", "data_study"), ("balanced", "data_study2")):
    w_, m_ = study_failures(study, folder)
    wrong += w_
    missed += m_

# the counts must be the ones notebook 03 reports
for study in ("pilot", "balanced"):
    d = pd.read_csv(RES / f"effort_per_image_{study}.csv")
    for mode in ("manual", "assisted"):
        e = d[d["mode"] == mode]
        a = sum(x["study"] == study and x["mode"] == mode for x in wrong)
        b = sum(x["study"] == study and x["mode"] == mode for x in missed)
        assert a == e["wrong"].sum() and b == e["required"].sum() - e["found"].sum(), (study, mode, a, b)
print("wrong and missed labels match notebook 03 in all four halves")

effort_figure(wrong)
chosen = detector_figure(det)
assisted = [x for x in wrong if x["drawn by"] != "hand"]
report = {
    "detectors at 35%": {k: v[0] for k, v in det.items()},
    "detector figure": chosen,
    "SAM on COCO": sam_failures(RES / "sam_clicks.csv"),
    "SAM on polyps": sam_failures(RES / "kvasir/sam_clicks.csv"),
    "effort studies": {
        "wrong labels": {m: sum(x["mode"] == m for x in wrong) for m in ("manual", "assisted")},
        "causes (judgement)": {m: dict(Counter(x["cause"] for x in wrong if x["mode"] == m)) for m in ("manual", "assisted")},
        "wrong AI labels, accepted with": dict(Counter(x["accepted with"] for x in assisted)),
        "wrong AI labels changed after they were saved": sum(x["changed after it was saved"] for x in assisted),
        "missed objects": {f"{s}, {m}": dict(Counter(f"{x['class']} ({x['size']})" for x in missed if (x["study"], x["mode"]) == (s, m)))
                           for s in ("pilot", "balanced") for m in ("manual", "assisted")},
        "every wrong label": [{k: v for k, v in x.items() if not k.startswith("_")} for x in wrong],
    },
}
(OUT / "failure_cases.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k != "effort studies"}, indent=1, default=float))
print(json.dumps({k: v for k, v in report["effort studies"].items() if k != "every wrong label"}, indent=1))
print("written to", OUT)
