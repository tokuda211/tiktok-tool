# Rai keyframe kieu streetaudit (phong vao mat, giu, thu ra, truot ngang, cat + lat) thanh du an CapCut 4:5. Khong nen mo, khong phu de.
#   python -I -B -X utf8 keyframe.py <viec.json> [--thu]      --thu: chi tinh, khong ghi du an
# viec.json: {"clip", "ten", "toc", "part": [{"cuts": [[a, b], ...], "hook": {a, b} | null, "nhan"}], "moi_part": bool, "duoi": ""}   (cung dang voi tep viec cua tab LOC)
# "tocs": [1.0, 1.1, 1.2] = toc do doi ngau nhien giua cac muc nay (bo qua "toc"); khong co hoac chi 1 muc = co dinh theo "toc"
# In ra: BUOC <chu> | PT <0-100> | DUAN <ten>|<duong dan>|<so doan>|<so doan phong mat>|<giay> | GHICHU <chu> | LOI <chu>
# Chi tao du an MOI, khong sua du an co san. Dinh dang da kiem trong CapCut: uniform_scale.value = 1 (ti le ngang/doc, KHONG phai do phong), time_offset = gio trong tep NGUON, export_range = None.
import sys, os, json, copy, time, uuid, random, struct, subprocess, hashlib, threading
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.environ.get("TT_BIN") or r"D:\Claude\installers\ffmpeg\ffmpeg-9.1-essentials_build\bin"
ROOT = os.environ.get("TT_CAPCUT_DRAFTS") or r"D:\CapCut Drafts"; MAU = os.path.join(os.path.dirname(HERE), "mau", "mau-capcut.json"); NHO = os.environ.get("TT_KF_NHO") or r"D:\Claude\keyframe-capcut\nho"
FPS, VAO, RA, TRUOT = 10, .60, .45, 46 * 30          # do mat 10 lan/giay; phong vao, thu ra (giay); truot 46 px/khung
W, H, US, AN = 1080, 1350, 1_000_000, 0x08000000
in_ = lambda *a: print(*a, flush=True)

# ---------- 0. YuNet (yunet.onnx) chay bang torch: may khach chi co torch, khong co onnxruntime
def _so(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 127) << s; s += 7
        if c < 128: return r, i
def _truong(b):
    i = 0; o = []
    while i < len(b):
        k, i = _so(b, i); w = k & 7
        if w == 0: v, i = _so(b, i)
        elif w == 2: l, i = _so(b, i); v = b[i:i + l]; i += l
        elif w == 5: v = b[i:i + 4]; i += 4
        else: v = b[i:i + 8]; i += 8
        o.append((k >> 3, v))
    return o
def _day(F, n):                                          # truong so nguyen lap lai, goi hay khong goi
    o = []
    for k, v in F:
        if k != n: continue
        if isinstance(v, int): o.append(v)
        else:
            i = 0
            while i < len(v): x, i = _so(v, i); o.append(x)
    return [x - (1 << 64) if x >> 63 else x for x in o]
