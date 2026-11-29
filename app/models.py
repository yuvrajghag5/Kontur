"""The AI models behind the assisted tools.

Phase 3: click-to-segment with MobileSAM (Zhang et al. 2023, "Faster Segment
Anything"), a distilled version of Meta's Segment Anything (Kirillov et al.
2023). It is loaded through the Ultralytics library.

How a click becomes an outline:
1. When an image opens in assisted mode, its embedding is computed once by
   SAM's image encoder (`prepare`). This is the slow step.
2. Each click, or a box, runs only SAM's light prompt decoder on that cached
   embedding (`segment`), so it answers quickly.
3. The mask is turned into one polygon: the outline of its largest piece,
   simplified to about a pixel. The UI then treats it like a hand-drawn polygon.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np

# All pretrained weights live in one folder, weights/ in the project root.
# They are used as published, never retrained (fingerprints: docs/tech.md).
# Ultralytics downloads a missing file into the exact path it is given, so a
# fresh copy of the project fills this folder on its first start.
WEIGHTS_DIR = Path(__file__).resolve().parent.parent / "weights"
SAM_WEIGHTS = "mobile_sam.pt"       # "sam2.1_t.pt" also works (--sam)
TEXT_ENCODER = "mobileclip_blt.ts"  # YOLOE's text encoder (MobileCLIP), 600 MB


def weight_path(name: str) -> str:
    """A bare file name -> weights/<name>; a path with a folder is kept as given."""
    p = Path(name)
    if p.parent == Path("."):
        WEIGHTS_DIR.mkdir(exist_ok=True)
        p = WEIGHTS_DIR / p
    return str(p)


class SamError(RuntimeError):
    pass


# ONE lock for ALL model work, SAM and both detectors together.
# Measured in the balanced study (25 Nov): opening an image started SAM's encode
# and YOLOE's detection at the same time, in two server threads. Each PyTorch call
# tries to use every CPU core, so they fought: YOLOE took up to 5.3 s and the
# encode up to 10 s, against 0.19 s and 0.83 s measured one at a time
# (notebook 02). Taking turns is faster for both than running side by side.
INFERENCE_LOCK = threading.RLock()


class _Turn:
    """`with _Turn() as t:` waits for the models to be free; t.wait_ms is how long
    this request queued behind other model work (logged, so waiting is visible)."""

    def __enter__(self):
        t0 = time.perf_counter()
        INFERENCE_LOCK.acquire()
        self.wait_ms = round((time.perf_counter() - t0) * 1000, 1)
        return self

    def __exit__(self, *exc):
        INFERENCE_LOCK.release()


class ClickSegmenter:
    """One SAM predictor, holding the embedding of one image at a time."""

    def __init__(self, weights: str = SAM_WEIGHTS):
        self.weights = Path(weights).name      # the name shown in the UI and the log
        self.path = weight_path(weights)       # where the file is loaded from
        self._predictor = None
        self._image_key: tuple | None = None    # (path, mtime) of the image now embedded
        self.last_encode_ms: float | None = None
        self.state = "not loaded"               # not loaded / loading / ready / error: ...
        self.load_ms: float | None = None

    def warm_up(self) -> dict:
        """Load the model and run the encoder once on a tiny blank image.

        Called in the background when the server starts. Measured on 17 Nov: the
        first AI request took 61 s because it paid for the weight download, model
        build, torch's first-run setup and the real encode all at once, while the
        user was waiting. Warming up at start moves all but the real encode out of
        the user's way."""
        with _Turn():
            self.state = "loading"
            t0 = time.perf_counter()
            try:
                self._load().set_image(np.zeros((64, 64, 3), dtype=np.uint8))
                self._image_key = ("warm-up",)
            except Exception as e:
                self.state = f"error: {type(e).__name__}: {e}"
                raise
            self.load_ms = round((time.perf_counter() - t0) * 1000, 1)
            self.state = "ready"
            return {"load_ms": self.load_ms, "device": self.device}

    def _load(self):
        if self._predictor is None:
            # Imported here, not at module level: the manual tool must start and
            # work even if the model stack is missing or broken.
            if "sam2" in self.weights:
                from ultralytics.models.sam import SAM2Predictor as Predictor
            else:
                from ultralytics.models.sam import Predictor
            # conf=0: Ultralytics drops masks scoring at or below `conf`. We always
            # want SAM's answer, with its own score shown, not silence.
            self._predictor = Predictor(overrides=dict(
                model=self.path, task="segment", mode="predict", imgsz=1024,
                conf=0.0, save=False, verbose=False))
        return self._predictor

    @property
    def device(self) -> str:
        p = self._predictor
        return str(getattr(p, "device", "not loaded")) if p is not None else "not loaded"

    def prepare(self, image_path: Path) -> dict:
        """Embed an image (once). Returns timing so the UI and log can show it."""
        with _Turn() as turn:
            return {**self._prepare(image_path), "wait_ms": turn.wait_ms}

    def _prepare(self, image_path: Path) -> dict:
        key = (str(image_path), image_path.stat().st_mtime)
        if key == self._image_key:
            return {"cached": True, "encode_ms": 0.0}
        p = self._load()
        t0 = time.perf_counter()
        p.set_image(str(image_path))
        self._image_key = key
        self.last_encode_ms = round((time.perf_counter() - t0) * 1000, 1)
        self.state = "ready"
        return {"cached": False, "encode_ms": self.last_encode_ms}

    def segment(self, image_path: Path, points: list[list[float]] | None = None,
                labels: list[int] | None = None, box: list[list[float]] | None = None) -> dict:
        """Outline one object from clicks (1 = on the object, 0 = not on it)
        and/or a box [[x1, y1], [x2, y2]], all in image pixels."""
        if not points and not box:
            raise SamError("give at least one click or a box")
        if points and (labels is None or len(labels) != len(points)):
            raise SamError("every click needs a label (1 = object, 0 = background)")
        with _Turn() as turn:
            prep = self._prepare(image_path)
            p = self._predictor
            kwargs = {}
            if points:
                # Shape (1 object, k clicks, 2): all clicks describe the SAME object.
                kwargs["points"] = [[[float(x), float(y)] for x, y in points]]
                kwargs["labels"] = [[int(v) for v in labels]]
            if box:
                (x1, y1), (x2, y2) = box
                kwargs["bboxes"] = [[min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]]
            # A single click is ambiguous (the shirt, or the whole person?): ask
            # for SAM's three candidate masks and keep the best-scored, as the SAM
            # paper recommends. With more prompts, one mask is better.
            multi = bool(points) and len(points) == 1 and not box
            t0 = time.perf_counter()
            results = p(multimask_output=multi, **kwargs)
            decode_ms = round((time.perf_counter() - t0) * 1000, 1)

        r = results[0]
        if r.masks is None or len(r.masks.data) == 0:
            return {"polygon": None, "score": None, "area": 0, "decode_ms": decode_ms, **prep,
                    "wait_ms": turn.wait_ms}
        masks = r.masks.data.cpu().numpy().astype(bool)          # (n, H, W), original image size
        scores = r.boxes.data[:, 4].cpu().numpy()                 # SAM's own quality estimate
        best = int(np.argmax(scores))
        mask = masks[best]
        polygon = mask_to_polygon(mask)
        return {"polygon": polygon, "score": round(float(scores[best]), 3),
                "area": int(mask.sum()), "decode_ms": decode_ms, **prep, "wait_ms": turn.wait_ms}


