"""AI illustrations with SDXL-Turbo (runs inside tools/sdxl). In: {"images": [{"prompt", "out", "seed"}],
"width", "height", "steps", "model"?}. Out: {"images": [{"out", "ok", "error"?}], "device", "took"}.

SDXL-Turbo (Stability AI Community License) makes a picture in 1-4 steps. On a 6 GB card the model is
moved to the graphics card one part at a time (CPU offload), and the fp16-safe VAE (madebyollin, MIT) is
used so half precision never gives black images. Pictures are stylised illustrations with no text: Jarvis
draws the numbers and words itself, on top.

"model": "realvis" uses RealVisXL V5.0 Lightning (CreativeML Open RAIL++-M) instead: an SDXL model that draws
objects and machines much more cleanly in 5 steps with a little guidance (1.5), so the negative prompt works too.
It is OFF until Connor approves a sample (config "art_model").

An image may carry "allow_people": true (a picture about people): its negative prompt then leaves out people,
faces and hands.

An image may carry "ref" (a picture path) and "ref_scale": the picture is then drawn LOOKING AT that reference
picture through IP-Adapter Plus for SDXL (h94/IP-Adapter, Apache-2.0, ~1.9 GB with its image encoder, downloaded once
to D:), so a returning object (the bed, the car) keeps the same model in every shot. Pictures in the same job without
a "ref" are drawn as before (the adapter is set to 0 for them). If the adapter can't load, every picture is still
drawn from its words alone and the answer says why ("ref_error").

An image may also carry "guide" (a real photo's path) and "guide_scale": the picture then follows the photo's
outlines (edges found here, no extra package) through ControlNet Canny SDXL small (diffusers, CreativeML Open
RAIL++-M, ~0.6 GB to D:), so a real machine or place gets its true shape in the Short's own style. Same fallback
("guide_error").

"model": "lightning" uses SDXL-Lightning 4-step (ByteDance, CreativeML Open RAIL++-M) on top of SDXL 1.0 base
(~7 GB to D:): sharper than SDXL-Turbo at the same 4 steps. OFF until Connor approves a sample (config "art_model")."""
import json
import os
import sys
import threading
import time
from pathlib import Path

pin, pout = sys.argv[1], sys.argv[2]
job = json.load(open(pin))
NEGATIVE = "text, letters, words, numbers, watermark, logo, brand mark, trademark, signature, caption, blurry, people, face, hands"
# "a person on a beach" came out nearly undressed (Short 127, 2026-12-22): said first, so it is never cut off the end
NEGATIVE_REALVIS = ("nudity, swimwear, " + NEGATIVE + ", deformed, distorted, disfigured, broken, melted, twisted, extra parts, missing "
                    "parts, bad proportions, low quality, worst quality, jpeg artifacts, cartoon, sketch")
MODEL = job.get("model") or "turbo"


def without_people(neg):
    """The "don't draw" list for a picture that is ABOUT people (a packed crowd, "more than 7,000 of you", a person
    for scale): people, faces and hands come off it, or the model fights the picture's own words (2026-12-21)."""
    return ", ".join(w for w in neg.split(", ") if w not in ("people", "face", "hands"))


# ---------- reading the model off a hard drive in one go (2026-12-22) ----------
# On Connor's PC the model lives on a hard drive. Loading it there asks for many small pieces at once, which slows a
# hard drive to a third of its speed: a load took ~2 min, against ~20 s when Windows still had the files in memory.
# So the files are first read start to finish, one at a time, in the order they are loaded (while torch is still being
# imported). This only fills the system's own file cache: the model and its pictures are the same.
WARM_SPARE = 2.0         # GB of memory left alone; files that don't fit in the rest are read the usual way


def model_files(hub, model, half=True, refs=False, guides=False):
    """The weight files this job will load, in loading order, out of the Hugging Face cache folder `hub`."""
    end = ".fp16.safetensors" if half else ".safetensors"
    main = {"realvis": "SG161222/RealVisXL_V5.0_Lightning", "lightning": "stabilityai/stable-diffusion-xl-base-1.0"
            }.get(model, "stabilityai/sdxl-turbo")
    want = [("madebyollin/sdxl-vae-fp16-fix", "diffusion_pytorch_model.safetensors")]
    if guides:
        want.append(("diffusers/controlnet-canny-sdxl-1.0-small", "diffusion_pytorch_model.safetensors"))
    if model == "lightning":
        want.append(("ByteDance/SDXL-Lightning", "sdxl_lightning_4step_unet.safetensors"))
    want += [(main, "text_encoder/model" + end), (main, "text_encoder_2/model" + end)]
    if model != "lightning":
        want.append((main, "unet/diffusion_pytorch_model" + end))
    if refs:
        want += [("h94/IP-Adapter", "models/image_encoder/model.safetensors"),
                 ("h94/IP-Adapter", "sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors")]
    out = []
    for repo, name in want:
        home = Path(hub) / ("models--" + repo.replace("/", "--"))
        try:                                       # the version in use, as from_pretrained picks it
            f = home / "snapshots" / (home / "refs" / "main").read_text().strip() / name
            if f.is_file():
                out.append(f)
        except OSError:
            pass
    return out


