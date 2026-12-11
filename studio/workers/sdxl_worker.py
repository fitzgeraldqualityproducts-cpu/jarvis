"""AI illustrations with SDXL-Turbo (runs inside tools/sdxl). In: {"images": [{"prompt", "out", "seed"}],
"width", "height", "steps", "model"?}. Out: {"images": [{"out", "ok", "error"?}], "device", "took"}.

SDXL-Turbo (Stability AI Community License) makes a picture in 1-4 steps. On a 6 GB card the model is
moved to the graphics card one part at a time (CPU offload), and the fp16-safe VAE (madebyollin, MIT) is
used so half precision never gives black images. Pictures are stylised illustrations with no text: Jarvis
draws the numbers and words itself, on top.

"model": "realvis" uses RealVisXL V5.0 Lightning (CreativeML Open RAIL++-M) instead: an SDXL model that draws
objects and machines much more cleanly in 5 steps with a little guidance (1.5), so the negative prompt works too.
It is OFF until Connor approves a sample (config "art_model").

An image may carry "ref" (a picture path) and "ref_scale": the picture is then drawn LOOKING AT that reference
picture through IP-Adapter Plus for SDXL (h94/IP-Adapter, Apache-2.0, ~1.9 GB with its image encoder, downloaded once
to D:), so a returning object (the bed, the car) keeps the same model in every shot. Pictures in the same job without
a "ref" are drawn as before (the adapter is set to 0 for them). If the adapter can't load, every picture is still
drawn from its words alone and the answer says why ("ref_error")."""
import json
import sys
import time

pin, pout = sys.argv[1], sys.argv[2]
job = json.load(open(pin))
NEGATIVE = "text, letters, words, numbers, watermark, logo, signature, caption, blurry, people, face, hands"
NEGATIVE_REALVIS = (NEGATIVE + ", deformed, distorted, disfigured, broken, melted, twisted, extra parts, missing "
                    "parts, bad proportions, low quality, worst quality, jpeg artifacts, cartoon, sketch")
MODEL = job.get("model") or "turbo"

try:
    import torch
    from diffusers import AutoencoderKL, AutoPipelineForText2Image
    t0 = time.time()
    cuda = torch.cuda.is_available()
    dtype = torch.float16 if cuda else torch.float32
    vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=dtype)
    if MODEL == "realvis":
        from diffusers import DPMSolverMultistepScheduler
        pipe = AutoPipelineForText2Image.from_pretrained("SG161222/RealVisXL_V5.0_Lightning", vae=vae,
                                                         torch_dtype=dtype, variant="fp16" if cuda else None)
        # the model card's "DPM++ SDE Karras", without needing torchsde
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, algorithm_type="sde-dpmsolver++",
                                                                 use_karras_sigmas=True)
        guidance, negative = 1.5, NEGATIVE_REALVIS
    else:
        pipe = AutoPipelineForText2Image.from_pretrained("stabilityai/sdxl-turbo", vae=vae, torch_dtype=dtype,
                                                         variant="fp16" if cuda else None)
        guidance, negative = 0.0, NEGATIVE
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
    if refs:
        from PIL import Image
        BLANK = Image.new("RGB", (224, 224), (128, 128, 128))
        REF_IMAGES = {}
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
        for attempt in range(2):
            try:
                g = torch.Generator("cpu").manual_seed(int(im.get("seed", 7)))
                with torch.inference_mode():
                    img = pipe(prompt=im["prompt"], negative_prompt=negative,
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
    json.dump({"images": out, "model": MODEL, **({"ref_error": ref_error} if ref_error else {}), "device": (torch.cuda.get_device_name(0) + f" ({mode})") if cuda else "cpu",
               "took": round(time.time() - t0, 1)}, open(pout, "w"))
except Exception as e:
    json.dump({"error": f"{type(e).__name__}: {e}"}, open(pout, "w"))
