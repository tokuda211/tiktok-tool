# Chep loi bang Whisper tren may. nghe(path_clip, path_json) -> [{"s","e","t"}]
import json, os, subprocess, sys, time, urllib.request, zlib
import numpy as np
FF = os.path.join(os.environ.get("TT_BIN") or r"D:\Claude\installers\ffmpeg\ffmpeg-9.1-essentials_build\bin", "ffmpeg.exe")
MODEL = os.environ.get("TT_WHISPER") or r"D:\Claude\whisper"
SR = 16000

def doc_tieng(clip):
    r = subprocess.run([FF, "-v", "error", "-i", clip, "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout: raise SystemExit("Clip khong co tieng hoac khong doc duoc: " + r.stderr.decode(errors="replace")[-200:])
    return np.frombuffer(r.stdout, np.float32).copy()

def _card():
    import torch
    if not torch.cuda.is_available(): return "cpu", torch.float32
    if torch.cuda.mem_get_info()[0] < 5e9:                     # nho ComfyUI nha bo nho neu no dang ranh
        try:
            q = json.load(urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=3))
            if not q["queue_running"] and not q["queue_pending"]:
                urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8188/free", b'{"unload_models":true,"free_memory":true}', {"Content-Type": "application/json"}), timeout=10)
                for _ in range(20):
                    if torch.cuda.mem_get_info()[0] > 5e9: break
                    time.sleep(.5)
        except OSError: pass
    return ("cuda", torch.float16) if torch.cuda.mem_get_info()[0] > 2.8e9 else ("cpu", torch.float32)

def _nhe(md):
    """(24/12) De co moc tung chu, transformers giu lai "ban do chu y" cua ca phan MA HOA: 32 lop x 8 khuc x 20 dau x 1500 x 1500 = ~23 GB khong ai dung toi,
    tran card 16 GB sang RAM (do that: xin 84 GB, cham hon 10 lan). Canh chu chi can phan GIAI MA -> tat cho phan ma hoa. Ban transformers khac khong hop thi bo qua."""
    try:
        import copy, functools
        enc = md.model.encoder; cu = enc.forward; cf = copy.deepcopy(enc.config); cf._attn_implementation = "sdpa"
        for m in enc.modules():
            if hasattr(m, "config"): m.config = cf
        @functools.wraps(cu)
        def forward(*a, **k): k["output_attentions"] = False; return cu(*a, **k)
        enc.forward = forward
    except Exception as ex: print("nhe:", ex, file=sys.stderr, flush=True)

def _o_im(y):
    """Cat am thanh thanh cua so 20-29 giay o cho IM nhat (nhu nghe()): khong goi nhau, khong dut giua cau -> nhanh hon va it nuot chu hon cat cung 30 giay."""
    h = SR // 10; env = np.sqrt((y[:len(y) // h * h].reshape(-1, h) ** 2).mean(1) + 1e-12); c = [0]
    if len(env) > 290: env = np.convolve(env, np.ones(3) / 3, "same")
    while len(env) - c[-1] > 290: a = c[-1] + 200; c.append(a + int(env[a:c[-1] + 290].argmin()))
    return [(a * h, b * h) for a, b in zip(c, c[1:] + [len(env)]) if b - a > 3]

def nghe_tu(pr, md, dev, dt):
    """Ham (am thanh, generate_kwargs, tien_do) -> [(tu, den | None, chu)]: MOC TUNG CHU, giay tinh tu dau am thanh. Dung chung cho nghe_chu.py + dung_mau.py.
    Nhieu cua so 1 luot tren card. Khoa tran 75% bo nho card: thieu thi giam so cua so (16 -> 8 -> ... -> 1), khong bao gio tran sang RAM.
    beam 1: da so voi beam 5 tren clip on ao, cat o cho im thi giong 97%, thieu 4 / 551 chu."""
    import torch
    from transformers import pipeline
    _nhe(md); o = {"B": 16 if dev == "cuda" else 2, "p": None}
    if dev == "cuda": torch.cuda.set_per_process_memory_fraction(.75)
    def chay(y, gk, tien_do=None):
        K = _o_im(y); W = []; i = 0
        while i < len(K):
            k = K[i:i + o["B"]]; r = None
            try:
                if o["p"] is None: o["p"] = pipeline("automatic-speech-recognition", model=md, tokenizer=pr.tokenizer, feature_extractor=pr.feature_extractor, device=dev, dtype=dt, batch_size=o["B"])
                with torch.inference_mode(): r = o["p"]([{"raw": y[a:b], "sampling_rate": SR} for a, b in k], return_timestamps="word", generate_kwargs=dict(gk, num_beams=1))
            except torch.cuda.OutOfMemoryError:
                if o["B"] == 1: raise
            if r is None:
                o["B"] //= 2; o["p"] = None; torch.cuda.empty_cache(); print("thieu bo nho card, nghe", o["B"], "khuc mot luot", file=sys.stderr, flush=True); continue
            for (a, b), q in zip(k, r):
                for c in q.get("chunks", []):
                    s, e = c["timestamp"]; t = c["text"].strip()
                    if t and s is not None: W.append((a / SR + s, None if e is None else a / SR + e, t))
            i += len(k)
            if tien_do: tien_do(k[-1][1] / len(y))
        return W
    return chay
_GIU = None                                                    # (pr, md, dev, dt) khi nghe nhieu clip lien (giu=True)
def tha():
    global _GIU
    if _GIU: import torch; dev = _GIU[2]; _GIU = None; dev == "cuda" and torch.cuda.empty_cache()
def nghe(clip, out, x, giu=False):
    global _GIU
    if os.path.exists(out): return json.load(open(out, encoding="utf-8"))
    import torch, transformers
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    transformers.logging.set_verbosity_error(); transformers.logging.disable_progress_bar()
    if _GIU: pr, md, dev, dt = _GIU
    else:
        dev, dt = _card(); print("  nghe bang", dev, flush=True)
        pr = WhisperProcessor.from_pretrained(MODEL, local_files_only=True)
        md = WhisperForConditionalGeneration.from_pretrained(MODEL, dtype=dt, local_files_only=True).to(dev).eval()
        if giu: _GIU = (pr, md, dev, dt)
    # cat cua so 20-29s o cho im nhat
    h = SR // 10; env = np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(1) + 1e-12)
    env = np.convolve(env, np.ones(3) / 3, "same"); cuts = [0]
    while len(env) - cuts[-1] > 290:
        a = cuts[-1] + 200; cuts.append(a + int(env[a:cuts[-1] + 290].argmin()))
    cuts.append(len(env)); W = [(a, b) for a, b in zip(cuts, cuts[1:]) if b - a > 5]
    segs = []; B = 8 if dev == "cuda" else 2
    for i in range(0, len(W), B):
        w = W[i:i + B]
        f = pr.feature_extractor([x[a * h:b * h] for a, b in w], sampling_rate=SR, return_tensors="pt").input_features.to(dev, dt)
        with torch.inference_mode():
            ids = md.generate(f, language="en", task="transcribe", return_timestamps=True, max_new_tokens=430, num_beams=1)
        for (a, b), y in zip(w, ids):
            t0, t1 = a / 10, b / 10
            for o in pr.tokenizer.decode(y, skip_special_tokens=True, output_offsets=True)["offsets"]:
                s, e = o["timestamp"]; t = o["text"].strip()
                if e is None: e = t1 - t0
                if not t or t0 + s >= t1: continue
                if len(t) > 60 and len(t.encode()) / len(zlib.compress(t.encode())) > 2.4: continue      # lap vo nghia
                if env[int((t0 + s) * 10):int(min(t1, t0 + e) * 10) + 1].max(initial=0) < 2e-3: continue   # chu ma tren doan im
                if segs and segs[-1]["t"] == t and len(t) > 25: continue
                segs.append({"s": round(t0 + s, 2), "e": round(min(t1, t0 + max(e, s + .3)), 2), "t": t})
        print(f"\r  nghe {min(100, int(100 * w[-1][1] / len(env)))}%", end="", flush=True)
    print(); json.dump(segs, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    if _GIU: return segs
    del md
    if dev == "cuda": torch.cuda.empty_cache()
    return segs