class YuNet:
    def __init__(self, tep):
        import torch
        self.t = torch; self.may = "cuda" if torch.cuda.is_available() and os.environ.get("TT_KF_CPU") != "1" else "cpu"
        if self.may == "cpu": torch.set_num_threads(max(1, min(6, (os.cpu_count() or 4) // 2)))
        G = _truong(dict(_truong(open(tep, "rb").read()))[7]); self.C = {}; self.N = []
        for k, v in G:
            if k == 5:
                F = _truong(v); d = dict(F); raw = d.get(9); dims = _day(F, 1)
                if d[2] == 1: a = np.frombuffer(raw if raw is not None else d[4], "<f4").reshape(dims); self.C[d[8].decode()] = torch.from_numpy(a.copy()).to(self.may)
                elif d[2] == 7: self.C[d[8].decode()] = list(struct.unpack("<%dq" % (len(raw) // 8), raw)) if raw is not None else _day(F, 7)
            elif k == 1:
                F = _truong(v); at = {}
                for n, x in F:
                    if n == 5: Q = _truong(x); ten = dict(Q)[1].decode(); at[ten] = _day(Q, 8) or dict(Q).get(3)
                self.N.append((next(x for n, x in F if n == 4).decode(), [x.decode() for n, x in F if n == 1], [x.decode() for n, x in F if n == 2], at))
        self.luoi = {s: torch.stack(torch.meshgrid(torch.arange(640 // s), torch.arange(640 // s), indexing="xy"), -1).reshape(-1, 2).to(self.may) for s in (8, 16, 32)}
        # (22/12) card chay fp16 + channels_last: nhanh ~1,7 lan (do tren 5060 Ti); TT_KF_FP32=1 de tat
        self.nua = self.may == "cuda" and os.environ.get("TT_KF_FP32") != "1" and "GTX 16" not in torch.cuda.get_device_name(0)   # GTX 16xx: fp16 hay ra NaN
        if self.nua:
            for k, v in list(self.C.items()):
                if torch.is_tensor(v) and v.is_floating_point(): v = v.half(); self.C[k] = v.contiguous(memory_format=torch.channels_last) if v.dim() == 4 else v
    def tho(self, x):
        F = self.t.nn.functional; V = dict(self.C); V["input"] = x
        for op, vao, ra, at in self.N:
            a = V[vao[0]]
            if op == "Conv": y = F.conv2d(a, V[vao[1]], V[vao[2]] if len(vao) > 2 else None, at["strides"], at["pads"][:2], at["dilations"], at["group"])
            elif op == "Relu": y = F.relu(a)
            elif op == "Sigmoid": y = a.sigmoid()
            elif op == "Add": y = a + V[vao[1]]
            elif op == "MaxPool": y = F.max_pool2d(a, at["kernel_shape"], at["strides"])
            elif op == "Resize": y = F.interpolate(a, scale_factor=2, mode="nearest")
            elif op == "Transpose": y = a.permute(*at["perm"])
            elif op == "Reshape": y = a.reshape(a.shape[0], -1, V[vao[1]][-1])
            else: raise RuntimeError("yunet: phep tinh la " + op)
            V[ra[0]] = y
        return V
    def do(self, anh):                                   # anh: (n, 640, 640, 3) uint8 bgr -> tung anh: [(diem, tam x, tam y, rong, cao) tinh bang px]
        t = self.t
        with t.inference_mode():
            x = (t.from_numpy(anh).to(self.may) if isinstance(anh, np.ndarray) else anh).permute(0, 3, 1, 2)   # anh: mang numpy, hoac tensor uint8 da nam san tren card
            x = x.half().contiguous(memory_format=t.channels_last) if self.nua else x.float()
            V = self.tho(x); ra = [[] for _ in range(len(anh))]
            for s, G in self.luoi.items():
                d = (V["cls_%d" % s][..., 0].float().clamp(0, 1) * V["obj_%d" % s][..., 0].float().clamp(0, 1)).sqrt(); k, i = t.where(d > .6)
                if not len(k): continue
                b = V["bbox_%d" % s][k, i].float(); o = t.cat([d[k, i][:, None], (G[i] + b[:, :2]) * s, b[:, 2:].exp() * s], 1).cpu().numpy()
                for j, r in zip(k.tolist(), o): ra[j].append(r)
        return ra

# ---------- 1. do mat + cho cat san trong video goc, chi trong khoang [tu, den]
def thong_tin(clip):
    p = subprocess.run([os.path.join(B, "ffprobe.exe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation:format=duration", "-of", "json", clip], capture_output=True, text=True, encoding="utf-8", creationflags=AN)
    J = json.loads(p.stdout or "{}")
    if p.returncode or not J.get("streams"): raise SystemExit("không đọc được clip " + os.path.basename(clip))
    s = J["streams"][0]; w, h = s["width"], s["height"]; q = [x["rotation"] for x in s.get("side_data_list", []) if "rotation" in x]
    if q and abs(int(q[0])) % 180 == 90: w, h = h, w
    return w, h, float(J["format"]["duration"])
# (22/12) cach giai ma clip. (27/12) may tu 12 luong tro len giai ma bang CPU: nhanh ngang card NVIDIA, con "auto" co the chon nham card do hoa Intel. TT_KF_HW = cpu | auto de ep.
LUONG = os.cpu_count() or 4; HW = [] if (os.environ.get("TT_KF_HW") or ("cpu" if LUONG >= 12 else "auto")) == "cpu" else ["-hwaccel", "auto"]
def do_mat(clip, tu, den, w, h, may, bao):
    # khoa nho = TEN TEP + dung luong + doan do (21/12): clip bi chuyen thu muc (dong "Xong thi chuyen clip goc vao") van nhan ra, khong do mat lai.
    # Ket qua da nho truoc 21/12 mang khoa cu theo duong dan day du: thu duong dan hien tai va 3 thu muc cha (clip thuong bi chuyen xuong thu muc con), thay thi chep sang khoa moi.
    n0 = int(tu * FPS + 1e-6); n1 = int(np.ceil(den * FPS - 1e-6)); duoi = "|%d|v3|%d|%d" % (os.path.getsize(clip), n0, n1); os.makedirs(NHO, exist_ok=True)
    ten = os.path.basename(clip); goc = os.path.dirname(os.path.abspath(clip)); key = hashlib.md5(("ten:" + ten.lower() + duoi).encode()).hexdigest()[:12]; luu = os.path.join(NHO, key + ".json"); CU = [luu]
    for _ in range(4): CU.append(os.path.join(NHO, hashlib.md5((os.path.join(goc, ten).lower() + duoi).encode()).hexdigest()[:12] + ".json")); goc = os.path.dirname(goc)
    for f in CU:
        if not os.path.exists(f): continue
        try:
            D = json.load(open(f))
            if f != luu: tam = luu + ".%d.tam" % os.getpid(); json.dump(D, open(tam, "w")); os.replace(tam, luu)
            bao(n1 - n0); return D
        except (ValueError, OSError): pass
    if not may: may.append(YuNet(os.path.join(HERE, "yunet.onnx")))
    if w >= h: cao = 640; rong = int(round(w * cao / h / 2) * 2); O = [(x, 0) for x in sorted({0, max(0, rong - 640)} | ({(rong - 640) // 2} if rong > 1280 else set()))]
    else: rong = 640; cao = int(round(h * rong / w / 2) * 2); O = [(0, y) for y in sorted({0, max(0, cao - 640)} | ({(cao - 640) // 2} if cao > 1280 else set()))]
    def mot(n, ds):                                       # ds: cac khung lien tiep bat dau tu khung n
        if may[0].may == "cuda":                          # (22/12) dua ca khung len card roi cat o tren card, CPU khoi chep tung o
            import torch; X = torch.from_numpy(np.stack(ds)).to("cuda", non_blocking=True); A = torch.zeros((len(ds) * len(O), 640, 640, 3), dtype=torch.uint8, device="cuda")
            for j, (ox, oy) in enumerate(O): o = X[:, oy:oy + 640, ox:ox + 640]; A[j::len(O), :o.shape[1], :o.shape[2]] = o
        else:
            A = np.zeros((len(ds) * len(O), 640, 640, 3), np.uint8)
            for i, im in enumerate(ds):
                for j, (ox, oy) in enumerate(O): o = im[oy:oy + 640, ox:ox + 640]; A[i * len(O) + j, :o.shape[0], :o.shape[1]] = o
        R = may[0].do(A)
        for i in range(len(ds)):
            ra = sorted(((float(r[0]), float((r[1] + ox) / rong), float((r[2] + oy) / cao), float(r[3] / rong), float(r[4] / cao)) for j, (ox, oy) in enumerate(O) for r in R[i * len(O) + j]), reverse=True); giu = []
            for r in ra:                                  # bo o trung nhau
                if all(abs(r[1] - g[1]) > .5 * max(r[3], g[3]) or abs(r[2] - g[2]) > .5 * max(r[4], g[4]) for g in giu): giu.append(r)
            M.append([[round(v, 4) for v in g] for g in giu])
        bao(len(ds))
    cat = os.path.join(NHO, "%s-%d.txt" % (key, os.getpid())); M = []
    p = subprocess.Popen([os.path.join(B, "ffmpeg.exe"), "-v", "error", "-nostdin", *HW, "-ss", "%.3f" % (n0 / FPS), "-t", "%.3f" % ((n1 - n0) / FPS), "-i", os.path.abspath(clip), "-filter_complex", "[0:v:0]split=2[a][b];[a]fps=%d:start_time=0,scale=%d:%d[x];[b]scale=160:90,select='gte(scene,0)',metadata=mode=print:key=lavfi.scene_score:value=0.30:function=greater:file=%s[y]" % (FPS, rong, cao, os.path.basename(cat)),
                          "-map", "[x]", "-f", "rawvideo", "-pix_fmt", "bgr24", "-", "-map", "[y]", "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=NHO, creationflags=AN)
    # select cho qua HET khung, chi ghi khung co diem > 0.30: neu loc bo het (khuc khong co cat canh) thi dau ra null rong, ffmpeg bao loi
    loi = []; th = threading.Thread(target=lambda: loi.append(p.stderr.read()[-600:]), daemon=True); th.start(); cho = []
    # (22/12) 1 luong rieng doc khung tu ffmpeg vao hang doi: CPU giai ma tiep trong luc card dang do mat (truoc day hai viec chay lan luot)
    import queue; hd = queue.Queue(96)
    def doc():
        while True:
            b = p.stdout.read(rong * cao * 3)
            if len(b) < rong * cao * 3: hd.put(None); break
            hd.put(np.frombuffer(b, np.uint8).reshape(cao, rong, 3))
    threading.Thread(target=doc, daemon=True).start(); LO = 16 if may[0].may != "cuda" or not may[0].nua or may[0].t.cuda.get_device_properties(0).total_memory < 7e9 else 32
    while True:
        f = hd.get()
        if f is None: break
        cho.append(f)
        if len(cho) == LO: mot(len(M), cho); cho = []
    if cho: mot(len(M), cho)
    ma = p.wait(); th.join(5); C = []
    if os.path.exists(cat): C = [round(n0 / FPS + float(l.split("pts_time:")[1].split()[0]), 3) for l in open(cat) if "pts_time:" in l]; os.remove(cat)
    if ma or not M: raise SystemExit("ffmpeg không đọc được hình: " + " ".join((loi or [b""])[0].decode("utf-8", "replace").split())[:300])
    D = {"dau": n0, "mat": M, "cat": C}; tam = luu + ".%d.tam" % os.getpid(); json.dump(D, open(tam, "w")); os.replace(tam, luu); return D

# ---------- 2. noi mat thanh tung nguoi
def noi(D):
    T, mo, cat = [], [], set(int(c * FPS) for c in D["cat"])
    for n, F in enumerate(D["mat"], D["dau"]):
        if n - 1 in cat or n in cat: mo = []
        F = [f for f in F if f[0] > .7 or any(abs(f[1] - t["p"][-1][1]) < .08 for t in mo)]
        for f in sorted(F, key=lambda f: -f[3]):
            u = [t for t in mo if t["p"][-1][0] < n and abs(t["p"][-1][1] - f[1]) < .5 * f[3] + .05 * (n - t["p"][-1][0]) and abs(t["p"][-1][2] - f[2]) < .5 * f[4] + .08 * (n - t["p"][-1][0]) and .5 < t["p"][-1][3] / f[3] < 2]
            if u: min(u, key=lambda t: abs(t["p"][-1][1] - f[1]))["p"].append((n, *f[1:], f[0]))
            else: t = {"p": [(n, *f[1:], f[0])]}; mo.append(t); T.append(t)
        mo = [t for t in mo if n - t["p"][-1][0] <= FPS]
    ra = []
    for t in T:
        P = np.array(t["p"], float)
        if len(P) < 4: continue
        n = np.arange(P[0, 0], P[-1, 0] + 1); V = np.stack([np.interp(n, P[:, 0], P[:, i]) for i in range(1, 5)], 1); k = np.array([1, 2, 3, 2, 1.]); k /= k.sum()
        V = np.stack([np.convolve(np.pad(V[:, i], 2, "edge"), k, "valid") for i in range(4)], 1); ra.append({"a": n[0] / FPS, "b": n[-1] / FPS, "V": V, "diem": float(np.median(P[:, 5])), "that": set(P[:, 0].astype(int))})
    return ra
def thay(t, a, b):                                       # phan thoi gian mat THAT SU do ra trong [a, b]
    n = range(int(round(a * FPS)), int(round(b * FPS)) + 1); return sum(k in t["that"] for k in n) / max(1, len(n))
def con_thay(t, a, b):                                    # tu a mat con thay lien toi dau (cho phep mat 0,2 giay), toi da b
    k = cuoi = int(round(a * FPS))
    while k <= b * FPS and k - cuoi <= 2: cuoi = k if k in t["that"] else cuoi; k += 1
    return min(b, cuoi / FPS)
def o_dau(t, g):                                          # vi tri mat (tam x, tam y, rong, cao) luc g giay
    x = min(max((g - t["a"]) * FPS, 0), len(t["V"]) - 1); i = int(x); j = min(i + 1, len(t["V"]) - 1); return t["V"][i] * (1 - x + i) + t["V"][j] * (x - i)
MAT, ZMAX = float(os.environ.get("TT_KF_MAT") or .25), float(os.environ.get("TT_KF_ZMAX") or 2.5)   # (22/12) mat sau zoom chiem bao nhieu be ngang khung; zoom toi da
LAT = os.environ.get("TT_KF_LAT") != "0"   # 0: khong lat ngang (clip co san chu / phu de thi lat se bi nguoc chu)
DINH, MEP, LECH =float(os.environ.get("TT_KF_DINH") or .75), float(os.environ.get("TT_KF_MEP") or .03), float(os.environ.get("TT_KF_LECH") or .25)   # nguong chon mat de phong (xem chon() trong rai)
def nua_khung(tile): return min(.5, W / H / tile / 2), min(.5, tile / (W / H) / 2)   # nua be ngang / nua be doc cua phan hinh goc lot trong khung 4:5 khi phong 1

# ---------- 3. rai keyframe. Moi doan: (bat dau, ket thuc, lat, [(giay, phong, tam x, tam y)]). toc: toc do phat, de phong / truot nhin ra dung nhip sau khi tang toc
def rai(D, T, tu, den, tile, toc=1, hat=7, nhip=None):
    if nhip: toc = nhip.moi(tu)
    vao_, ra_, truot_ = VAO * toc, RA * toc, TRUOT / toc; nx, ny = nua_khung(tile); R = random.Random(hat); kep = lambda z, x, y: (min(max(x, nx / z), 1 - nx / z), min(max(y, ny / z), 1 - ny / z)); ngang = W / (2 * nx)   # ngang = be ngang hinh (px) khi phong 1
    moc = [tu] + [c for c in D["cat"] if tu + .4 < c < den - .4] + [den]; moc = [m for i, m in enumerate(moc) if i == 0 or m - moc[i - 1] > .3 or m == den]; DS, lat, nguoi, cuoi = [], 0, None, None
    L, PH = nx, 1 - nx; co_truot = ngang - W > 80
    # (22/12) MUC ZOOM THEO CO MAT: mat xa zoom manh, mat gan zoom nhe, de mat sau zoom chiem ~MAT be ngang khung; tran ZMAX; mat qua xa (can hon ZMAX*1.25) thi khong zoom vao mat
    def muc(v): return max(1.1, min(MAT / max(v[2] / (2 * nx), 1e-3), ZMAX, .46 / max(v[3] / (2 * ny), 1e-3)))
    def thoi(z): return min(1.2, max(.3, np.log(max(z, 1.0001)) / np.log(1.035) / 30)) * toc   # zoom cang sau keo cang lau, toc do phong deu ~3.5%/khung nhu mau
    def chon(a, b):                                       # nguoi dang xem nhat trong [a, b]: mat to, co mat suot; hai nguoi ngang nhau thi doi nguoi
        u = []
        for t in T:
            if t["b"] < b or t["a"] > a: continue
            p = thay(t, a, b); v = o_dau(t, (a + b) / 2); V3 = [o_dau(t, g) for g in (a, (a + b) / 2, b)]; dinh = min(f[1] - DINH * f[3] for f in V3)
            # (21/12) chi phong vao mat DUA DUOC VAO GIUA KHUNG: mat sat mep trai/phai hinh goc, hoac dinh dau (tren o mat ~1/4 chieu cao mat) nam ngoai hinh goc, thi phong vao chi ra nua nguoi / than khong dau
            mep = min(min(f[0], 1 - f[0]) - .5 * f[2] for f in V3); zm = muc(v); lech = max(0, nx / zm - min(min(f[0], 1 - f[0]) for f in V3)) / (2 * nx / zm)
            the = v[1] > .6 and v[3] < .12                # mat nho nam o nua duoi hinh: thuong la anh tren the deo nguc, khong phai mat nguoi
            if p < .8 or v[3] / (2 * ny) < .075 or t["diem"] < .78 or dinh < -.02 or mep < MEP or lech > LECH or the or v[2] / (2 * nx) * ZMAX * 1.25 < MAT: continue          # mat bi che, qua nho, dau bi cat khoi hinh goc, hoac sat mep hinh goc thi khong phong
            u.append((v[2] * (.6 if t is nguoi else 1) * p, t))
        return max(u, key=lambda k: k[0])[1] if u else None
    def phong(t, a, b):                                   # cac moc giu tren mat tu a den b, bam theo khi mat di chuyen
        v = o_dau(t, (a + b) / 2); c = v[3] / (2 * ny); z = max(1.1, min(muc(v) * (1 + R.uniform(-.04, .06)), ZMAX, .46 / c))
        gan_mep = min(min(o_dau(t, g)[0], 1 - o_dau(t, g)[0]) for g in (a, (a + b) / 2, b)); z = max(1.1, min(max(z, .56 * nx / max(gan_mep, 1e-3)), ZMAX, .46 / c))   # (21/12) mat gan mep hinh goc: phong sau them de mat ve gan giua khung
        def tam(g): q = o_dau(t, g); return kep(z, q[0], q[1] + .12 * 2 * ny / z)
        K = [a, b]
        while len(K) < 6:                                 # them moc giua khi duong thang lam mat lech qua 5% khung
            xa = [(max(abs(tam(g)[0] - np.interp(g, K, [tam(k)[0] for k in K])) * z / (2 * nx), abs(tam(g)[1] - np.interp(g, K, [tam(k)[1] for k in K])) * z / (2 * ny)), g) for g in np.arange(a + .25, b - .2, 1 / FPS)]
            if not xa or max(xa)[0] < .05: break
            K = sorted(K + [max(xa)[1]])
        return z, [(k, z, *tam(k)) for k in K]
    # (21/12) KHONG DE KHUNG DUNG IM: doan khong co mat de phong (truoc day dung yen roi lat) van zoom vao / zoom ra.
    # Co nguoi (vet mat) thi zoom vao nguoi do, bam theo nguoi, vua du than trong khung; khong co ai thi zoom nhe vao giua.
    def theo(sau, a, b):                                  # tam ngang luc g: giua nguoi chinh (sau[0]); nguoi thu hai lot vua khung cung thi lay giua ca hai
        chinh = sau[0]; hai = None
        for q in sau[1:]:
            ca, cb = max(a, chinh["a"], q["a"]), min(b, chinh["b"], q["b"])
            if cb - ca < .7 * (b - a): continue
            m, k = o_dau(chinh, (ca + cb) / 2), o_dau(q, (ca + cb) / 2)
            if k[2] > .5 * m[2] and abs(m[0] - k[0]) + 1.6 * (m[2] + k[2]) <= 2 * nx - .02: hai = q; break
        def vt(g):
            m = o_dau(chinh, g)
            if hai is None: return m[0], m[1], m[2]
            k = o_dau(hai, g); lo, hi = min(m[0] - 1.6 * m[2], k[0] - 1.6 * k[2]), max(m[0] + 1.6 * m[2], k[0] + 1.6 * k[2])
            return ((lo + hi) / 2, min(m[1], k[1]), (hi - lo) / 3.2) if hi - lo <= 2 * nx else (m[0], m[1], m[2])
        return vt
    so_song = [0]
    def song(t, b, xs, sau):                              # cac moc cho mot doan khung rong: zoom vao (roi zoom ra neu doan du dai), khong dung im
        d = b - t; so_song[0] += 1
        # chi zoom VAO NGUOI khi mat THAT thay ro suot doan (khong phai anh the deo nguc, khong phai nguoi vua di khoi hinh) va dau khong bi cat o mep tren
        tot = [q for q in sau if thay(q, t, b) >= .6 and q["diem"] >= .78 and o_dau(q, (t + b) / 2)[3] / (2 * ny) >= .06 and min(o_dau(q, g)[1] - DINH * o_dau(q, g)[3] for g in (t, (t + b) / 2, b)) >= -.02
               and not (o_dau(q, (t + b) / 2)[1] > .6 and o_dau(q, (t + b) / 2)[3] < .12)]
        if tot:
            vt = theo(tot, t, b); f = vt((t + b) / 2); zp = min(1.3, max(1.12, nx / max(1.6 * f[2] + .03, 1e-3)))
            def o(g, z): q = vt(g); return kep(z, q[0], q[1] + .12 * 2 * ny / z if z > 1.01 else .5)
        else:                                             # khong chac nguoi o dau: zoom nhe ngay tai khung dang co, cat bot phia duoi nhieu hon phia tren (dau nguoi hay o tren)
            zp = 1.14 + R.uniform(-.02, .04)
            def o(g, z): return kep(z, xs, .12 * (1 - 1 / z) + .5 / z)
        if d < .9:                                        # doan ngan: day nhe vao hoac keo nhe ra suot doan
            z0, z1 = (1, 1.12) if so_song[0] % 2 else (1.12, 1)
            return [(t, z0, *(o(t, z0) if z0 > 1 else (xs, .5))), (b, z1, *o(b, z1))]
        vi = min(vao_ * .8, .35 * d); K = [(t, 1, xs, .5), (t + vi, zp, *o(t + vi, zp))]
        if d >= 2.0:                                      # du dai: vao, giu (bam theo nguoi), ra
            ro = min(ra_, .25 * d); g = t + vi + .5
            while g < b - ro - .3: K.append((g, zp, *o(g, zp))); g += .5
            K += [(b - ro, zp, *o(b - ro, zp)), (b, 1, o(b, 1)[0] if tot else xs, .5)]
        else:
            g = t + vi + .5
            while g < b - .2: K.append((g, zp, *o(g, zp))); g += .5
            K.append((b, zp, *o(b, zp)))
        return K
    for s, e in zip(moc, moc[1:]):
        t = s; cuoi = None
        while e - t > .05:
            if nhip and nhip.toi(t): toc = nhip.moi(t); vao_, ra_, truot_ = VAO * toc, RA * toc, TRUOT / toc
            con = e - t; sau_truot = cuoi is not None; x0 = cuoi; K = []
            q = t + vao_ * .7 + (.45 if sau_truot else 0); dich = chon(q, min(e, q + .9)) if e - q > .6 else None
            if dich is None:                              # khong co mat: khong phong, chi truot ngang
                b = e if con < 3.4 else t + R.uniform(2.0, 2.8)
                for g in np.arange(t + .8, min(b, e - 1.6), .2):    # mat vua hien ra thi cat sang cu phong ngay
                    if chon(g + vao_ * .7, g + vao_ * .7 + .9): b = float(g); break
                sau = sorted((q for q in T if q["a"] < b - .3 and q["b"] > t + .3), key=lambda q: -(min(b, q["b"]) - max(t, q["a"])) * o_dau(q, (max(t, q["a"]) + min(b, q["b"])) / 2)[2] * (1 if q["diem"] >= .78 else .5))
                truoc = [q for q in T if q["b"] >= s - .01 and t - 3 <= q["b"] <= t + .3]; tiep = [q for q in T if q["a"] <= e + .01 and b - .3 <= q["a"] <= b + 3]
                # khung bat dau o cho nguoi (dang thay, vua khuat, sap hien lai) thay vi giua hinh
                x = x0 if sau_truot else kep(1, o_dau(sau[0], t)[0], .5)[0] if sau else kep(1, o_dau(max(truoc, key=lambda q: q["b"]), t)[0], .5)[0] if truoc else kep(1, o_dau(min(tiep, key=lambda q: q["a"]), b)[0], .5)[0] if tiep else .5
                if b - t > 1.5 and not sau and co_truot:
                    y = .5 if sau_truot else (PH if x < .5 + R.uniform(-.1, .1) else L); dl = abs(y - x) * ngang / truot_; K = [(t, 1, x, .5), (t + dl, 1, y, .5), (b, 1, y, .5)] if sau_truot else [(t, 1, x, .5), (b - dl, 1, x, .5), (b, 1, y, .5)]; cuoi = None if sau_truot else y
                else: K = song(t, b, x, sau); cuoi = None
                DS.append((t, b, lat, K)); t = b; lat ^= R.random() < .72; continue
            g = t; f0 = kep(1, *o_dau(dich, t)[:2])[0]; y0 = .5 if ny == .5 else kep(1, .5, o_dau(dich, t)[1])[1]   # y0: clip doc thi khung rong cung phai theo mat theo chieu doc
            if sau_truot:                                 # vua cat: truot tu mep vao nguoi
                g = t + .5
                for _ in range(3): x1 = kep(1, o_dau(dich, g)[0], .5)[0]; g = t + max(.12, abs(x1 - x0) * ngang / truot_)
                K = [(t, 1, x0, .5), (g, 1, x1, .5)]
            else: K = [(t, 1, f0, y0)]
            a = g + thoi(muc(o_dau(dich, q))); b = max(con_thay(dich, a, min(a + R.uniform(.7, 1.6), e)), min(a + .3, e)); kieu = "cat" if R.random() < (.35 if not sau_truot else .5) else "truot"
            if a > e - .25: K = [(t, 1, f0, y0), (e, 1, f0, y0)] if not sau_truot else K[:1] + [(min(g, e), 1, x1, .5)] + ([(e, 1, x1, .5)] if g < e - .03 else []); DS.append((t, e, lat, K)); break
            if kieu == "truot":
                xb = kep(1, o_dau(dich, b)[0], .5)[0]; khac = [q for q in T if q is not dich and q["a"] < b + .5 and q["b"] > b + .8 and abs(o_dau(q, b + .6)[0] - xb) > .22 and o_dau(q, b + .6)[3] > .055]
                y = kep(1, o_dau(max(khac, key=lambda q: o_dau(q, b + .6)[2]), b + .9)[0], .5)[0] if khac else (PH if xb < .5 else L); dl = abs(y - xb) * ngang / truot_; het = b + ra_ + .05 + dl
                if het > e or dl < .15 or not co_truot: kieu = "cat"
            if kieu == "cat": het = b
            if e - het < 1.0:                             # phan du qua ngan: giu lau them cho het canh
                du = e - het
                if du < .9 and con_thay(dich, a, b + du) >= b + du - .15: b += du; het = e
            z, M = phong(dich, a, b); K += M
            if kieu == "truot": xb = kep(1, o_dau(dich, b)[0], .5)[0]; dl = abs(y - xb) * ngang / truot_; het = min(e, b + ra_ + .05 + dl); K += [(b + ra_, 1, xb, .5), (het - dl, 1, xb, .5), (het, 1, y, .5)]; cuoi = y
            else: cuoi = None
            DS.append((t, het, lat, K)); nguoi = dich; t = het; lat ^= True if cuoi is not None else R.random() < .5
    return DS if LAT else [(a, b, 0, K) for a, b, _, K in DS]

# ---------- 3b. toc do doi ngau nhien (23/12): moi toc giu 10-25 giay clip goc, chi doi tai cho cat giua hai doan keyframe, uu tien cho khong ai noi
class Nhip:
    def __init__(self, tocs, hat, lang): self.tocs = tocs; self.R = random.Random(hat); self.lang = lang; self.toc = None; self.D = []; self.yen = self.lan = 0
    def moi(self, t):                                     # boc toc khac toc dang dung
        self.toc = self.R.choice([x for x in self.tocs if x != self.toc] or self.tocs); self.D.append((float(t), self.toc)); self.han = t + self.R.uniform(10, 15); self.tran = t + 25; return self.toc
    def toi(self, t):                                     # t = cho cat. Qua han thi doi neu dang lang; qua 25 giay thi doi luon
        if t < self.han: return False
        y = self.lang(t) <= .45 + .25 * min(1, (t - self.han) / (self.tran - self.han))   # cho cang lau cang de tinh
        if not y and t < self.tran: return False
        self.lan += 1; self.yen += bool(y); return True
    def lay(self): d, self.D = self.D, []; return d
def do_lang(clip, a, b):                                  # tra ve ham lang(t): quanh giay t on den dau, 0 = im nhat, 1 = on nhat trong 10 giay hai ben (muc tieng moi 50 ms)
    x = subprocess.run([os.path.join(B, "ffmpeg.exe"), "-v", "error", "-nostdin", "-ss", "%.3f" % a, "-t", "%.3f" % (b - a), "-i", clip, "-map", "0:a:0", "-vn", "-af", "highpass=f=150", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=AN).stdout
    x = np.frombuffer(x[:len(x) // 800 * 800], "<i2").astype(np.float32).reshape(-1, 400)
    if len(x) < 40: return lambda t: 0.                 # clip khong tieng: cho nao cung doi duoc
    d = 10 * np.log10((x * x).mean(1) + 1)
    def lang(t):
        i = int((t - a) * 20); o = d[max(0, i - 2):i + 2]; q = d[max(0, i - 200):i + 200]
        if not len(o): return 0.
        p, r = np.percentile(q, 10), np.percentile(q, 90); return float((o.max() - p) / max(3., r - p))
    return lang
def khop(s0, D, het, tron=round):                         # moc toc do -> [(giay goc bat dau, khung timeline bat dau, toc, moc tho)], moi khuc dung so khung chan nen tieng va hinh khong lech don
    KQ, S, N = [], s0, 0
    for i, (a, t) in enumerate(D):
        KQ.append((S, N, t, a)); c = (D[i + 1][0] if i + 1 < len(D) else het) - S; n = max(0, int(round(c / t * 30)) if i + 1 < len(D) else int(tron(c / t * 30))); S += n / 30 * t; N += n
    return KQ, N

def loc_tieng(KN, n, vao):                                # nhieu toc: cat tieng tai cho doi toc, moi khuc 1 atempo roi ep dung so mau (1600 mau / khung) nen clip dai may cung khong lech don; mo 4 ms hai dau cho khoi lup bup
    # (da thu 1 atempo + asendcmd doi toc giua chung: lech don ~2,4 ms moi lan doi, clip 30 phut lech ~0,3 giay)
    m = len(KN); N = [k[1] for k in KN] + [n]; g0 = KN[0][0]; L = ["[%s]aresample=48000,asplit=%d%s" % (vao, m, "".join("[a%d]" % i for i in range(m)))]
    for i, (S, _, t, _) in enumerate(KN):
        q = (N[i + 1] - N[i]) * 1600; a = S - g0
        L.append("[a%d]atrim=start=%.6f:end=%.6f,asetpts=PTS-STARTPTS,atempo=%.6f,apad=whole_len=%d,atrim=end_sample=%d,afade=t=in:ss=0:ns=192,afade=t=out:ss=%d:ns=192[b%d]" % (i, a, a + q / 48000 * t, t, q, q, max(0, q - 192), i))
    return ";\n".join(L) + ";\n" + "".join("[b%d]" % i for i in range(m)) + "concat=n=%d:v=0:a=1,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[am]" % m

# ---------- 4. ghi du an CapCut. KH: tung khuc lien mach [(giay dau, [doan...])]
def ghi(clip, ten, KH, w, h, dai):
    M0 = json.load(open(MAU, encoding="utf-8")); nid = lambda: str(uuid.uuid4()).upper(); name, k = ten, 2
    while os.path.exists(os.path.join(ROOT, name)): name = "%s (%d)" % (ten, k); k += 1
    D = copy.deepcopy(M0["draft"]); D["id"] = nid(); D["name"] = name; D["canvas_config"] = {"ratio": "original", "width": W, "height": H, "background": None}; D["config"]["export_range"] = None
    nx, ny = nua_khung(w / h); rx, ry = 1 / (2 * nx), 1 / (2 * ny); V = max(rx, ry); tr = {"id": nid(), "type": "video", "flag": 0, "attribute": 0, "name": "", "is_default_name": True, "segments": []}; at = 0; sd = sp = 0   # at tinh bang KHUNG 1/30 giay tren timeline
    KG = lambda n: int(round(n * US / 30))
    for s0, DS, ND in KH:
        s0 = round(s0 * 30) / 30; goc = at; cuoi = 0; KN = khop(s0, ND, DS[-1][1])[0]; ik = 0
        for a, b, l, K in DS:
            while ik + 1 < len(KN) and a >= KN[ik + 1][3] - 1e-6: ik += 1
            S, N, toc = KN[ik][:3]; moc = lambda t: N + int(round((t - S) / toc * 30)); nguon = lambda n: int(round(S * US + (n - N) / 30 * toc * US))
            na, nb = cuoi, moc(b)
            while nguon(nb) > dai * US: nb -= 1
            if nb - na < 2: continue
            cuoi = nb; A, Z = nguon(na), nguon(nb); t0, t1 = KG(goc + na), KG(goc + nb)
            v = copy.deepcopy(M0["vmat"]); v.update(id=nid(), path=os.path.abspath(clip).replace("\\", "/"), material_name=os.path.basename(clip), duration=int(dai * US), width=w, height=h, local_material_id=str(uuid.uuid4())); D["materials"]["videos"].append(v); ref = []
            for kind, x in M0["vref"]:
                y = copy.deepcopy(x); y["id"] = nid()
                if kind == "canvases": y.update(type="canvas_color", color="#000000", blur=0.0)
                if kind == "speeds": y["speed"] = toc
                D["materials"].setdefault(kind, []).append(y); ref.append(y["id"])
            dau = -1 if l else 1; Q = [(min(max(nguon(moc(t)), A), Z), z * V, dau * (.5 - x) * 2 * rx * z, -(.5 - y) * 2 * ry * z) for t, z, x, y in K]; Q = [q for i, q in enumerate(Q) if i == 0 or q[0] > Q[i - 1][0]]
            g = copy.deepcopy(M0["vseg"]); g.update(id=nid(), material_id=v["id"], extra_material_refs=ref, speed=toc, source_timerange={"start": A, "duration": Z - A}, target_timerange={"start": t0, "duration": t1 - t0})
            g["clip"].update(scale={"x": Q[0][1], "y": Q[0][1]}, transform={"x": Q[0][2], "y": Q[0][3]}, flip={"vertical": False, "horizontal": bool(l)}); g["uniform_scale"] = {"on": True, "value": 1.0}
            g["common_keyframes"] = [{"id": nid(), "material_id": "", "property_type": p, "keyframe_list": [{"id": nid(), "curveType": "Line", "time_offset": q[0], "left_control": {"x": 0.0, "y": 0.0}, "right_control": {"x": 0.0, "y": 0.0}, "values": [q[i]], "string_value": "", "graphID": ""} for q in Q]} for p, i in (("KFTypePositionX", 2), ("KFTypePositionY", 3), ("KFTypeScaleX", 1))]
            tr["segments"].append(g); sd += 1; sp += any(k[1] > 1.2 for k in K)
        at = goc + cuoi
    if not sd: raise SystemExit("đoạn quá ngắn, không rải được")
    D["tracks"] = [tr]; D["duration"] = KG(at); now = int(time.time() * US); out = os.path.join(ROOT, name); tmp = out + ".dang-tao"
    m = copy.deepcopy(M0["meta"]); m.update(draft_id=nid(), draft_name=name, draft_fold_path=out.replace("\\", "/"), draft_root_path=ROOT.replace("\\", "/"), tm_duration=KG(at), tm_draft_create=now, tm_draft_modified=now); a, b = json.dumps(D, ensure_ascii=False), json.dumps(m, ensure_ascii=False); os.makedirs(tmp)
    for f, x in (("draft_content.json", a), ("draft_meta_info.json", b)):
        with open(os.path.join(tmp, f), "w", encoding="utf-8") as z: z.write(x)
    os.rename(tmp, out); return name, out, sd, sp, at / 30

# ---------- 5. tu cham: luc dang phong, mat co nam trong khung khong
def cham(DS, T, tile):
    tong = trong = giua = lo = mat = 0; nx, ny = nua_khung(tile)
    for a, b, l, K in DS:
        G = [k[0] for k in K]; lo += any(q <= p for p, q in zip(G, G[1:])) or any(abs(k[2] - .5) > .5 - nx / k[1] + 1e-6 or abs(k[3] - .5) > .5 - ny / k[1] + 1e-6 for k in K)
        for n in range(int(np.ceil(a * FPS)), int(b * FPS) + 1):
            g = n / FPS; z, x, y = (np.interp(g, G, [k[i] for k in K]) for i in (1, 2, 3))
            if z < 1.24: continue
            F = [o_dau(t, g) for t in T if n in t["that"] and t["a"] <= g <= t["b"]]; tong += 1
            if not F: mat += 1; continue
            u = [((f[0] - x) * z / (2 * nx), (f[1] - y) * z / (2 * ny), f[2] * z / (2 * nx) / 2, f[3] * z / (2 * ny) / 2) for f in F]; trong += any(abs(p) + r < .52 and abs(q) + s < .52 for p, q, r, s in u); giua += any(abs(p) < .25 and abs(q) < .3 for p, q, r, s in u)
    return tong, trong, giua, lo, mat

# ---------- 6. dung thang MP4 4:5 dung nhu du an CapCut se phat: cung doan, cung moc, noi suy nhu CapCut (phong va vi tri*phong chay thang), lat ngang, tang toc
def mp4(clip, thu_muc, ten, KH, w, h, dai, bao):
    import torch, bisect
    DS = [d for _, x, _ in KH for d in x]; s0 = round(KH[0][0] * 30) / 30; het = min(DS[-1][1], dai)
    for (a, x, _), (b, _, _) in zip(KH, KH[1:]):
        if abs(x[-1][1] - b) > .05: raise SystemExit("MP4 chỉ làm được cho đoạn liền, không có khúc bỏ giữa")
    ND = [m for _, _, d in KH for m in d]; ND = [m for i, m in enumerate(ND) if i == 0 or m[1] != ND[i - 1][1]]; KN, n = khop(s0, ND, het, int); dn = [k[1] for k in KN]; toc = KN[0][2]; mot_toc = len(KN) == 1
    def giay(k): S, N, t, _ = KN[max(0, bisect.bisect_right(dn, k) - 1)]; return S + (k - N) / 30 * t   # khung timeline k -> giay clip goc
    dau = [d[0] for d in DS]; nx, ny = nua_khung(w / h)
    Q = [(np.array([k[0] for k in K]), np.array([k[1] for k in K]), np.array([(.5 - k[2]) * k[1] for k in K]), np.array([(.5 - k[3]) * k[1] for k in K]), l) for a, b, l, K in DS]
    def khung(k):                                         # phong, tam x, tam y, lat cua khung thu k tren MP4
        g = giay(k); i = max(0, bisect.bisect_right(dau, g) - 1); G, Z, PX, PY, l = Q[i]; z = float(np.interp(g, G, Z)); return z, .5 - float(np.interp(g, G, PX)) / z, .5 - float(np.interp(g, G, PY)) / z, l
    os.makedirs(thu_muc, exist_ok=True); goc = os.path.join(thu_muc, ten); ra, k = goc + ".mp4", 2
    while os.path.exists(ra): ra = "%s (%d).mp4" % (goc, k); k += 1
    tam = ra + ".tam"; may = "cuda" if torch.cuda.is_available() and os.environ.get("TT_KF_CPU") != "1" else "cpu"; ff = os.path.join(B, "ffmpeg.exe")
    nv = subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "color=s=256x256", "-frames:v", "1", "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True, creationflags=AN).returncode == 0
    co_tieng = bool(json.loads(subprocess.run([os.path.join(B, "ffprobe.exe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "json", clip], capture_output=True, text=True, creationflags=AN).stdout or "{}").get("streams"))
    at = "atempo=%.6f" % toc if toc <= 2 else "atempo=2,atempo=%.6f" % (toc / 2)
    ma_hoa = ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "21", "-b:v", "0", "-maxrate", "16M", "-bufsize", "32M"] if nv else ["-c:v", "libx264", "-preset", "medium", "-crf", "20"]
    am = ["-ss", "%.4f" % s0, "-t", "%.4f" % (het - s0), "-i", clip] if co_tieng else []
    loc_am = ["-af", at + ",loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000", "-c:a", "aac", "-b:a", "192k", "-ac", "2"]; tep_loc = ra[:-4] + ".loc.mp4.tam"
    def am_ra(vao):                                       # phan tham so tieng: 1 toc = -af nhu cu; nhieu toc = do thi loc doc tu tep (dai qua dong lenh Windows)
        if mot_toc: return ["-map", vao, *loc_am]
        with open(tep_loc, "w", encoding="utf-8") as fd: fd.write(loc_tieng(KN, n, vao))
        return ["-/filter_complex", tep_loc, "-map", "[am]", *loc_am[2:]]
    # 21/12 tang toc (do tren doan 5 phut, toc 1.1: 80 -> hon 300 khung/giay):
    #  (1) khung di qua ong dan la YUV 4:2:0 thay vi RGB: nua so byte, ffmpeg khoi doi mau 2 lan; Y va UV phong/truot rieng bang cung mot phep bien doi.
    #  (2) clip dai chia 2 khuc dung song song (moi khuc 1 cap ffmpeg + 1 luong torch) roi noi bang -c copy, tieng lam rieng 1 lan cho ca clip.
    #  Moc chia roi vao so khung ma (moc * toc / 30) la so giay nguyen cua clip goc, va khung tinh theo PTS tu diem -ss (khong tru STARTPTS), nen khung nao cung lay dung khung goc nhu ban 1 khuc.
    #  TT_KF_KHUC = so khuc (1 = khong chia). May khong co card (torch chay CPU) thi luon 1 khuc.
    import queue, math; F = torch.nn.functional; L = 8
    cw, ch = (w + 1) // 2, (h + 1) // 2; co = w * h + 2 * cw * ch; CW, CH = W // 2, H // 2
    q = round(toc * 100); buoc = 3000 // math.gcd(q, 3000) if q > 0 and abs(toc * 100 - q) < 1e-6 else 0
    try: so_khuc = max(1, min(4, int(os.environ.get("TT_KF_KHUC") or 2)))
    except ValueError: so_khuc = 2
    moc = [0]
    if may == "cuda" and mot_toc and buoc and so_khuc > 1 and n >= so_khuc * max(buoc, 1800):   # moi khuc it nhat 1 phut hinh
        for i in range(1, so_khuc):
            k = round(n * i / so_khuc / buoc) * buoc
            if k - moc[-1] >= 900 and n - k >= 900: moc.append(k)
    if may == "cuda" and not mot_toc and so_khuc > 1 and n >= so_khuc * 1800:   # nhieu toc: chia dung cho doi toc
        for i in range(1, so_khuc):
            k = min(dn, key=lambda k: abs(k - n * i / so_khuc))
            if k - moc[-1] >= 900 and n - k >= 900: moc.append(k)
    moc.append(n); xong = [0] * (len(moc) - 1); cuoi = [-1]; khoa = threading.Lock(); loi = []; TT = []
    def khuc(i, k0, k1, tep, tron):                           # dung khung k0..k1-1 ra tep; tron = lam luon ca tieng (ban 1 khuc)
        m = k1 - k0; vao = ra_p = None; g0 = giay(k0); doi_gio = "PTS/%.6f" % toc
        if not mot_toc:                                   # gio moi = tong cac doan thang, viet thanh tong phang (khong long if) de clip dai nhieu khuc van chay
            Z = [(max(S - g0, 0), t) for S, N, t, _ in KN if N < k1]; Z = [z for i, z in enumerate(Z) if i + 1 == len(Z) or Z[i + 1][0] > 0]
            SH = ["max(T-%.6f,0)*(%.12f)" % (b, 1 / q - 1 / p) for (_, p), (b, q) in zip(Z, Z[1:])]; co_nhom = max(1, math.isqrt(len(SH)))   # ffmpeg chi cho cong lien ~97 so hang trong 1 ngoac (24/12: clip 75 phut, 277 lan doi bi loi): gom thanh tung nhom co ngoac
            doi_gio = "'(T/%.6f%s)/TB'" % (Z[0][1], "".join("+(%s)" % "+".join(SH[i:i + co_nhom]) for i in range(0, len(SH), co_nhom)))
        try:
            vao = subprocess.Popen([ff, "-v", "error", "-nostdin", *HW, "-ss", ("%.4f" if mot_toc else "%.6f") % g0, "-t", "%.4f" % (giay(k1) - g0 + 1), "-i", clip, "-vf", "scale=%d:%d,setsar=1,setpts=%s,fps=30:start_time=0" % (w, h, doi_gio), "-frames:v", str(m), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=AN)
            ra_p = subprocess.Popen([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "%dx%d" % (W, H), "-r", "30", "-i", "-", *(am if tron else []), "-map", "0:v", *(am_ra("1:a:0") if tron and co_tieng else []),
                                     *ma_hoa, "-pix_fmt", "yuv420p", "-r", "30", "-frames:v", str(m), *(["-movflags", "+faststart"] if tron else []), "-f", "mp4", tep], stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=AN)
            with khoa: TT.extend([vao, ra_p])
            e = []; [threading.Thread(target=lambda q=q: e.append(q.read()[-2000:]), daemon=True).start() for q in (vao.stderr, ra_p.stderr)]; hang = queue.Queue(4)
            def ghi_ra():
                while True:
                    b = hang.get()
                    if b is None: break
                    try: ra_p.stdin.write(b)
                    except OSError: break
            th = threading.Thread(target=ghi_ra, daemon=True); th.start(); da = 0
            with torch.inference_mode():
                while da < m and not loi:
                    buf = np.empty((L, co), np.uint8); c = 0
                    while c < L and da + c < m:
                        mv = memoryview(buf[c]); got = 0
                        while got < co:
                            r = vao.stdout.readinto(mv[got:])
                            if not r: break
                            got += r
                        if got < co: break
                        c += 1
                    if not c: break
                    x = torch.from_numpy(buf[:c]).to(may); T = []
                    for j in range(c):
                        z, cx, cy, l = khung(k0 + da + j); T.append([[(-1 if l else 1) * 2 * nx / z, 0, 2 * cx - 1], [0, 2 * ny / z, 2 * cy - 1]])
                    T = torch.tensor(T, dtype=torch.float32, device=may)
                    y = F.grid_sample(x[:, :w * h].reshape(c, 1, h, w).float(), F.affine_grid(T, (c, 1, H, W), align_corners=False), mode="bilinear", padding_mode="border", align_corners=False)
                    uv = F.grid_sample(x[:, w * h:].reshape(c, 2, ch, cw).float(), F.affine_grid(T, (c, 2, CH, CW), align_corners=False), mode="bilinear", padding_mode="border", align_corners=False)
                    hang.put(torch.cat([y.reshape(c, -1), uv.reshape(c, -1)], 1).round_().clamp_(0, 255).to(torch.uint8).cpu().numpy()); da += c
                    with khoa:
                        xong[i] = da; p = int(100 * sum(xong) / n)
                        if p != cuoi[0]: cuoi[0] = p; bao(p)
            hang.put(None); th.join(); vao.kill(); ra_p.stdin.close(); ma = ra_p.wait()
            if ma or da < (m * .98 if k1 == n else m) or not os.path.exists(tep):   # chi khuc cuoi moi duoc hut vai khung (het clip)
                with khoa: loi.append("khúc %d/%d: %d/%d khung, %s" % (i + 1, len(xong), da, m, " ".join(b"".join(e).decode("utf-8", "replace").split())[-250:]))
        except Exception as ex:
            with khoa: loi.append("khúc %d/%d: %s %s" % (i + 1, len(xong), type(ex).__name__, ex))
        finally:
            for p_ in (vao, ra_p):
                try:
                    if p_ is not None and p_.poll() is None: p_.kill()
                except OSError: pass
    if len(moc) == 2: khuc(0, 0, n, tam, True)
    else:
        teps = ["%s.k%d.mp4.tam" % (ra[:-4], i + 1) for i in range(len(moc) - 1)]; tieng = ra[:-4] + ".am.mp4.tam"; dsf = ra[:-4] + ".ds.mp4.tam"; p_am = None   # ten ket thuc .mp4.tam: bam DUNG thi tool don het
        try:
            if co_tieng: p_am = subprocess.Popen([ff, "-v", "error", "-nostdin", "-y", *am, "-vn", *am_ra("0:a:0"), "-f", "mp4", tieng], stderr=subprocess.PIPE, creationflags=AN)
            LG = [threading.Thread(target=khuc, args=(i, moc[i], moc[i + 1], teps[i], False)) for i in range(len(teps))]
            for t in LG: t.start()
            for t in LG: t.join()
            if not loi and p_am is not None:
                e_am = p_am.communicate()[1]
                if p_am.returncode or not os.path.exists(tieng): loi.append("tiếng: " + " ".join(e_am.decode("utf-8", "replace").split())[-250:])
            if not loi:
                with open(dsf, "w", encoding="utf-8") as fd: fd.write("".join("file '%s'\n" % t.replace("\\", "/").replace("'", "'\\''") for t in teps))
                r = subprocess.run([ff, "-v", "error", "-nostdin", "-y", "-f", "concat", "-safe", "0", "-i", dsf, *(["-i", tieng] if co_tieng else []), "-map", "0:v", *(["-map", "1:a:0"] if co_tieng else []), "-c", "copy", "-movflags", "+faststart", "-f", "mp4", tam], capture_output=True, creationflags=AN)
                if r.returncode: loi.append("nối khúc: " + " ".join(r.stderr.decode("utf-8", "replace").split())[-250:])
        finally:
            if p_am is not None and p_am.poll() is None: p_am.kill(); p_am.wait()
            for t in teps + [tieng, dsf]:
                try:
                    if os.path.exists(t): os.remove(t)
                except OSError: pass
    if os.path.exists(tep_loc): os.remove(tep_loc)
    da = sum(xong)
    if loi or da < n * .98 or not os.path.exists(tam):
        if os.path.exists(tam): os.remove(tam)
        raise SystemExit("dựng MP4 lỗi (%d/%d khung): %s" % (da, n, " | ".join(loi)))
    os.replace(tam, ra); return ra, da / 30

def lam(J, thu):
    t0 = time.time(); clip = J["clip"]; toc = float(J.get("toc") or 1); tocs = sorted({round(min(2., max(.5, float(x))), 3) for x in J.get("tocs") or []}); tocs = tocs if len(tocs) > 1 else []; M4 = J.get("mp4")
    if not os.path.isfile(clip): raise SystemExit("không thấy clip " + clip)
    if not thu and not M4 and not os.path.isdir(ROOT): raise SystemExit("không thấy thư mục dự án CapCut: " + ROOT + " (đặt lại ở tab CÀI ĐẶT)")
    w, h, dai = thong_tin(clip); tile = w / h
    P = [[[max(0., float(a)), min(float(b), dai)] for a, b in ([[p["hook"]["a"], p["hook"]["b"]]] if p.get("hook") else []) + p["cuts"]] for p in J["part"]]; P = [[k for k in p if k[1] - k[0] > .2] for p in P]
    vung = []                                             # gop cac khuc gan nhau: do mat 1 lan cho ca vung, khong do ca clip neu chi lay vai khuc
    for a, b in sorted(k for p in P for k in p):
        if vung and a - vung[-1][1] < 5: vung[-1][1] = max(vung[-1][1], b)
        else: vung.append([a, b])
    if not vung: raise SystemExit("không có đoạn nào để rải")
    tong = sum(b - a for a, b in vung) * FPS; xong = [0, -1]; may = []
    def bao(n):
        xong[0] += n; k = min(97, int((35 if M4 else 97) * xong[0] / tong))   # MP4: do mat 35%, dung hinh 65%
        if k != xong[1]: xong[1] = k; in_("PT %d" % k)
    in_("BUOC Dò mặt %d phút %02d giây hình…" % divmod(int(tong / FPS), 60)); DV = []
    LA = []
    if tocs: luong = [threading.Thread(target=lambda a=a, b=b: LA.append((a, b, do_lang(clip, a, b))), daemon=True) for a, b in vung]; [x.start() for x in luong]   # nghe tieng song song luc do mat
    for a, b in vung: D = do_mat(clip, a, b, w, h, may, bao); DV.append((a, b, D, noi(D)))
    t1 = time.time(); in_("BUOC Rải keyframe…"); KQ = []; S = np.zeros(5, int); hat = 7; nhip = None
    if tocs:
        for x in luong: x.join()
        nhip = Nhip(tocs, "%s|%d" % (os.path.basename(clip).lower(), os.path.getsize(clip)), lambda t: next((f(t) for a, b, f in LA if a - .1 <= t <= b + .1), 0.))   # hat theo ten clip: moi clip mot kieu, dung lai clip cu thi ra y cu
    for p in P:
        KH = []
        for a, b in p:
            _, _, D, T = next(v for v in DV if v[0] <= a and b <= v[1]); b = min(b, (D["dau"] + len(D["mat"])) / FPS + .1, dai); DS = rai(D, T, a, b, tile, toc, hat, nhip); hat += 1; S += cham(DS, T, tile); KH.append((a, DS, nhip.lay() if nhip else [(a, toc)]))
        KQ.append(KH)
    if nhip:
        X = [(b - a, t) for KH in KQ for _, DS, d in KH for (a, t), b in zip(d, [m[0] for m in d[1:]] + [DS[-1][1]])]
        in_("TOCDO %d lần đổi, %d lần rơi đúng lúc lặng | %s" % (nhip.lan, nhip.yen, ", ".join("%.2f: %d%%" % (v, round(100 * sum(d for d, t in X if t == v) / max(.1, sum(d for d, _ in X)))) for v in tocs)))
        if thu: in_("NHIP", json.dumps([d for KH in KQ for _, _, d in KH]))
    ten = J["ten"].strip(" ."); duoi = J.get("duoi", "")                       # 25/12 anh chot: ban da keyframe giu NGUYEN ten clip, khong duoi " - KEYFRAME", khong cat 45 chu
    ten = ten[:max(40, 225 - len(os.path.abspath(M4))) if M4 else 80].strip(" .")   # chi cat khi duong dan qua dai voi Windows (du an CapCut con tao thu muc con ben trong)
    if thu: in_("THU", json.dumps([[[a, b, int(l), K] for a, b, l, K in DS] for KH in KQ for _, DS, _ in KH], default=float))
    elif M4:
        in_("BUOC Dựng MP4…"); f, g = mp4(clip, M4, ten + duoi, [k for KH in KQ for k in KH], w, h, dai, lambda p: in_("PT %d" % (35 + p * 64 // 100))); in_("MP4 %s|%.1f" % (f, g))
    elif J.get("moi_part"):
        for i, KH in enumerate(KQ):
            if KH: in_("DUAN %s|%s|%d|%d|%.1f" % ghi(clip, "%s - %s%s" % (ten, (J["part"][i].get("nhan") or "Part %02d" % (i + 1)), duoi), KH, w, h, dai))
    else: in_("DUAN %s|%s|%d|%d|%.1f" % ghi(clip, ten + duoi, [k for KH in KQ for k in KH], w, h, dai))
    if not S[0]: in_("GHICHU không thấy mặt nào đủ rõ, dự án chỉ có trượt và cắt lật, không có zoom")
    if S[3]: in_("GHICHU %d đoạn có mốc keyframe sai" % S[3])
    in_("CHAM do %.1fs, tong %.1fs, may %s | khung phong %d, mat tron trong khung %.1f%%, gan giua %.1f%%, khong thay mat %.1f%%, loi moc %d" % (t1 - t0, time.time() - t0, may[0].may if may else "nho san", S[0], 100 * S[1] / max(1, S[0]), 100 * S[2] / max(1, S[0]), 100 * S[4] / max(1, S[0]), S[3]))
    if may or M4:                                         # (27/12) cho nhat ky tab KEYFRAME: may nao dang lam, khau nao lau
        import torch; the = torch.cuda.is_available() and os.environ.get("TT_KF_CPU") != "1"
        in_("MAYCHAY %s | dò mặt %s%s" % (("card " + torch.cuda.get_device_name(0).replace("NVIDIA GeForce ", "")) if the else "CPU (chưa dùng được card NVIDIA nên chậm)", "%.0f giây" % (t1 - t0) if may else "có sẵn", ", dựng MP4 %.0f giây" % (time.time() - t1) if M4 and not thu else ""))
    in_("PT 100")

if __name__ == "__main__":
    try: lam(json.load(open(sys.argv[1], encoding="utf-8-sig")), "--thu" in sys.argv)
    except (Exception, SystemExit) as e:
        in_("LOI " + ("" if isinstance(e, SystemExit) else type(e).__name__ + " ") + " ".join(str(e).split())[:300]); sys.exit(1)