class DetectError(RuntimeError):
    pass


# Phase 4: object suggestions. Two detectors behind one interface, chosen in
# the UI, so the evaluation can compare them on the same images.
DETECTORS = {
    "yolo11n": {
        "weights": "yolo11n.pt",
        "label": "YOLO11n · 80 COCO classes",
        "open_vocab": False,
        "about": "Fast closed-set detector trained on COCO. Suggests only the 80 COCO "
                 "classes, mapped to your class names where they match.",
    },
    "yoloe": {
        "weights": "yoloe-11s-seg.pt",
        "label": "YOLOE-11s · your class names",
        "open_vocab": True,
        "about": "Open-vocabulary detector: looks for whatever class names you have, "
                 "with no retraining. Broader training data, slower, more false alarms "
                 "on vague names.",
    },
}

# "Auto" is not a model: it picks one of the two above for each label
# (Detector.route) and shows their results together.
AUTO = "auto"
AUTO_LABEL = "Auto · best model for each label"
AUTO_ABOUT = ("Chooses for each label: YOLO11n if it knows the label, YOLOE if it does not. "
              "If your labels need both, both run and their results are shown together, "
              "which takes longer.")

# No label names live in this code. A closed-set detector (YOLO11n) brings its
# own list of class names inside its weights file; Kontur reads it from there at
# run time (Detector.vocabulary). The user's labels are whatever they type, saved
# per project.

