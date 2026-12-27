# Dung THANG ra MP4 9:16 theo bo cuc mot du an CapCut (chi DOC du an), khong can mo CapCut.
#   python -I -B -X utf8 dung_mau.py danhsach                         -> "DSMAU <json>"
#   python -I -B -X utf8 dung_mau.py khung <mau> <clip> <giay> <ra.png> [tit] [nhan] [lop phu: 1/0]
#   python -I -B -X utf8 dung_mau.py mp4 <viec.json>                  -> "PT <part> <0-100>", "MP4 <duong dan>|<giay>", "LOI ..."
# viec.json: {"clip","ten","mau","toc":null|so,"lat_giay":null|so,"lat":bool (lat ngang ca clip),"phude":bool,"giong":bool,"ra":thu muc,"chu_file":null|json tung chu,
#             "part":[{"cuts":[[a,b]...],"hook":{a,b}|null,"tit","nhan","ra":null|duong dan mp4}]}
# Lam lai duoc: nen mo / anh nen / lop video (vi tri, co, nghieng, crop, lat N giay, toc do) / tit / Part N / phu de / song am / hat phim / net + mau gan giong.
# KHONG lam lai duoc: hieu ung rieng cua CapCut (Zoom Lens, Retro Flicker, Film Wave, Firefly...), doi giong Magnetic chi gan giong.
import concurrent.futures as cf, difflib, json, math, os, re, shutil, subprocess, sys, tempfile, threading, time
B = os.environ.get("TT_BIN") or r"D:\Claude\installers\ffmpeg\ffmpeg-9.1-essentials_build\bin"
FF, FP = os.path.join(B, "ffmpeg.exe"), os.path.join(B, "ffprobe.exe")
ROOT = os.environ.get("TT_CAPCUT_DRAFTS") or r"D:\CapCut Drafts"
HERE = os.path.dirname(os.path.abspath(__file__)); MAU = os.path.join(os.path.dirname(HERE), "mau"); NHO = os.path.join(MAU, "bo-cuc")
W, H, FPS, NW = 1080, 1920, 30, 0x08000000
TRON = "Trơn (không hiệu ứng)"
doc = lambda f: json.loads(open(f, encoding="utf-8-sig").read().replace("%LOCALAPPDATA%", os.environ.get("LOCALAPPDATA", "").replace("\\", "/")))

# ---------------- rut bo cuc ----------------
def _chu(x, seg):
    """Kieu chu cua 1 material text."""
    try: c = json.loads(x["content"]); st = (c.get("styles") or [{}])[0]; t = c.get("text", "")
    except Exception: st, t = {}, ""
    rgb = lambda q: "#" + "".join(f"{round(max(0, min(1, v)) * 255):02x}" for v in q[:3])
    sol = lambda q: (((q or {}).get("content") or {}).get("solid") or {}).get("color")
    f = (st.get("font") or {}).get("path") or x.get("font_path") or ""; sk = st.get("strokes") or []; sh = (st.get("shadows") or [None])[0]
    cl = seg.get("clip") or {}; tf = cl.get("transform") or {}; sc = (cl.get("scale") or {}).get("x", 1)
    o = dict(chu=t, font=f, co=float(st.get("size") or x.get("font_size") or 10) * sc, mau=rgb(sol(st.get("fill")) or [1, 1, 1]), vien=rgb(sol(sk[0]) or [0, 0, 0]) if sk else "", day=float(sk[0].get("width", .06)) if sk else 0,
             nen=x.get("background_color") if x.get("background_style") else "", nen_mo=float(x.get("background_alpha", 1) or 1), bo=float(x.get("background_round_radius") or 0), px=float(x.get("background_width") or .14), py=float(x.get("background_height") or .14),
             rong=min(1, x["fixed_width"] / 736.6) if (x.get("fixed_width") or -1) > 0 else float(x.get("line_max_width") or .82), x=float(tf.get("x", 0)), y=float(tf.get("y", 0)), bong="")
    if sh and sh.get("distance", 0) > 2: o["bong"] = rgb(sol(sh) or [0, 0, 0])
    return o

