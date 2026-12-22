"""Cuts the main object out of a real photo (runs inside tools/sdxl, which already has PyTorch and transformers).
In: {"images": [{"src", "out", "w"?, "h"?}]}. Out: {"images": [{"out", "ok", "share"?, "error"?}], "device", "took"}.

Segment Anything (SAM ViT-Base, Meta, Apache-2.0, ~0.4 GB downloaded once to D:) is asked for the main thing inside
the middle of the photo; the best mask is kept and the object is put, centred and whole, on a plain grey background
(w x h, default 512x896). That picture is the reference a returning real machine (a probe, a rocket) is drawn from
(IP-Adapter, see sdxl_worker.py), so its painted shots keep its true shape. A mask that is almost nothing or almost
the whole photo is refused (the photo has no clear single object)."""
import json
import sys
import time

pin, pout = sys.argv[1], sys.argv[2]
job = json.load(open(pin))
MODEL = "facebook/sam-vit-base"
MIN_SHARE, MAX_SHARE = 0.02, 0.85

try:
    import numpy as np
    import torch
    from PIL import Image
    from transformers import SamModel, SamProcessor
    t0 = time.time()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = SamModel.from_pretrained(MODEL).to(dev).eval()
    proc = SamProcessor.from_pretrained(MODEL)
    out = []
    for im in job["images"]:
        try:
            src = Image.open(im["src"]).convert("RGB")
            W, H = src.size
            box = [[[W * 0.05, H * 0.05, W * 0.95, H * 0.95]]]          # the main thing, not the frame's edges
            inp = proc(src, input_boxes=box, return_tensors="pt").to(dev)
            with torch.inference_mode():
                res = model(**inp, multimask_output=True)
            masks = proc.image_processor.post_process_masks(res.pred_masks.cpu(), inp["original_sizes"].cpu(),
                                                            inp["reshaped_input_sizes"].cpu())[0][0]
            scores = res.iou_scores.cpu()[0][0]
            shares = [float(m.float().mean()) for m in masks]
            ok = [k for k in range(len(shares)) if MIN_SHARE <= shares[k] <= MAX_SHARE]
            if not ok:
                raise ValueError(f"no single clear object (mask covers {max(shares):.0%} at most)")
            k = max(ok, key=lambda n: float(scores[n]))
            m = masks[k].numpy().astype(bool)
            ys, xs = np.where(m)
            x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
            if (x0 <= 2) + (y0 <= 2) + (x1 >= W - 2) + (y1 >= H - 2) >= 3:      # a close-up of a surface (Short 131's
                raise ValueError("no whole object: it runs off the photo")       # Vesta): its cut-out is a slab on grey
            obj = Image.fromarray(np.asarray(src)[y0:y1, x0:x1])
            alpha = Image.fromarray((m[y0:y1, x0:x1] * 255).astype("uint8"))
            w, h = int(im.get("w", 512)), int(im.get("h", 896))
            f = min(w * 0.8 / obj.width, h * 0.8 / obj.height)
            size = (max(1, round(obj.width * f)), max(1, round(obj.height * f)))
            canvas = Image.new("RGB", (w, h), (128, 128, 128))
            canvas.paste(obj.resize(size), ((w - size[0]) // 2, (h - size[1]) // 2), alpha.resize(size))
            canvas.save(im["out"])
            out.append({"out": im["out"], "ok": True, "share": round(shares[k], 3)})
        except Exception as e:
            out.append({"out": im.get("out"), "ok": False, "error": f"{type(e).__name__}: {e}"[:300]})
    json.dump({"images": out, "device": dev, "took": round(time.time() - t0, 1)}, open(pout, "w"))
except Exception as e:
    json.dump({"error": f"{type(e).__name__}: {e}"}, open(pout, "w"))