def free_ram_gb():
    """Memory Windows can still hand out (its file cache included), or None elsewhere: only Connor's PC needs this."""
    if sys.platform != "win32":
        return None
    import ctypes

    class Mem(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "avail", "total_page", "avail_page", "total_virtual",
                                              "avail_virtual", "avail_ext")]
    m = Mem()
    m.size = ctypes.sizeof(m)
    return m.avail / 2 ** 30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None


def read_ahead(files, room_gb, said):
    """Reads the files once, start to finish, as long as they fit in room_gb. Never raises."""
    t, done = time.time(), 0
    try:
        buf = bytearray(8 << 20)
        for f in files:
            size = os.path.getsize(f)
            if done + size > room_gb * 2 ** 30:
                break
            with open(f, "rb", buffering=0) as h:
                while h.readinto(buf):
                    pass
            done += size
    except Exception:
        pass
    said.update(gb=round(done / 2 ** 30, 1), seconds=round(time.time() - t, 1))


def start_read_ahead(said):
    try:
        free = free_ram_gb()
        if free is None:
            return None
        hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
            os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
        files = model_files(hub, MODEL, True, any(im.get("ref") for im in job["images"]),
                            any(im.get("guide") for im in job["images"]))
        th = threading.Thread(target=read_ahead, args=(files, free - WARM_SPARE, said), daemon=True)
        th.start()
        return th
    except Exception:
        return None


warm = {}
warming = start_read_ahead(warm)