def rut(d, ten):
    """Bo cuc tu draft_content.json (dict)."""
    M = d["materials"]; by = {x["id"]: (k, x) for k, v in M.items() if isinstance(v, list) for x in v if isinstance(x, dict) and "id" in x}
    cw, ch = (d.get("canvas_config") or {}).get("width") or W, (d.get("canvas_config") or {}).get("height") or H
    S = dict(ten=ten, doc=ch > cw, nen=dict(kieu="mau", mau="#000000"), video=[], anh=[], tit=None, part=None, phude=None, toc=1.0, lat=0, giong="", net=0., hat=False, song=None, bo=[], clip="")
    lop = []; lat_ds = []
    for ti, t in enumerate(d["tracks"]):
        G = [g for g in t.get("segments", []) if g.get("material_id") in by]
        if not G or t.get("attribute", 0) & 2: continue             # bit 2: anh da an track nay trong CapCut
        if t["type"] == "video":
            V = [g for g in G if by[g["material_id"]][1].get("type") == "video" and not any(by.get(r, ("",))[0] == "drafts" for r in g["extra_material_refs"])]
            if V:
                g = max(V, key=lambda g: g["target_timerange"]["duration"]); kieu = {}
                for q in V: kieu.setdefault(json.dumps([q["clip"]["scale"], q["clip"]["rotation"], q["clip"]["transform"]], sort_keys=True), []).append(q)   # kieu dat hinh dung nhieu nhat
                g = max(kieu.values(), key=len)[0] if len(V) > 2 else g; lop.append(("video", g, ti)); ds = [q["target_timerange"]["duration"] / 1e6 for q in V]
                L = [bool((q["clip"].get("flip") or {}).get("horizontal")) for q in V]
                if len(V) >= 6 and sum(a != b for a, b in zip(L, L[1:])) >= len(L) * .5: lat_ds += ds[:-1]
                if not S["clip"]: S["clip"] = by[V[0]["material_id"]][1].get("material_name") or ""
            else: lop.append(("anh", G[0], ti))
        elif t["type"] in ("effect", "filter", "adjust"):
            for g in G[:1]:
                m = by[g["material_id"]][1]; n = m.get("name") or t["type"]
                if t["type"] == "filter": S["net"] = max(S["net"], float(m.get("value", 1) or 1)); S["bo"] += [] if n == "4K" else [n]
                elif t["type"] == "adjust": S["net"] = max(S["net"], .45)
                elif re.search(r"grain|noise|film wave|dust", n, re.I): S["hat"] = True; S["bo"] += [] if re.search(r"grain|noise", n, re.I) else [n]
                else: S["bo"].append(n)
        elif t["type"] == "sticker":
            m = by[G[0]["material_id"]][1]; n = m.get("name") or ""; c = G[0]["clip"]
            if re.search(r"wave|audio|sound", n, re.I): S["song"] = dict(x=c["transform"]["x"], y=c["transform"]["y"], co=c["scale"]["x"])
            else: S["bo"].append("nhãn dán " + n)
        elif t["type"] == "text":
            co = [g for g in G if by[g["material_id"]][0] == "texts"]
            if co:
                x = by[co[0]["material_id"]][1]; k = _chu(x, co[0]); fx = " ".join((by[r][1].get("name") or "") for r in co[0]["extra_material_refs"] if r in by)
                if re.search(r"neon|green gl", fx, re.I): k["bong"] = "#2ee84a"; k["sang"] = 2 if re.search("green gl", fx, re.I) else 1
                if x.get("type") == "subtitle" and not re.search("[A-Za-z]{3}.* .*", k["chu"]) and len(co) == 1: continue
                if re.match(r"\s*part\s*\d+", k["chu"], re.I): S["part"] = S["part"] or k
                elif x.get("type") == "subtitle" and (len(co) > 12 or S["tit"]): S["phude"] = S["phude"] or k
                elif len(k["chu"].strip()) > 1 and (not S["tit"]) and k["y"] > 0: S["tit"] = k
            else:                                                  # text_templates: lay font + vi tri, to sang chu dang noi
                m = by[G[0]["material_id"]][1]; r = next((z.get("text_material_id") for z in m.get("text_info_resources", []) if z.get("text_material_id") in by), None)
                k = _chu(by[r][1], G[-1]) if r else dict(font="", co=10, mau="#ffffff", vien="#000000", day=.08); cl = G[-1]["clip"]; k.update(y=cl["transform"]["y"], x=cl["transform"]["x"], sangchu="#ffe600")
                if len(G) > 5 and not S["phude"]: S["phude"] = k
    vid = [x for x in lop if x[0] == "video"]
    if not vid: return None
    for k, (_, g, ti) in enumerate(vid):
        m = by[g["material_id"]][1]; c = m.get("crop") or {}; cl = g["clip"]; R = [by[r] for r in g["extra_material_refs"] if r in by]
        sm = next((x for kk, x in R if kk == "smart_crops"), None); tl = None
        if sm and ":" in str(sm.get("crop_ratio", "")) and c.get("upper_left_x", 0) + c.get("upper_left_y", 0) < .004 and c.get("lower_right_x", 1) + c.get("lower_right_y", 1) > 1.996: a, b = str(sm["crop_ratio"]).split(":"); tl = float(a) / float(b)
        S["video"].append(dict(sx=cl["scale"]["x"], sy=cl["scale"]["y"], x=cl["transform"]["x"], y=cl["transform"]["y"], xoay=cl.get("rotation", 0), mo=cl.get("alpha", 1), crop=[c.get("upper_left_x", 0), c.get("upper_left_y", 0), c.get("lower_right_x", 1), c.get("lower_right_y", 1)], tile=tl, ti=ti))
        cv = next((x for kk, x in R if kk == "canvases"), None)
        if k == 0 and cv:
            if cv.get("type") == "canvas_blur": S["nen"] = dict(kieu="mo", mo=cv.get("blur") or .5)
            elif cv.get("type") == "canvas_color" and cv.get("color"): S["nen"] = dict(kieu="mau", mau=cv["color"][:7])
        au = next((x.get("name") for kk, x in R if kk == "audio_effects"), "")
        if au and not S["giong"]: S["giong"] = au
        S["toc"] = round(float(g.get("speed") or 1), 2)
    for _, g, ti in [x for x in lop if x[0] == "anh"]:
        m = by[g["material_id"]][1]; p = m.get("path") or ""; cl = g["clip"]
        if not p or not os.path.exists(p): S["bo"].append("ảnh nền (mất tệp " + os.path.basename(p) + ")"); continue
        mix = any(x.get("type") == "mix_mode" for r in g["extra_material_refs"] if r in by for x in [by[r][1]]); mo = float(cl.get("alpha", 1))
        # anh dac, phu kin, nam tren lop video: CapCut da che het video -> anh chi co nghia khi lam nen (anh de lop tren roi ha thu tu)
        S["anh"].append(dict(tep=p, co=cl["scale"]["x"], x=cl["transform"]["x"], y=cl["transform"]["y"], xoay=cl.get("rotation", 0), mo=mo, tron=mix, duoi=not mix and (mo > .95 or ti < max(v["ti"] for v in S["video"]))))
    if lat_ds: S["lat"] = round(sorted(lat_ds)[len(lat_ds) // 2], 1)
    if S["tit"]:
        t = re.sub(r"\W+", " ", S["tit"]["chu"].lower()).strip(); c = re.sub(r"\W+", " ", os.path.splitext(S["clip"])[0].lower()).strip()
        S["tit_co_dinh"] = len(t) <= 30 and difflib.SequenceMatcher(None, t, c[:len(t) + 8]).ratio() < .6
    S["bo"] = sorted(set(S["bo"])); return S

def _con_anh(S):
    """Bo cuc lay tu bo nho: lop anh nao da mat tep thi bo (rut() cung bo nhu vay), khong de lop_anh vap FileNotFoundError."""
    mat = [a for a in S.get("anh", []) if not os.path.exists(a.get("tep") or "")]
    if mat: S["anh"] = [a for a in S["anh"] if a not in mat]; S["bo"] = sorted(set(S.get("bo", []) + ["ảnh nền (mất tệp " + os.path.basename(a.get("tep") or "") + ")" for a in mat]))
    return S

def lay_mau(ten):
    if not ten or ten == TRON: return dict(ten=TRON, doc=True, nen=dict(kieu="mo", mo=.75), video=[dict(sx=1, sy=1, x=0, y=0, xoay=0, mo=1, crop=[0, 0, 1, 1], tile=None)], anh=[], tit=None, part=None, phude=None, toc=1.0, lat=0, giong="", net=0, hat=False, song=None, bo=[], clip="")
    f = os.path.join(ROOT, ten, "draft_content.json"); o = os.path.join(NHO, re.sub(r'[\\/:*?"<>|]', "_", ten) + ".json")
    if os.path.exists(f):
        try:
            if os.path.exists(o) and os.path.getmtime(o) > max(os.path.getmtime(f), os.path.getmtime(__file__)): return _con_anh(doc(o))
        except (OSError, ValueError): pass                              # tien trinh khac dang ghi lai bo cuc nho (hoac tep nho hong): rut thang tu du an
        S = rut(doc(f), ten)
        if S:
            tam = f"{o}.{os.getpid()}.tam"                                # ten tam RIENG tung tien trinh: may luong dung cung luc ghi lai 1 mau khong giam chan nhau
            try:
                os.makedirs(NHO, exist_ok=True)
                with open(tam, "w", encoding="utf-8") as g: json.dump(S, g, ensure_ascii=False, indent=1)
                os.replace(tam, o)
            except OSError:                                              # thua tien trinh khac (no dang mo tep): S da co san, chi bo viec nho
                try: os.remove(tam)
                except OSError: pass
            return S
        raise SystemExit("Du an CapCut '" + ten + "' khong co lop video nao")
    rx = os.path.join(MAU, "rx-" + ten + ".json")
    if os.path.exists(rx):
        N = doc(rx); d = dict(materials={}, tracks=[])
        for L in N["video"] + N["phu"] + ([N["tit"]] if N.get("tit") else []):
            d["materials"].setdefault(L["kind"], []).append(L["mat"])
            for k, x in L["refs"]: d["materials"].setdefault(k, []).append(x)
            d["tracks"].append(dict(type=L["track"]["type"], segments=[L["seg"]]))
        S = rut(d, ten); S["lat"] = 4 if N.get("lat") else 0; return S
    if os.path.exists(o): return _con_anh(doc(o))                   # du an da xoa: dung bo cuc da nho
    o2 = os.path.join(MAU, "bo-cuc-san", os.path.basename(o))       # bo cuc gui kem ban cho ban (Mojca): chi dung khi may khong co du an, khong co rx, khong co bo nho rieng
    if os.path.exists(o2): return _con_anh(doc(o2))
    raise SystemExit("Khong thay mau '" + ten + "'")

def danhsach():
    R = []; co = set()
    ds = []
    if os.path.isdir(ROOT): ds = [(os.path.getmtime(os.path.join(ROOT, n, "draft_content.json")), n) for n in os.listdir(ROOT) if os.path.exists(os.path.join(ROOT, n, "draft_content.json")) and not n.startswith((".", "LOC ", "REACTION "))]
    for t, n in sorted(ds, reverse=True):
        try: S = lay_mau(n)
        except (Exception, SystemExit): continue
        if S.get("doc"): R.append((S, "capcut", t)); co.add(n)
    for f in sorted(os.listdir(MAU)) if os.path.isdir(MAU) else []:
        if f.startswith("rx-") and f.endswith(".json") and f[3:-5] not in co:
            try: R.append((lay_mau(f[3:-5]), "rx", os.path.getmtime(os.path.join(MAU, f)))); co.add(f[3:-5])
            except (Exception, SystemExit): pass
    if os.path.isdir(NHO):
        for f in sorted(os.listdir(NHO)):
            if f.endswith(".json") and f[:-5] not in co: S = _con_anh(doc(os.path.join(NHO, f))); R.append((S, "nho", 0)) if S["ten"] not in co else None
    print("DSMAU " + json.dumps([dict(ten=S["ten"], nguon=k, sua=int(t), lop=len(S["video"]), anh=len(S["anh"]), tit=(S["tit"] or {}).get("chu", ""), co_dinh=bool(S.get("tit_co_dinh")), part=bool(S["part"]), phude=bool(S["phude"]), toc=S["toc"], lat=S["lat"], giong=S["giong"], bo=S["bo"], clip=S["clip"]) for S, k, t in R], ensure_ascii=False), flush=True)

# ---------------- chu ----------------
_font = {}
def _f(p, co):
    from PIL import ImageFont
    if (p, co) not in _font:
        for q in (p, os.path.join(MAU, "font", os.path.basename(p or "x")), r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
            try: _font[(p, co)] = ImageFont.truetype(q, co); break
            except Exception: continue
    return _font[(p, co)]
CO = 6.17                                                         # 1 don vi co chu CapCut = CO px (khung 1080x1920), do tren bia du an that
def _hex(c, a=1.0): c = (c or "#000000").lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (round(255 * a),)

def ve_chu(im, k, chu):
    """Ve 1 khoi chu kieu CapCut: ngat dong theo do rong, nen bo goc, vien, bong/neon."""
    from PIL import Image, ImageDraw, ImageFilter
    chu = re.sub(r"[ \t]+", " ", chu).strip()
    if not chu: return
    px = max(12, round(k["co"] * CO)); f = _f(k.get("font"), px); D = ImageDraw.Draw(im); rong = k.get("rong", .82) * W
    thieu = [c for c in set(chu) if c.strip() and f.getmask(c).getbbox() is None]
    if thieu: chu = "".join(c for c in chu if c not in thieu).strip() or chu
    dong = []
    for doan in chu.split("\n"):
        d = ""
        for w in doan.split():
            if d and D.textlength(d + " " + w, font=f) > rong: dong.append(d); d = w
            else: d = (d + " " + w).strip()
        dong.append(d)
    while len(dong) > 4 and px > 30: return ve_chu(im, dict(k, co=k["co"] * .85), chu)
    hb = D.textbbox((0, 0), "HXM", font=f); cao = hb[3] - hb[1]; dg = round(px * 1.04); hh = dg * (len(dong) - 1) + cao
    cx, cy = W / 2 + k.get("x", 0) * W / 2, H / 2 - k.get("y", 0) * H / 2; rw = max(D.textlength(d, font=f) for d in dong); y0 = cy - hh / 2
    if k.get("nen"):
        ax, ay = k["px"] * px * 2.29, k["py"] * px * 1.68 + (dg - cao) / 2; r = min(ay + cao / 2, k.get("bo", 0) * (cao + 2 * ay) * .62)
        D.rounded_rectangle([cx - rw / 2 - ax, y0 - ay, cx + rw / 2 + ax, y0 + hh + ay], r, fill=_hex(k["nen"], k.get("nen_mo", 1)))
    def viet(dd, dx=0, dy=0, **kw):
        for i, d in enumerate(dong): dd.text((cx + dx, y0 + i * dg - hb[1] + dy), d, font=f, anchor="ma", **kw)
    if k.get("sang"):                                              # neon: quang sang quanh chu
        L = Image.new("RGBA", im.size, (0, 0, 0, 0)); q = max(2, round(px * (.05 if k["sang"] == 1 else .17))); viet(ImageDraw.Draw(L), fill=_hex(k["bong"]), stroke_width=q, stroke_fill=_hex(k["bong"])); im.alpha_composite(L.filter(ImageFilter.GaussianBlur(px * .06))); viet(D, fill=_hex(k["bong"]), stroke_width=q, stroke_fill=_hex(k["bong"]))
        if k["sang"] == 2: viet(D, fill=_hex("#000000"), stroke_width=round(px * .075), stroke_fill=_hex("#000000"))
    elif k.get("bong"): viet(D, px * .06, px * .06, fill=_hex(k["bong"]), stroke_width=round(px * .05), stroke_fill=_hex(k["bong"]))
    v = round(k.get("day", 0) * px * 1.9) if k.get("vien") else 0
    viet(D, fill=_hex(k["mau"]), **(dict(stroke_width=v, stroke_fill=_hex(k["vien"])) if v else {}))
    return y0 + hh + (k["py"] * px * 1.68 + (dg - cao) / 2 if k.get("nen") else 0)      # mep duoi cua khoi chu (px)

# mac dinh khi mau khong co: tit tren, Part duoi
TIT0 = dict(font=r"C:\Windows\Fonts\ariblk.ttf", co=10, mau="#ffffff", vien="#000000", day=.07, nen="", rong=.82, x=0, y=.70)
def lop_chu(S, tit, nhan):
    from PIL import Image
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); t = S["tit"] or TIT0
    day = ve_chu(im, t, tit) if tit else None
    if nhan:
        p = S["part"]
        if not p:                                                    # mau khong co lop Part: dat ngay duoi tit (khong de len phu de, khong bi giao dien TikTok che)
            co = min(t["co"], 10); px = max(12, round(co * CO))
            yp = 1 - 2 * (day + px * 1.15) / H if day is not None and day + px * 2.2 < H * .45 else (-.68 if not S["phude"] or S["phude"]["y"] > -.6 else -.8)
            p = dict(t, y=yp, co=co)
        ve_chu(im, p, nhan)
    return im

def lop_anh(a):
    """Anh nen / anh phu thanh 1 tam dung khung."""
    from PIL import Image
    im = Image.open(a["tep"]).convert("RGBA"); k = min(W / im.width, H / im.height) * a["co"]; im = im.resize((max(2, round(im.width * k)), max(2, round(im.height * k))), Image.LANCZOS)
    if a["xoay"]: im = im.rotate(-a["xoay"], expand=True, resample=Image.BICUBIC)
    if a["mo"] < .99 and not a["tron"]: im.putalpha(im.getchannel("A").point(lambda v: round(v * a["mo"])))
    n = Image.new("RGBA", (W, H), (0, 0, 0, 0)); n.paste(im, (round(W / 2 + a["x"] * W / 2 - im.width / 2), round(H / 2 - a["y"] * H / 2 - im.height / 2))); return n

# ---------------- phu de ----------------
def bo_lui(W):
    """Whisper nghe tung khuc 30 giay, khuc sau GOI len 10 giay cuoi cua khuc truoc. Cho noi khong khop thi doan goi nhau co 2 ban:
    chu lap, moc LUI ve truoc -> phu de chong len nhau. O moi cho lui: giu ban CU toi giua doan goi nhau, tu do lay ban MOI
    (cuoi khuc cu hay bia chu kieu "Thank you.", dau khuc moi hay mat chu). Ban nao thua han o nua cua no thi lay tron ban kia.
    Tep cu (moc bi kep: s giong nhau, e < s) duoc dung lai moc truoc. Chay lai tren ket qua da sach thi khong doi gi.
    PhuDe.cs co ban C# y het (BoLui): sua o day thi sua ca ben do."""
    import re
    A = []; i = 0; n = len(W)
    while i < n:                                                         # tep cu: dung lai moc bat dau cua cum chu bi kep
        w = W[i]
        if w["e"] < w["s"] - .001:
            S = w["s"]; truoc = None
            while i < n and abs(W[i]["s"] - S) < 1e-6:
                e = W[i]["e"]; s = max(0., e - .3) if truoc is None else min(truoc, e - .02)
                A.append(dict(W[i], s=(s * 100 + .5) // 1 / 100)); truoc = e; i += 1
            continue
        A.append(w); i += 1
    giua = lambda q: (q["s"] + q["e"]) / 2
    chuan = lambda q: "".join(c for ch in q["w"] for c in ch.lower() if (c.isalpha() or c.isdecimal()) and c < "\U00010000")   # = ChuanChu ben C#
    def dem(L, a, b):                                                    # so chu KHAC NHAU co diem giua trong [a, b): vong chu bia lap di lap lai chi tinh vai chu
        return len(set(chuan(q) or "#%d" % int((q["s"] * 10 + .5) // 1) for q in L if a <= giua(q) < b))
    R = []; i = 0; n = len(A)
    while i < n:
        w = A[i]
        if R and w["s"] < R[-1]["s"] - .15:
            lo = w["s"]; hi = max(min(q["e"], q["s"] + 1.5) for q in R[-80:]); j = i
            while j < n and giua(A[j]) < hi and (j == i or A[j]["s"] >= A[j - 1]["s"] - .15): j += 1
            if j > i:
                k = len(R)
                while k > 0 and giua(R[k - 1]) >= lo: k -= 1
                O, N = R[k:], A[i:j]; c = (lo + hi) / 2; bo_duoi = False
                if dem(O, lo, c) * 2 < dem(N, lo, c): c = lo             # ban cu gan nhu khong co gi o nua dau: lay tron ban moi
                elif dem(N, c, 1e9) * 2 < dem(O, c, 1e9):                # ban moi gan nhu khong co gi o nua sau: giu tron ban cu...
                    duoi = [q for q in O if giua(q) >= c]; dau = [q for q in O if giua(q) < c] or R[max(0, k - 1):k]
                    bo_duoi = (not any(giua(q) >= c for q in N) and 0 < len(duoi) <= 3 and
                               ((bool(dau) and duoi[0]["s"] - dau[-1]["e"] > 2) or all(q["e"] - q["s"] <= .06 for q in duoi)))
                    if not bo_duoi: c = 1e9                              # ...tru khi duoi do la chu bia cuoi khuc (<= 3 chu sau khoang lang, ban moi khong nghe thay): bo duoi
                tot = None
                if lo < c < 1e9 and not bo_duoi:                         # cat dung cho CA HAI ban cung bat dau 1 chu (uu tien cung chu), gan giua nhat: khong mat, khong lap chu o cho cat
                    for a_, x in enumerate(O):
                        for b_, y in enumerate(N):
                            if abs(x["s"] - y["s"]) <= .12:
                                d = abs(x["s"] - c) - (2 if chuan(x) and chuan(x) == chuan(y) else 0)
                                if tot is None or d < tot[0]: tot = (d, a_, b_)
                if tot: O, N = O[:tot[1]], N[tot[2]:]
                else:                                                    # khong co moc chung: ban cu toi c, ban moi lay nhung chu KET THUC sau chu cu cuoi cung (so theo giua chu thi 1 chu co the roi khoi ca hai ban)
                    O = [q for q in O if giua(q) < c]; d = O[-1]["e"] if O else c
                    N = [q for q in N if q["e"] > d + .05 and giua(q) >= min(c, d) - .4]
                    if O and N and chuan(O[-1]) and chuan(O[-1]) == chuan(N[0]) and N[0]["s"] - O[-1]["e"] < .5: N = N[1:]   # 1 chu nam vat qua cho cat: khong de lap
                R = R[:k] + O + N; i = j; continue
        R.append(w); i += 1
    for i in range(1, len(R)):                                           # moc luon tang dan
        if R[i]["s"] < R[i - 1]["s"]: R[i] = dict(R[i], s=R[i - 1]["s"], e=max(R[i]["e"], ((R[i - 1]["s"] + .05) * 100 + .5) // 1 / 100))
    K = []
    for w in R:                                                          # 1 chu nghe 2 lan o cho noi ma moc khong lui ("we we" cung moc): bo ban sau. Noi lap that thi moc noi tiep nhau, khong dinh
        p = K[-1] if K else None
        if p and chuan(w) and chuan(w) == chuan(p) and abs(w["s"] - p["s"]) <= .12 and w["s"] < p["e"] - .02 and p["e"] - p["s"] > .055: continue
        K.append(w)
    return K

def _doc_luu(f):
    """Doc bo nho chu. Tep hong / cut / dang bi thay thi coi nhu chua co (nghe lai), khong chet."""
    try: N = doc(f); return N if isinstance(N, dict) else {}
    except (OSError, ValueError): return {}

def _ghi_luu(f, N):
    """Ghi bo nho chu qua tep tam rieng tung tien trinh roi os.replace: bi giet giua chung khong de lai tep cut, tien trinh dang doc khong gap tep do. Khong ghi duoc thi thoi (chi la bo nho)."""
    t = f"{f}.{os.getpid()}.tam"
    try:
        os.makedirs(os.path.dirname(f) or ".", exist_ok=True)
        with open(t, "w", encoding="utf-8") as g: g.write(json.dumps(N, ensure_ascii=False))
        for k in range(10):
            try: os.replace(t, f); return
            except OSError:                                              # tien trinh khac dang mo tep de doc (Windows khong cho thay): cho chut roi thu lai
                if k == 9: raise
                time.sleep(.1)
    except OSError:
        try: os.remove(t)
        except OSError: pass

def nghe_doan(clip, doan, luu=None):
    """Moc tung chu cho cac khuc [a,b] cua clip (chi nghe dung cho can). Tra ve {"a-b": [chu]}: moi khuc mot danh sach rieng."""
    sys.path.insert(0, HERE); N = {}
    if luu and os.path.exists(luu): N = _doc_luu(luu)
    can = [(a, b) for a, b in doan if f"{a:.2f}-{b:.2f}" not in N]
    kn = None
    if can:
        import msvcrt, time                                              # khoa giua cac tien trinh: moi luc chi 1 Whisper
        kn = open(os.path.join(tempfile.gettempdir(), "dungmau-nghe.lock"), "a+b")
        while True:
            try: kn.seek(0); msvcrt.locking(kn.fileno(), msvcrt.LK_NBLCK, 1); break
            except OSError: time.sleep(.4)
        if luu and os.path.exists(luu): N.update(_doc_luu(luu)); can = [(a, b) for a, b in can if f"{a:.2f}-{b:.2f}" not in N]
    if can:
        from nghe import doc_tieng, nghe_tu, _card, MODEL, SR
        import torch, transformers
        from transformers import WhisperForConditionalGeneration, WhisperProcessor
        transformers.logging.set_verbosity_error(); transformers.logging.disable_progress_bar()
        x = doc_tieng(clip); dev, dt = _card(); pr = WhisperProcessor.from_pretrained(MODEL, local_files_only=True)
        md = WhisperForConditionalGeneration.from_pretrained(MODEL, dtype=dt, local_files_only=True).to(dev).eval()
        p = nghe_tu(pr, md, dev, dt)
        for i, (a, b) in enumerate(can):
            t0 = max(0, a - .3); y = x[int(t0 * SR):int((b + .3) * SR)]; R = []
            if len(y) > SR // 2:
                for s, e, w in p(y, dict(task="transcribe", language="en")):
                    if not (len(R) >= 5 and all(q["w"].lower() == w.lower() for q in R[-5:])): R.append(dict(s=round(t0 + s, 2), e=round(t0 + max(e or s + .3, s + .05), 2), w=w))
            N[f"{a:.2f}-{b:.2f}"] = bo_lui(R)
            if luu: _ghi_luu(luu, N)                                     # luu sau TUNG khuc: bam Dung giua chung van giu cac khuc da nghe
            print(f"NGHE {i + 1}/{len(can)}", flush=True)
        del p, md; torch.cuda.empty_cache() if dev == "cuda" else None
    if kn:
        try: kn.seek(0); msvcrt.locking(kn.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError: pass
        kn.close()
    return {f"{a:.2f}-{b:.2f}": N[f"{a:.2f}-{b:.2f}"] for a, b in doan}      # theo TUNG khuc: gop chung 1 danh sach thi hook (nam trong khuc cat) bi lap chu

def phu_de(S, K, toc, chu, thu):
    """ASS cho 1 part. K: cac khuc [a,b] theo thu tu phat; chu: moc tung chu theo clip goc (list ca clip = chu_file, hoac dict {"a-b": [chu]} cua nghe_doan)."""
    k = S["phude"] or dict(TIT0, co=8.5, y=-.42); t0 = 0.; W_ = []; nhay = False
    for n, (a, b) in enumerate(K):
        nhay = nhay or (n > 0 and a < K[n - 1][1])                        # khuc nay LUI ve truoc so voi khuc vua phat (hook -> than bai): chu dau cua no mo dong moi, khong gop voi duoi hook
        for w in bo_lui(chu.get(f"{a:.2f}-{b:.2f}", []) if isinstance(chu, dict) else chu):      # dict: chi lay chu nghe rieng cua khuc nay; bo_lui: ca bo nho cu con chu lap
            m = (w["s"] + w["e"]) / 2
            if a <= m < b: W_.append([t0 + max(0, w["s"] - a) / toc, t0 + min(b - a, w["e"] - a) / toc, w["w"], nhay]); nhay = False
        t0 += (b - a) / toc
    if not W_: return None
    cum = []; c = []
    for i, w in enumerate(W_):
        if c and (w[3] or w[0] - c[-1][1] > .6 or sum(len(x[2]) + 1 for x in c) + len(w[2]) > 24 or len(c) >= 6 or c[-1][2][-1:] in ".?!"): cum.append(c); c = []
        c.append(w)
    cum.append(c); os.makedirs(os.path.join(thu, "f"), exist_ok=True); ho = "Arial Black"
    fp = k.get("font") or ""
    if os.path.exists(fp): shutil.copy(fp, os.path.join(thu, "f", "pd" + os.path.splitext(fp)[1])); ho = _f(fp, 40).getname()[0]
    px = round(k["co"] * CO); hx = lambda c: "&H00" + c.lstrip("#")[4:6] + c.lstrip("#")[2:4] + c.lstrip("#")[0:2]; vien = max(3, round((k.get("day") or .06) * px * 1.5)); f = _f(fp, 200); asc, desc = f.getmetrics()
    tm = lambda t: f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"; es = lambda s: s.replace("\\", "/").replace("{", "(").replace("}", ")")
    o = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
         f"Style: P,{ho},{round(px * (asc + desc) / 200)},{hx(k['mau'])},&H00FFFFFF,{hx(k.get('vien') or '#000000')},&H80000000,0,0,0,0,100,100,0,0,1,{vien},1,5,90,90,0,1", "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    pos = f"{{\\pos({round(W / 2 + k.get('x', 0) * W / 2)},{round(H / 2 - k['y'] * H / 2)})}}"
    for i, c in enumerate(cum):
        het = min(c[-1][1] + .35, cum[i + 1][0][0] if i + 1 < len(cum) else 9e9, t0); chu_ = [es(w[2]) for w in c]
        if not k.get("sangchu"): o.append(f"Dialogue: 0,{tm(c[0][0])},{tm(het)},P,,0,0,0,,{pos}{' '.join(chu_)}"); continue
        for j, w in enumerate(c):
            s, e = w[0], c[j + 1][0] if j + 1 < len(c) else het
            if e - s > .02: o.append(f"Dialogue: 0,{tm(s)},{tm(e)},P,,0,0,0,,{pos}" + " ".join(f"{{\\c{hx(k['sangchu'])}}}{x}{{\\c{hx(k['mau'])}}}" if q == j else x for q, x in enumerate(chu_)))
    open(os.path.join(thu, "pd.ass"), "w", encoding="utf-8-sig").write("\n".join(o) + "\n"); return "pd.ass"

# ---------------- dung ----------------
def thong_tin(clip):
    j = json.loads(subprocess.run([FP, "-v", "error", "-show_entries", "stream=codec_type,width,height,sample_aspect_ratio:stream_tags=rotate:stream_side_data=rotation:format=duration", "-of", "json", clip], capture_output=True, text=True, encoding="utf-8", creationflags=NW).stdout or "{}")
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v: raise SystemExit("Khong doc duoc clip " + os.path.basename(clip))
    w, h = v["width"], v["height"]                                   # tra co HIEN THI (khung sau khi ffmpeg tu xoay + scale=iw*sar:ih trong lenh()), khong phai co ma hoa
    try:
        g = next((d["rotation"] for d in v.get("side_data_list") or [] if "rotation" in d), (v.get("tags") or {}).get("rotate", 0)); a, b = (float(x) for x in str(v.get("sample_aspect_ratio") or "1:1").split(":"))
        if round(float(g) / 90) % 2: w, h, a, b = h, w, b, a          # clip quay 90/270 do (dien thoai quay doc): doi ngang <-> doc, ti le diem anh dao theo
        if a > 0 and b > 0: w = int(w * (a / b)) or w                 # diem anh khong vuong: ngang that = iw*sar (bo phan le nhu ffmpeg)
    except (TypeError, ValueError): pass
    return w, h, float(j["format"]["duration"]), any(s.get("codec_type") == "audio" for s in j["streams"])
c2 = lambda v: max(2, round(v / 2) * 2)

def lenh(S, clip, tt, K, toc, lat, tit, nhan, thu, ass, giong, ra, cpu=False, anh1=False, lat0=False):
    """Lenh ffmpeg cho 1 part. anh1: chi 1 khung hinh (xem truoc). lat0: lat ngang ca clip (o "Lat ngang" tab Loc); co lat deu thi khoang dau lat truoc, giong du an CapCut."""
    w, h, dur, tieng = tt; A = ["-hide_banner", "-v", "error", "-nostdin", "-y"]; F = []; n = len(K); tieng = tieng and not anh1
    for a, b in K: A += (["-hwaccel", "auto"] if n <= 3 and not cpu else []) + ["-ss", f"{a:.3f}", "-t", f"{max(.1, min(b, dur) - a):.3f}", "-i", clip]
    for i in range(n): F.append(f"[{i}:v:0]setpts=PTS-STARTPTS,scale=iw*sar:ih,setsar=1,fps={FPS * 2 if toc > 1.02 and n == 1 else FPS}[c{i}]" + (f";[{i}:a:0]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo[s{i}]" if tieng else ""))
    nguon = "[c0]" if n == 1 else "[cc]"; am = "[s0]" if n == 1 else "[ss]"
    if n > 1: F.append("".join(f"[c{i}]" + (f"[s{i}]" if tieng else "") for i in range(n)) + f"concat=n={n}:v=1:a={1 if tieng else 0}[cc]" + ("[ss]" if tieng else ""))
    tong = sum(max(.1, min(b, dur) - a) for a, b in K) / toc; V = S["video"]; mo = S["nen"]["kieu"] == "mo"; so = len(V) + (1 if mo else 0)
    F.append(f"{nguon}setpts=PTS/{toc:g},fps={FPS}:start_time=0" + (f",hflip=enable='mod(floor(t/{lat:g}+0.001){'+1' if lat0 else ''},2)'" if lat else (",hflip" if lat0 else "")) + (f",split={so}" if so > 1 else "") + "".join(f"[l{i}]" for i in range(len(V))) + ("[bg0]" if mo else ""))
    if mo: F.append(f"[bg0]scale={W // 20}:{H // 20}:force_original_aspect_ratio=increase:flags=area,crop={W // 20}:{H // 20},gblur=sigma={1 + 2 * S['nen'].get('mo', .5):.1f},scale={W}:{H}:flags=bicubic,setsar=1[m]")
    else: F.append(f"color=0x{S['nen'].get('mau', '#000000').lstrip('#')}:s={W}x{H}:r={FPS}:d={tong + 1:.2f}[m]")
    cur, z, k_in = "[m]", 0, n
    def them(im, ten):
        nonlocal k_in
        im.save(os.path.join(thu, ten)); A.extend(["-i", os.path.join(thu, ten)]); k_in += 1; return k_in - 1
    def noi(loc):
        nonlocal cur, z
        z += 1; F.append(f"{cur}{loc}[m{z}]"); cur = f"[m{z}]"
    for i, a in enumerate(S["anh"]):
        if a["duoi"]: q = them(lop_anh(a), f"anh{i}.png"); noi(f"[{q}:v]overlay=0:0:format=auto")
    for i, v in enumerate(V):
        cw, ch = (v["crop"][2] - v["crop"][0]) * w, (v["crop"][3] - v["crop"][1]) * h; tl = cw / ch
        if v.get("tile"): cw, ch = (ch * v["tile"], ch) if tl > v["tile"] else (cw, cw / v["tile"])
        x0, y0 = v["crop"][0] * w + ((v["crop"][2] - v["crop"][0]) * w - cw) / 2, v["crop"][1] * h + ((v["crop"][3] - v["crop"][1]) * h - ch) / 2; tl = cw / ch
        fw, fh = (W, W / tl) if W / tl <= H else (H * tl, H); tw, th = c2(fw * v["sx"]), c2(fh * v["sy"]); g = v["xoay"] % 360; g = g - 360 if g > 180 else g; ox, oy = v["x"] * W / 2, -v["y"] * H / 2
        loc = f"[l{i}]" + ("" if cw > w - 2 and ch > h - 2 else f"crop={c2(cw)}:{c2(ch)}:{round(x0)}:{round(y0)},")
        if not g:                                                  # khong nghieng: cat san phan ngoai khung cho nhe
            vw, vh = min(tw, W), min(th, H); ax = ""
            if tw > W or th > H:
                kx, ky = vw / tw, vh / th; dx, dy = (1 - kx) / 2 - ox / tw if tw > W else 0, (1 - ky) / 2 - oy / th if th > H else 0; dx, dy = max(0, min(1 - kx, dx)), max(0, min(1 - ky, dy))
                ax = f"crop=iw*{kx:.5f}:ih*{ky:.5f}:iw*{dx:.5f}:ih*{dy:.5f},"; ox, oy = 0 if tw > W else ox, 0 if th > H else oy
            F.append(loc + f"{ax}scale={c2(vw)}:{c2(vh)}:flags=lanczos,setsar=1" + (f",format=yuva420p,colorchannelmixer=aa={v['mo']:g}" if v["mo"] < .99 else "") + f"[v{i}]")
        else: F.append(loc + f"scale={tw}:{th}:flags=bicubic,setsar=1,format=yuva420p" + (f",colorchannelmixer=aa={v['mo']:g}" if v["mo"] < .99 else "") + f",rotate={g:g}*PI/180:ow='rotw({abs(g):g}*PI/180)':oh='roth({abs(g):g}*PI/180)':c=none[v{i}]")
        noi(f"[v{i}]overlay=(W-w)/2+{ox:.0f}:(H-h)/2+{oy:.0f}:shortest={1 if not mo else 0}")
    net = S["net"]; loc = []
    if net: loc.append(f"unsharp=5:5:{.75 * net:.2f}:3:3:{.25 * net:.2f},eq=contrast={1 + .08 * net:.3f}:saturation={1 + .25 * net:.3f}:brightness={.012 * net:.3f}")
    if S["hat"] and not anh1: loc.append("noise=c0s=6:c0f=t")
    if loc: noi(",".join(loc))
    for i, a in enumerate(S["anh"]):
        if a["duoi"]: continue
        q = them(lop_anh(a), f"anh{i}.png")
        if a["tron"]: F.append(f"[{q}:v]format=gbrp[tr{i}]"); noi("format=gbrp[tg%d];[tg%d][tr%d]blend=all_mode=overlay:all_opacity=%.2f,format=yuv420p" % (i, i, i, a["mo"]))
        else: noi(f"[{q}:v]overlay=0:0:format=auto")
    if tieng:
        ph = {"Magnetic": .93, "Deep": .86}.get(S["giong"]) if giong else None
        F.append(f"{am}atempo={toc:g}" + (f",rubberband=pitch={ph}:formant=shifted,bass=g=3:f=120" if ph else "") + (",asplit[am1][am2]" if S["song"] else "[am1]"))
        if S["song"]: sg = S["song"]; sw, sh = c2(350 * sg["co"]), c2(90 * sg["co"]); F.append(f"[am2]showwaves=s={sw}x{sh}:mode=cline:rate={FPS}:colors=white:scale=sqrt:draw=full,format=yuva420p[song]"); noi(f"[song]overlay={W / 2 + sg['x'] * W / 2 - sw / 2:.0f}:{H / 2 - sg['y'] * H / 2 - sh / 2:.0f}:eof_action=pass")
        F.append("[am1]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    if tit or nhan: q = them(lop_chu(S, tit, nhan), "chu.png"); noi(f"[{q}:v]overlay=0:0:format=auto")
    if ass: noi(f"ass={ass}:fontsdir=f")
    F.append(f"{cur}format=yuv420p[o]"); A += ["-filter_complex", ";".join(F), "-map", "[o]"]
    if anh1: return A + ["-frames:v", "1", "-update", "1", ra], tong
    if tieng: A += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    A += (["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"] if cpu else ["-c:v", "h264_nvenc", "-preset", "p4", "-tune", "hq", "-rc", "vbr", "-cq", "23", "-b:v", "0", "-spatial-aq", "1", "-bf", "2"]) + ["-maxrate", "12M", "-bufsize", "24M", "-r", str(FPS), "-g", str(FPS * 2), "-t", f"{tong:.3f}", "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", "-f", "mp4", ra]
    return A, tong

def sach(s): s = re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s)).strip(" ."); return s[:90].strip(" .") or "clip"
def ten_clip(clip): return re.sub(r"\s*\[[A-Za-z0-9_-]{8,}\]$", "", os.path.splitext(os.path.basename(clip))[0])
def tit_clip(s): return re.sub(r"\s+", " ", re.sub(r"#\S+|[^\w\s.,'!?&£$%:()-]|_", " ", s)).strip(" .,-:")

def khung(mau, clip, t, ra, tit="", nhan="Part 1"):
    S = lay_mau(mau); tt = thong_tin(clip); thu = tempfile.mkdtemp(prefix="dungmau-"); t = max(0, min(float(t), tt[2] - .6)); tit = "" if tit == "-" else tit; nhan = "" if nhan == "-" else nhan   # "-" = de trong
    if not tit: tit = S["tit"]["chu"] if S["tit"] and S.get("tit_co_dinh") else tit_clip(ten_clip(clip))
    try:
        A, _ = lenh(S, clip, tt, [[t, t + .5]], 1, 0, tit, nhan, thu, None, False, os.path.abspath(ra), anh1=True); r = subprocess.run([FF] + A, cwd=thu, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NW)
        if r.returncode: raise SystemExit(r.stderr[-400:])
        print("KHUNG " + ra, flush=True)
    finally: shutil.rmtree(thu, ignore_errors=True)

_moc = {}
def nan_moc(clip, t, dur, r=3.0):
    """Moc cat t -> cho lang nhat trong +-r giay. Cung t luon ra cung ket qua, nen cuoi part nay van khop dau part sau."""
    if t < 1 or t > dur - 1: return t
    k = round(t, 2)
    if k not in _moc:
        import numpy as np
        a = max(0, t - r); raw = subprocess.run([FF, "-v", "error", "-ss", f"{a:.3f}", "-t", f"{2 * r:.3f}", "-i", clip, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True, creationflags=NW).stdout
        x = np.frombuffer(raw[:len(raw) // 2 * 2], np.int16).astype(np.float32); n = len(x) // 400; _moc[k] = t
        if n >= 20:
            e = np.sqrt((x[:n * 400].reshape(n, 400) ** 2).mean(1) + 1); e = np.convolve(e, np.ones(7) / 7, "same"); tg = a + (np.arange(n) + .5) * .05
            d = e / (np.median(e) + 1) + .12 * np.abs(tg - t) / r; d[:3] = 9; d[-3:] = 9; _moc[k] = round(float(tg[int(d.argmin())]), 2)
    return _moc[k]
khoa = threading.Lock()
def noi_ra(*a):
    with khoa: print(*a, flush=True)
def mp4(f):
    J = doc(f); S = lay_mau({"new": "New audit", "mojca": "Mojca"}.get(J.get("mau"), J.get("mau"))); clip = J["clip"]; tt = thong_tin(clip); ten = sach(J.get("ten") or ten_clip(clip)); toc = float(J.get("toc") or S["toc"] or 1)
    lat = J.get("lat_giay", J.get("lat_moi")); lat = float(S["lat"] if lat is None else lat); lat0 = bool(J.get("lat")); D = J.get("ra") or os.getcwd()      # lat_moi/deep: ten cu trong tep chon cua tab Loc
    P = J["part"]; giong = J.get("giong", J.get("deep", True))
    if J.get("nan"):                                                          # cat deu: doi moc dau/cuoi toi cho lang gan nhat, khong cat dut giua cau
        for p in P: p["cuts"] = [list(c) for c in p["cuts"]]; p["cuts"][0][0] = nan_moc(clip, p["cuts"][0][0], tt[2]); p["cuts"][-1][1] = nan_moc(clip, p["cuts"][-1][1], tt[2])
    KK = [([[p["hook"]["a"], p["hook"]["b"]]] if p.get("hook") else []) + p["cuts"] for p in P]; chu = None
    pd = J.get("phude", True); pd = bool(S["phude"]) if pd == "mau" else pd      # "mau": chi lam phu de khi mau co lop phu de
    if pd and tt[3]:
        if J.get("chu_file") and os.path.exists(J["chu_file"]): chu = doc(J["chu_file"])
        else:
            noi_ra("BUOC Nghe từng chữ để làm phụ đề…"); luu = J.get("chu_luu"); chu = nghe_doan(clip, [tuple(c) for c in dict.fromkeys(tuple(x) for K in KK for x in K)], luu)
    noi_ra(f"BUOC Dựng {len(P)} part theo mẫu “{S['ten']}”…"); hong = 0
    def mot(i):
        p = P[i]; K = KK[i]; thu = tempfile.mkdtemp(prefix="dungmau-"); ra = p.get("ra") or os.path.join(D, f"{ten} - Part {i + 1:02d}.mp4"); os.makedirs(os.path.dirname(ra), exist_ok=True); n = 2
        while os.path.exists(ra): ra = re.sub(r"( \(\d+\))?\.mp4$", f" ({n}).mp4", ra); n += 1
        tit = (p.get("tit") or "").strip()
        if not tit or p.get("tit_tu_dong"): tit = S["tit"]["chu"] if S["tit"] and S.get("tit_co_dinh") else tit or tit_clip(ten)
        try:
            ass = phu_de(S, K, toc, chu, thu) if chu else None; loi = ""
            nhan = p.get("nhan") or (f"Part {p['so']}" if p.get("so") and S["part"] else "")
            for cpu in ((True,) if J.get("cpu") else (False, True)):
                A, tong = lenh(S, clip, tt, K, toc, lat, tit, nhan, thu, ass, giong, ra + ".tam", cpu, lat0=lat0); q = subprocess.Popen([FF] + A, cwd=thu, stdout=subprocess.PIPE, stderr=open(os.path.join(thu, "loi.txt"), "wb"), creationflags=NW); pt = -1
                for d in q.stdout:
                    m = re.match(rb"out_time_us=(\d+)", d)
                    if m and (x := min(99, int(int(m[1]) / 1e4 / tong))) > pt: pt = x; noi_ra("PT", i + 1, pt)
                if q.wait() == 0 and os.path.getsize(ra + ".tam") > 10000: os.replace(ra + ".tam", ra); noi_ra("PT", i + 1, 100); noi_ra(f"MP4 {ra}|{tong:.1f}"); return 0
                loi = open(os.path.join(thu, "loi.txt"), encoding="utf-8", errors="replace").read()[-300:].replace("\n", " ")
            noi_ra(f"LOI part {i + 1}: {loi}"); return 1
        except Exception as e: noi_ra(f"LOI part {i + 1}: {type(e).__name__} {e}"); return 1
        finally:
            shutil.rmtree(thu, ignore_errors=True)
            if os.path.exists(ra + ".tam"): os.remove(ra + ".tam")
    with cf.ThreadPoolExecutor(int(J.get("luong") or 3)) as X: hong = sum(X.map(mot, range(len(P))))
    noi_ra(f"XONG {len(P) - hong}/{len(P)}"); return hong

def nghe_truoc(f):
    J = doc(f); S = lay_mau({"new": "New audit", "mojca": "Mojca"}.get(J.get("mau"), J.get("mau"))); clip = J["clip"]; tt = thong_tin(clip)
    pd = J.get("phude", True); pd = bool(S["phude"]) if pd == "mau" else pd
    if not (pd and tt[3]): print("NGHE 0/0", flush=True); return
    m = (lambda t: nan_moc(clip, t, tt[2])) if J.get("nan") else (lambda t: t)
    nghe_doan(clip, [(m(a), m(b)) for a, b in J["doan"]], J["chu_luu"]); print("XONG", flush=True)

if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a[0] == "danhsach": danhsach()
        elif a[0] == "khung": khung(*a[1:])
        elif a[0] == "mau": print(json.dumps(lay_mau(a[1]), ensure_ascii=False, indent=1))
        elif a[0] == "mp4": sys.exit(1 if mp4(a[1]) else 0)
        elif a[0] == "nghe": nghe_truoc(a[1])
        else: raise SystemExit("Lenh la: " + a[0])
    except SystemExit as e:
        if isinstance(e.code, str): print("LOI " + e.code, flush=True); sys.exit(1)
        raise
    except Exception as e: print(f"LOI {type(e).__name__}: {' '.join(str(e).split())[:300]}", flush=True); sys.exit(1)
