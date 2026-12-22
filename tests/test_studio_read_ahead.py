"""The picture model is read off a hard drive in one go before it is loaded (2026-12-22: loads took ~2 min on the PC
because the files were asked for in small pieces). It may only fill the system's file cache, and never fail a job."""
import json
import subprocess
import sys
from pathlib import Path

from studio import engines

WORKER = Path(engines.__file__).parent / "workers" / "sdxl_worker.py"


def _parts(images=(), env=None):
    """The worker's read-ahead functions, without its picture job (that part needs torch)."""
    src = WORKER.read_text(encoding="utf-8").split("\nwarm = {}\n")[0]
    src = src.replace("pin, pout = sys.argv[1], sys.argv[2]\njob = json.load(open(pin))",
                      f"job = {{'images': {list(images)!r}, 'model': 'realvis'}}")
    ns = {"__name__": "worker"}
    exec(compile(src, str(WORKER), "exec"), ns)
    return ns


def _cache(hub, repo, names, rev="abc"):
    home = hub / ("models--" + repo.replace("/", "--"))
    (home / "refs").mkdir(parents=True)
    (home / "refs" / "main").write_text(rev)
    for n in names:
        f = home / "snapshots" / rev / n
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 1000)


def _hub(tmp_path):
    hub = tmp_path / "hub"
    _cache(hub, "madebyollin/sdxl-vae-fp16-fix", ["diffusion_pytorch_model.safetensors"])
    _cache(hub, "SG161222/RealVisXL_V5.0_Lightning",
           ["unet/diffusion_pytorch_model.fp16.safetensors", "unet/diffusion_pytorch_model.safetensors",
            "text_encoder/model.fp16.safetensors", "text_encoder_2/model.fp16.safetensors"])
    _cache(hub, "h94/IP-Adapter", ["models/image_encoder/model.safetensors",
                                   "sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors"])
    return hub


def test_only_the_files_the_job_loads_in_loading_order(tmp_path):
    ns, hub = _parts(), _hub(tmp_path)
    got = [f.parent.name + "/" + f.name for f in ns["model_files"](hub, "realvis")]
    assert got == ["abc/diffusion_pytorch_model.safetensors", "text_encoder/model.fp16.safetensors",
                   "text_encoder_2/model.fp16.safetensors", "unet/diffusion_pytorch_model.fp16.safetensors"]
    assert len(ns["model_files"](hub, "realvis", refs=True)) == 6
    assert ns["model_files"](tmp_path / "nothing", "realvis") == []


def test_reads_only_what_fits_in_memory_and_never_raises(tmp_path):
    ns = _parts()
    files = ns["model_files"](_hub(tmp_path), "realvis")
    read, real = [], open

    def spy(f, *a, **k):
        read.append(Path(f))
        return real(f, *a, **k)
    ns["open"] = spy
    said = {}
    ns["read_ahead"](files, 2500 / 2 ** 30, said)
    assert read == files[:2] and said["seconds"] >= 0
    ns["read_ahead"]([tmp_path / "gone"], 1, said)
    ns["read_ahead"](files, -1, said)
    assert said["gb"] == 0


def test_the_job_waits_for_the_read_and_carries_on_without_it(tmp_path, monkeypatch):
    ns, hub = _parts([{"out": "a.png", "ref": "r.png"}]), _hub(tmp_path)
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    monkeypatch.setenv("HF_HOME", str(hub.parent))
    ns["free_ram_gb"] = lambda: 10.0
    seen = []
    ns["read_ahead"] = lambda files, room, said: seen.append((len(files), room))
    ns["start_read_ahead"]({}).join()
    assert seen == [(6, 8.0)]
    ns["free_ram_gb"] = lambda: None                 # not the Windows PC: nothing changes there
    assert ns["start_read_ahead"]({}) is None
    ns["free_ram_gb"] = lambda: 1 / 0
    assert ns["start_read_ahead"]({}) is None
    src = WORKER.read_text(encoding="utf-8")
    assert src.index("warming.join()") < src.index("vae = AutoencoderKL.from_pretrained")


def test_the_worker_still_answers(tmp_path):
    fake = tmp_path / "in.json"
    fake.write_text(json.dumps({"images": [], "model": "realvis"}))
    out = tmp_path / "out.json"
    subprocess.run([sys.executable, "-I", str(WORKER), str(fake), str(out)], check=True, timeout=100)
    assert set(json.loads(out.read_text())) & {"error", "images"}