def norm_label(name: str) -> str:
    """Compare labels loosely: case, extra spaces, "_" and "-" do not matter."""
    return " ".join(name.replace("_", " ").replace("-", " ").lower().split())


def match_name(name: str, vocabulary: list[str]) -> str | None:
    """The detector's own name for a user's label, if it has one: the same word,
    ignoring case and spacing, or its singular (a trailing "s" or "es" removed).
    Nothing fuzzier, so a match is never a surprise; the UI shows every match."""
    own = {norm_label(v): v for v in vocabulary}
    n = norm_label(name)
    for cand in (n, n[:-1] if n.endswith("s") else None, n[:-2] if n.endswith("es") else None):
        if cand and cand in own:
            return own[cand]
    return None


GUESSES = 3            # best guesses offered per custom label and image
GUESS_FLOOR = 0.001    # how low YOLOE looks for them
GUESS_REPEAT_IOU = 0.5 # a guess overlapping a same-label suggestion this much is a repeat
YOLOE_READY = 2        # label lists kept ready: all labels (+ decoys), and custom labels only


def _iou(a: list[list[float]], b: list[list[float]]) -> float:
    """Overlap of two [[x1, y1], [x2, y2]] boxes: 0 = none, 1 = the same box."""
    (ax1, ay1), (ax2, ay2) = a
    (bx1, by1), (bx2, by2) = b
    inter = max(0.0, min(ax2, bx2) - max(ax1, bx1)) * max(0.0, min(ay2, by2) - max(ay1, by1))
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def _read_boxes(result):
    """(box, score, class index) for each detection at least 2 px wide and high."""
    b = result.boxes
    for xyxy, score, cls in zip(b.xyxy.cpu().numpy(), b.conf.cpu().numpy(), b.cls.cpu().numpy().astype(int)):
        x1, y1, x2, y2 = (round(float(v), 1) for v in xyxy)
        if x2 - x1 >= 2 and y2 - y1 >= 2:
            yield [[x1, y1], [x2, y2]], round(float(score), 3), int(cls)