try:
    import torch
    from diffusers import AutoencoderKL, AutoPipelineForText2Image
    t0 = time.time()
    cuda = torch.cuda.is_available()
    dtype = torch.float16 if cuda else torch.float32
    if warming is not None:
        warming.join()                             # two readers at once would slow the drive down again
    vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=dtype)
    guides = [im for im in job["images"] if im.get("guide")]
    guide_error, controlnet = None, None
    if guides:
        try:
            from diffusers import ControlNetModel
            controlnet = ControlNetModel.from_pretrained("diffusers/controlnet-canny-sdxl-1.0-small", torch_dtype=dtype)
        except Exception as e:
            guide_error, guides = f"{type(e).__name__}: {e}"[:300], []

    def load(repo, **kw):
        if controlnet is not None:
            from diffusers import StableDiffusionXLControlNetPipeline
            return StableDiffusionXLControlNetPipeline.from_pretrained(repo, controlnet=controlnet, vae=vae,
                                                                       torch_dtype=dtype, **kw)
        return AutoPipelineForText2Image.from_pretrained(repo, vae=vae, torch_dtype=dtype, **kw)
    if MODEL == "realvis":
        from diffusers import DPMSolverMultistepScheduler
        pipe = load("SG161222/RealVisXL_V5.0_Lightning", variant="fp16" if cuda else None)
        # the model card's "DPM++ SDE Karras", without needing torchsde
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, algorithm_type="sde-dpmsolver++",
                                                                 use_karras_sigmas=True)
        guidance, negative = 1.5, NEGATIVE_REALVIS
    elif MODEL == "lightning":
        from diffusers import EulerDiscreteScheduler
        from diffusers import UNet2DConditionModel
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file
        base = "stabilityai/stable-diffusion-xl-base-1.0"
        # the full 4-step UNet (not the LoRA, which would need the extra "peft" package)
        unet = UNet2DConditionModel.from_config(UNet2DConditionModel.load_config(base, subfolder="unet")).to(dtype)
        unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_4step_unet.safetensors")))
        pipe = load(base, unet=unet, variant="fp16" if cuda else None)
        # the model card's setting: Euler with "trailing" timesteps, no guidance
        pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
        guidance, negative = 0.0, NEGATIVE
    else:
        pipe = load("stabilityai/sdxl-turbo", variant="fp16" if cuda else None)
        guidance, negative = 0.0, NEGATIVE
    refs = [im for im in job["images"] if im.get("ref")]
    ref_error = None
    if refs:
        # loaded before the offload below, so its image encoder is moved to the card one layer at a time as well
        try:
            pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                                 weight_name="ip-adapter-plus_sdxl_vit-h.safetensors",
                                 image_encoder_folder="models/image_encoder")
        except Exception as e:
            ref_error, refs = f"{type(e).__name__}: {e}"[:300], []
    vram = torch.cuda.get_device_properties(0).total_memory / 2 ** 30 if cuda else 0
    mode = "gpu"
    if cuda and vram < 8:
        # 6 GB cards (with the desktop holding ~1 GB): move one layer at a time to the card. Slower than whole-
        # model offload, but SDXL's 2.6 GB UNet never has to fit at once.
        pipe.enable_sequential_cpu_offload()
        mode = "sequential offload"
    elif cuda and vram < 12:
        pipe.enable_model_cpu_offload()
        mode = "model offload"
    elif cuda:
        pipe.to("cuda")
    from PIL import Image, ImageFilter
    BLANK = Image.new("RGB", (224, 224), (128, 128, 128))
    REF_IMAGES, EDGES = {}, {}

    def edges(path, w, h):
        """White outlines on black, the way the Canny ControlNet expects (Sobel-style edges, the strongest ~12%)."""
        import numpy as np
        im = Image.open(path).convert("L")
        sw, sh = im.size
        scale = max(w / sw, h / sh)                    # cover the picture's frame, centred, like framed photos
        im = im.resize((max(w, round(sw * scale)), max(h, round(sh * scale))))
        left, top = (im.width - w) // 2, (im.height - h) // 2
        im = im.crop((left, top, left + w, top + h)).filter(ImageFilter.GaussianBlur(1.2))
        e = np.asarray(im.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
        e[:2, :] = e[-2:, :] = 0
        e[:, :2] = e[:, -2:] = 0
        cut = max(np.percentile(e, 88), 8.0)
        return Image.fromarray(((e >= cut) * 255).astype("uint8")).convert("RGB")
    pipe.enable_vae_slicing()
    pipe.enable_vae_tiling()
    pipe.set_progress_bar_config(disable=True)
    out = []
    for im in job["images"]:
        err = None
        extra = {}
        if refs:
            ref = im.get("ref")
            if ref and ref not in REF_IMAGES:
                try:
                    REF_IMAGES[ref] = Image.open(ref).convert("RGB")
                except Exception:
                    REF_IMAGES[ref] = None
            ref_img = REF_IMAGES.get(ref) if ref else None
            pipe.set_ip_adapter_scale(float(im.get("ref_scale", 0.55)) if ref_img is not None else 0.0)
            extra = {"ip_adapter_image": ref_img if ref_img is not None else BLANK}
        if controlnet is not None:
            W, H = int(job.get("width", 512)), int(job.get("height", 896))
            g_img = None
            if im.get("guide"):
                if im["guide"] not in EDGES:
                    try:
                        EDGES[im["guide"]] = edges(im["guide"], W, H)
                    except Exception:
                        EDGES[im["guide"]] = None
                g_img = EDGES[im["guide"]]
            extra["image"] = g_img if g_img is not None else Image.new("RGB", (W, H))
            extra["controlnet_conditioning_scale"] = float(im.get("guide_scale", 0.6)) if g_img is not None else 0.0
        for attempt in range(2):
            try:
                g = torch.Generator("cpu").manual_seed(int(im.get("seed", 7)))
                with torch.inference_mode():
                    img = pipe(prompt=im["prompt"], negative_prompt=without_people(negative) if im.get("allow_people")
                               else negative,
                               num_inference_steps=int(job.get("steps", 4)), guidance_scale=guidance,
                               width=int(job.get("width", 512)), height=int(job.get("height", 896)),
                               generator=g, **extra).images[0]
                img.save(im["out"])
                err = None
                break
            except torch.cuda.OutOfMemoryError as e:     # free what's cached and try that picture once more
                err = f"OutOfMemoryError: {e}"
                if cuda:
                    torch.cuda.empty_cache()
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
                break
        if cuda:
            torch.cuda.empty_cache()
        out.append({"out": im["out"], "ok": err is None, **({"error": err[:300]} if err else {})})
    json.dump({"images": out, "model": MODEL, **({"read_ahead": warm} if warm else {}), **({"ref_error": ref_error} if ref_error else {}),
               **({"guide_error": guide_error} if guide_error else {}), "device": (torch.cuda.get_device_name(0) + f" ({mode})") if cuda else "cpu",
               "took": round(time.time() - t0, 1)}, open(pout, "w"))
except Exception as e:
    json.dump({"error": f"{type(e).__name__}: {e}"}, open(pout, "w"))