class Detector:
    """Loads each detector once, on first use or at start-up, and runs it."""

    def __init__(self, weights: dict[str, str] | None = None):
        self.cfg = {k: dict(v) for k, v in DETECTORS.items()}
        self._closed = next(k for k, c in self.cfg.items() if not c["open_vocab"])   # YOLO11n
        self._open = next(k for k, c in self.cfg.items() if c["open_vocab"])         # YOLOE
        for k, w in (weights or {}).items():
            self.cfg[k]["weights"] = w
        self._models: dict[str, object] = {}
        self._text_encoder = None                          # YOLOE's text encoder, loaded once
        # label list -> its ready-to-use Ultralytics predictor, most recently used last
        self._yoloe_ready: OrderedDict[tuple[str, ...], object] = OrderedDict()
        self.state = {k: "not loaded" for k in self.cfg}
        self.load_ms: dict[str, float | None] = {k: None for k in self.cfg}

    def info(self) -> list[dict]:
        out = [{"key": k, "label": c["label"], "weights": c["weights"], "open_vocab": c["open_vocab"],
                "about": c["about"], "state": self.state[k], "load_ms": self.load_ms[k]}
               for k, c in self.cfg.items()]
        # Auto works while at least one model does, so it has failed only if both have
        failed = [s for s in self.state.values() if s.startswith("error")]
        done = all(s == "ready" or s.startswith("error") for s in self.state.values())
        state = failed[0] if len(failed) == len(self.state) else "ready" if done else "loading"
        return out + [{"key": AUTO, "label": AUTO_LABEL, "weights": " + ".join(o["weights"] for o in out),
                       "open_vocab": True, "about": AUTO_ABOUT, "state": state, "load_ms": None}]

    def _model(self, key: str):
        if key not in self.cfg:
            raise DetectError(f"unknown detector '{key}'")
        if key not in self._models:
            self.state[key] = "loading"
            t0 = time.perf_counter()
            try:
                path = weight_path(self.cfg[key]["weights"])
                if self.cfg[key]["open_vocab"]:
                    from ultralytics import YOLOE
                    from ultralytics.nn.text_model import MobileCLIPTS
                    m = YOLOE(path)
                    # Ultralytics would look for the text encoder by bare name in
                    # the folder the server runs from, and load all 600 MB again on
                    # every class change. Load ours once, from weights/. It is attached
                    # to the model only while label names are embedded (_predict_yoloe).
                    device = next(m.model.parameters()).device
                    self._text_encoder = MobileCLIPTS(device, weight=weight_path(TEXT_ENCODER))
                    self._models[key] = m
                else:
                    from ultralytics import YOLO
                    self._models[key] = YOLO(path)
            except Exception as e:
                self.state[key] = f"error: {type(e).__name__}: {e}"
                raise
            self.load_ms[key] = round((time.perf_counter() - t0) * 1000, 1)
            self.state[key] = "ready"
        return self._models[key]

    def vocabulary(self) -> list[str]:
        """The class names the closed-set detector was trained on, read from its
        weights file (YOLO11n: COCO's 80). Empty if the model cannot load."""
        try:
            with _Turn():
                return list(self._model(self._closed).names.values())
        except Exception:
            return []

    def coverage(self, class_names: list[str]) -> list[dict]:
        """What each detector can do for each of the user's labels, for the badges."""
        vocab = self.vocabulary()
        return [{"name": n, "yolo11n": match_name(n, vocab), "yoloe": True} for n in class_names]

    def route(self, class_names: list[str]) -> dict[str, list[str]]:
        """Auto's choice, for each label: YOLO11n if it knows the name, else YOLOE.
        If two labels mean the same YOLO11n name ("cup", "cups"), it can only
        suggest one of them, so the second goes to YOLOE."""
        vocab = self.vocabulary()
        plan: dict[str, list[str]] = {self._closed: [], self._open: []}
        taken = set()
        for n in dict.fromkeys(n.strip() for n in class_names):
            if not n:
                continue
            own = match_name(n, vocab)
            if own and own not in taken:
                taken.add(own)
                plan[self._closed].append(n)
            else:
                plan[self._open].append(n)
        return plan

    def _detect_auto(self, image, class_names: list[str], conf: float, max_det: int, guesses: int) -> dict:
        """Run the model each label needs (one or both) and put the results
        together. Each suggestion says which model found it ("detector").

        - With both kinds of label, YOLOE looks only for the labels YOLO11n does not
          know. All of YOLO11n's names are its decoys, the user's known labels
          too: YOLOE can then name a known object correctly, and that box is
          dropped (YOLO11n suggests it), instead of calling it a new label.
        - "ignored" comes from YOLO11n when it ran. YOLOE's list would include
          the user's own known labels, because they are decoys there.
        - If one model fails, the other's results are still shown. "failed" says
          which one, and "unsupported" lists the labels nobody looked for."""
        with _Turn() as turn:                 # one turn for both models
            plan = self.route(class_names)
            if not any(plan.values()):
                raise DetectError("add at least one class first")
            runs: dict[str, dict] = {}
            failed: dict[str, str] = {}
            if self.state[self._closed].startswith("error"):   # its names are unknown: YOLOE gets every label
                failed[self._closed] = self.state[self._closed]
            for key, labels in plan.items():
                if not labels:
                    continue
                decoys = True if key == self._open and plan[self._closed] else "auto"
                try:
                    runs[key] = self.detect(key, image, labels, conf=conf, max_det=max_det,
                                            use_decoys=decoys, guesses=guesses)
                except Exception as e:
                    failed[key] = f"{type(e).__name__}: {e}"
            if not runs:
                raise RuntimeError("; ".join(failed.values()))
            vocab = self.vocabulary()

        shown = [{**s, "detector": key} for key, r in runs.items() for s in r["suggestions"]]
        shown.sort(key=lambda s: (bool(s.get("guess")), -s["score"]))        # guesses last
        ignored = runs.get(self._closed, runs.get(self._open))["ignored"]
        mine = {norm_label(n) for n in class_names}
        mine |= {norm_label(own) for n in class_names if (own := match_name(n, vocab))}
        return {"suggestions": shown,
                "ms": round(sum(r["ms"] for r in runs.values()), 1),
                "unsupported": [n for key in failed for n in plan[key]],
                "ignored": [g for g in ignored if norm_label(g["class_name"]) not in mine],
                "searches": sum(r["searches"] for r in runs.values()),
                "wait_ms": turn.wait_ms,
                "used": {key: plan[key] for key in runs}, "failed": failed}

    def decoys(self, user_names: list[str]) -> list[str]:
        """The detector vocabulary minus the user's labels: extra YOLOE prompts, so an
        object outside the user's labels gets a name of its own (and is dropped)."""
        vocab = self.vocabulary()
        taken = {norm_label(n) for n in user_names} | {norm_label(m) for n in user_names if (m := match_name(n, vocab))}
        return [v for v in vocab if norm_label(v) not in taken]

    def warm_up(self, key: str, class_names: list[str]) -> dict:
        """Load a detector and run it once on a blank image, so the first real
        suggestion does not pay for downloads and torch's first-run setup."""
        t0 = time.perf_counter()
        self.detect(key, np.zeros((64, 64, 3), dtype=np.uint8), class_names or ["object"], conf=0.5)
        return {"load_ms": self.load_ms[key], "warm_ms": round((time.perf_counter() - t0) * 1000, 1)}

    def _predict_yoloe(self, model, prompts: list[str], src, **kwargs):
        """Run YOLOE with these label names. Returns (result, milliseconds).

        Ultralytics drops its predictor (its own copy of the model, with the label
        names inside) whenever the names change, and building a new one is slow. A
        mixed project uses two label lists on every image, so the predictor of
        each recent list is kept and put back. The 600 MB text encoder is attached
        only while names are embedded; otherwise each predictor would copy it too.
        Call this while holding the model lock (_Turn)."""
        names = tuple(prompts)
        ready = self._yoloe_ready.get(names)
        if ready is not None:
            self._yoloe_ready.move_to_end(names)
            model.predictor = ready
        else:
            model.predictor = None
            while len(self._yoloe_ready) >= YOLOE_READY:
                self._yoloe_ready.popitem(last=False)        # drop the least recently used
            model.model.clip_model = self._text_encoder
            try:
                # cache_clip_model=True: use the encoder attached above (weights/)
                emb = model.model.get_text_pe(list(prompts), cache_clip_model=True)
            finally:
                model.model.clip_model = None
            model.set_classes(list(prompts), emb)
        t0 = time.perf_counter()
        result = model.predict(src, verbose=False, imgsz=640, **kwargs)[0]
        ms = (time.perf_counter() - t0) * 1000
        if ready is not None and model.predictor is not ready:
            # Ultralytics rebuilt the predictor, from whichever names were set last:
            # they may be the wrong ones. Start clean and set these names again.
            self._yoloe_ready.clear()
            return self._predict_yoloe(model, prompts, src, **kwargs)
        self._yoloe_ready[names] = model.predictor
        return result, ms

    def detect(self, key: str, image, class_names: list[str], conf: float = 0.35,
               max_det: int = 60, use_decoys: bool | str = "auto", guesses: int = GUESSES) -> dict:
        """Boxes for an image (a path, or an array for the warm-up), each with
        one of `class_names`. Returns the suggestions, the time taken, which of
        the user's classes this detector cannot suggest at all, and the objects
        it saw that are outside the user's classes ("ignored").

        key: "yolo11n", "yoloe", or "auto" (see _detect_auto, which also decides
        about decoys).
        use_decoys: "auto" (the app) = decoys only if at least one label is a name
        the closed-set detector knows; True / False force them on / off.
        guesses: for each *custom* label (one the closed-set detector does not
        know), also return up to `guesses` of its best boxes, flagged "guess";
        0 = none. Measured on Kvasir-SEG (eval/05, 28 Nov): for an unfamiliar label
        YOLOE's scores stay tiny (all < 0.05 for "polyp"), although without decoys
        its top box was right in 43 of the 58 images with any box, so a fixed cut
        hides exactly what would help.
        - Only custom labels: guesses are their best boxes below `conf`.
        - Custom labels prompted together with other names (familiar labels or
          decoys): those names can hide every custom box, because each box keeps
          only its best-scoring name (29 Nov: "bicycle" + "dragon fruit" gave 0
          guesses). So YOLOE searches a second time, for the custom labels alone.
          Nothing guards this search against wrong names, so ALL its boxes are
          guesses, whatever their score."""
        if key == AUTO:
            return self._detect_auto(image, class_names, conf, max_det, guesses)
        guess_for: list[str] = []           # the labels that get guesses
        guess_result = None                 # the second search, when there is one
        with _Turn() as turn:
            model = self._model(key)
            # index -> (user class name or None, detector's own name)
            if self.cfg[key]["open_vocab"]:
                names = [n for n in dict.fromkeys(n.strip() for n in class_names) if n]
                if not names:
                    raise DetectError("add at least one class first")
                # Decoys: the detector-vocabulary names the user did NOT choose.
                # Without them YOLOE must squeeze every object into one of the
                # user's few words, so an animal can come back named as a piece
                # of furniture. With its own name on offer, it is named correctly
                # and dropped (listed as "ignored").
                # But on an unfamiliar domain they backfire (eval/05: polyps were
                # called "person", "orange", "cake" and dropped), so by default they
                # are used only when some label is a familiar name.
                vocab = self.vocabulary()
                custom = [n for n in names if not match_name(n, vocab)]
                if use_decoys == "auto":
                    use_decoys = len(custom) < len(names)
                decoys = self.decoys(names) if use_decoys else []
                if guesses > 0:
                    guess_for = custom
                prompts = names + decoys
                label = {i: (n if i < len(names) else None, n) for i, n in enumerate(prompts)}
                unsupported: list[str] = []
                # one box per object: with decoys, a dog must not ALSO come back as a chair
                agnostic = bool(decoys)
            else:
                label = {i: (None, n) for i, n in model.names.items()}
                own_ids = {v: k for k, v in model.names.items()}
                taken, unsupported = set(), []
                for n in class_names:
                    target = match_name(n, list(own_ids))
                    if target not in own_ids:
                        unsupported.append(n)
                        continue
                    i = own_ids[target]
                    if i not in taken:
                        label[i] = (n, target)
                        taken.add(i)
                agnostic = False
            src = str(image) if isinstance(image, Path) else image
            dets = max(max_det, 100) if guess_for else max_det
            if self.cfg[key]["open_vocab"]:
                # second search: custom labels that share the first with other names
                second = bool(guess_for) and len(prompts) > len(custom)
                # only custom labels: one search, which looks much lower for guesses
                pconf = min(conf, GUESS_FLOOR) if guess_for and not second else conf
                r, ms = self._predict_yoloe(model, prompts, src, conf=pconf, max_det=dets,
                                            agnostic_nms=agnostic)
                if second:
                    guess_result, ms2 = self._predict_yoloe(model, custom, src, conf=GUESS_FLOOR,
                                                            max_det=dets, agnostic_nms=False)
                    ms += ms2
            else:
                t0 = time.perf_counter()
                r = model.predict(src, conf=conf, max_det=dets, verbose=False, imgsz=640,
                                  agnostic_nms=agnostic)[0]
                ms = (time.perf_counter() - t0) * 1000

        out, ignored = [], []
        for box, score, cls in _read_boxes(r):
            user_name, own_name = label.get(cls, (None, str(cls)))
            if user_name is None:       # an object outside the user's classes: report, don't suggest
                ignored.append({"class_name": own_name, "score": score})
                continue
            s = {"box": box, "score": score, "class_name": user_name}
            if own_name.lower() != user_name.strip().lower():
                s["matched_as"] = own_name          # the detector's own spelling of the user's label
            out.append(s)
        out.sort(key=lambda s: -s["score"])
        shown = [s for s in out if s["score"] >= conf]

        # where the guesses come from: the second search if there was one (any
        # score, minus repeats), otherwise this search's boxes below `conf`
        if guess_result is not None:
            pool = [{"box": box, "score": score, "class_name": custom[cls]}
                    for box, score, cls in _read_boxes(guess_result)]
            pool = [g for g in pool if not any(g["class_name"] == s["class_name"]
                                               and _iou(g["box"], s["box"]) > GUESS_REPEAT_IOU for s in shown)]
            pool.sort(key=lambda s: -s["score"])
        else:
            pool = [s for s in out if s["score"] < conf]
        for name in guess_for:
            for s in [s for s in pool if s["class_name"] == name][:guesses]:
                s["guess"] = True
                shown.append(s)
        ignored = [g for g in ignored if g["score"] >= conf]
        return {"suggestions": shown, "ms": round(ms, 1), "unsupported": unsupported, "ignored": ignored,
                "searches": 2 if guess_result is not None else 1, "wait_ms": turn.wait_ms}


def mask_to_polygon(mask: np.ndarray, tolerance: float = 1.0) -> list[list[float]] | None:
    """Outline of the mask's largest connected piece, as a polygon in image pixels.

    - Only the largest piece is kept: a click means one object, and SAM's stray
      specks would otherwise become separate polygons.
    - Holes are ignored, as in COCO's polygon format.
    - The outline is simplified (Douglas-Peucker) to about `tolerance` pixels,
      which keeps the polygon editable by hand.
    - Contour points are pixel indices; +0.5 moves them to pixel centres in the
      continuous image coordinates used everywhere else.
    """
    m = mask.astype(np.uint8)
    found = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contours = found[-2]                      # OpenCV 3 returns 3 values, 4+ returns 2
    if not contours:
        return None
    c = max(contours, key=cv2.contourArea)
    if cv2.contourArea(c) < 4:
        return None
    eps = max(tolerance, 0.002 * cv2.arcLength(c, True))
    c = cv2.approxPolyDP(c, eps, True)
    if len(c) < 3:
        return None
    return [[round(float(x) + 0.5, 2), round(float(y) + 0.5, 2)] for x, y in c.reshape(-1, 2)]
