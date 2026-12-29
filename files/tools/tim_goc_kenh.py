# Tim video GOC cho CA KENH TikTok (hoac vai link clip): gom Part cung vu, vu de truoc -> lo ra kenh nguon -> tim vu kho thang trong kenh nguon.
# python -u -I -B -X utf8 tim_goc_kenh.py --ra <thu muc> (--kenh <link kenh> --so 20 | --links <tep, moi dong 1 link>) [--goi-y "..."] [--vu <khoa>]
# --vu: do tiep dung 1 vu cua lan truoc (can --kenh hoac --links nhu lan truoc de biet thu muc). So loi, phu de, gioi han YouTube: dung chung tim_goc.py.
# NHE TAY VOI YOUTUBE: 1 luot toi da 80 video + 24 cau tim (cau tim cung tinh vao so tay gio), van chiu 150 luot/gio va khoa 30 phut cua tim_goc.py. Het luot thi noi ro, bam lai la lam tiep.
# In "BUOC ...", "PT n", "CAPNHAT <thu muc>" (du-lieu.json vua doi), cuoi cung "XONG <thu muc>" hoac "LOI ...".
import collections, concurrent.futures as cf, hashlib, json, math, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tim_goc as T
MOI_LUOT, MOI_LUOT_TIM, DOT = 80, 24, 12
GOC_PT, GOC_BUOC = T.pt, T.buoc; T.pt = T.buoc = lambda x: None                       # tien do cua tung clip le: khong in ra
RE_PART = re.compile(r"[\(\[]?\s*\b(?:part|pt|p)\.?\s*#?\s*(\d{1,2})(?:\s*(?:/|of)\s*\d{1,2})?\b\s*[\)\]]?", re.I)
# ten co quan tren TikTok hay khac ten trong tieu de YouTube
CUNG = {"labor": "edd unemployment employment workforce osha", "unemployment": "edd labor workforce", "workers": "compensation comp", "comp": "compensation workers", "post": "usps postal", "postal": "usps post", "social": "ssa security welfare", "probation": "parole corrections", "library": "librarian", "dmv": "bmv mva", "hall": "city", "immigration": "ice uscis"}

VIET_TAT = dict(zip(T.BANG, "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV OH OK OR PA TN TX UT VT VA WA WI WY NH NJ NM NY NC ND RI SC SD WV".split()))

def buoc(s): GOC_BUOC(s)
def doi_ten(a, b):
    """os.replace, cho toi 5 giay neu giao dien dang doc tep do (Windows bao Access is denied)"""
    for i in range(50):
        try: return os.replace(a, b)
        except PermissionError:
            if i == 49: raise
            time.sleep(.1)
def sach(t): return " ".join(re.sub(r"[\"“”＂|]|\.\.\.$|…$", " ", re.sub(r"[#@]\S*", " ", t)).split())
def so_part(t): m = RE_PART.search(re.sub(r"#\S+", " ", t)); return int(m.group(1)) if m else 0
def ten_vu(t): return " ".join(RE_PART.sub(" ", sach(t)).split()).strip(" -–—:|.,")
def link_kenh(s):
    m = re.search(r"tiktok\.com/@([\w.-]+)", s, re.I) or re.match(r"@([\w.-]+)$", s.strip()); return "https://www.tiktok.com/@" + m.group(1) if m else ""

F = T.SEP.join(["%(id)s", "%(uploader)s", "%(duration)s", "%(view_count)s", "%(webpage_url,url)s", "%(description,title).300j"])
def doc_clip(o):
    R = []
    for d in o.splitlines():
        p = d.split(T.SEP)
        if len(p) < 6 or not p[0] or p[0] == "NA": continue
        try: t = json.loads(p[5])
        except ValueError: t = p[5].strip('"')
        R.append(dict(id=p[0], kenh=p[1] if p[1] != "NA" else "", dai=T.so(p[2]) or 0, view=T.so(p[3]), link=p[4], mo=" ".join(str(t).split())))
    return R
def lay_ds(url, n):
    """n clip moi nhat. Ma TikTok tang theo gio dang: xep theo ma de clip ghim cu khong chen vao."""
    L = doc_clip(T.yt(["--flat-playlist", "--playlist-end", str(n + 4), "--print", F, url], 150, canh=False)); L = list({c["id"]: c for c in L}.values())
    return sorted(L, key=lambda c: -int(c["id"]) if c["id"].isdigit() else 0)[:n]

def gom(L):
    """Gom Part cua cung 1 vu: cung tieu de sau khi bo so Part (tieu de bi cat ngan thi so phan dau). Khong ai ghi Part thi khong gom."""
    N = []
    for c in L:
        c["part"] = so_part(c["mo"]); t = ten_vu(c["mo"]); w = re.findall(r"\w+", t.lower()); g = None
        if len(w) >= 3:
            for x in N:
                a, b = x["_w"], w; k = min(len(a), len(b))
                if k >= 3 and (c["part"] or any(y["part"] for y in x["parts"])) and (a[:k] == b[:k] or len(set(a) & set(b)) >= .85 * len(set(a) | set(b))): g = x; break
        if not g: g = dict(ten=t or "Clip " + c["id"], _w=w, parts=[]); N.append(g)
        if len(w) > len(g["_w"]): g["ten"], g["_w"] = t, w
        g["parts"].append(c)
    for g in N:
        g["parts"].sort(key=lambda c: (c["part"] or 99, int(c["id"]) if c["id"].isdigit() else 0)); w = g.pop("_w")
        g["khoa"] = hashlib.md5((" ".join(w[:12]) if len(w) >= 3 and any(c["part"] for c in g["parts"]) else g["parts"][0]["id"]).encode()).hexdigest()[:8]; g["trang"] = "cho"; g["ghi"] = ""; g["ket_qua"] = []
    return N

class Lam:
    def __init__(s, ra, D, kenh, goi, J):
        s.ra, s.D, s.kenh, s.goi, s.J = ra, D, kenh, goi, J; s.KHO = os.path.join(ra, "kho-phu-de"); s.CHU = os.path.join(ra, "chu-kenh"); s.TAM = os.path.join(D, "tam"); s.PD = os.path.join(D, "phu-de")
        for d in (s.TAM, s.PD): shutil.rmtree(d, ignore_errors=True)
        for d in (s.KHO, s.CHU, s.TAM, s.PD): os.makedirs(d, exist_ok=True)
        s.n_gio, s.cach = T.so_tay(ra); s.hoi = s.cau = 0; s.het_luot = False; s.kho_ds = {}; s.phieu = collections.defaultdict(set); s.chu = {}; s.moi = []
        s.nguon = [dict(kenh=x["kenh"], url=x["url"], clip=set(x["clip"])) for x in T.nguon_doc(ra, kenh)]
    # ---- ghi ket qua ra tep cho giao dien doc
    def ghi(s):
        J = dict(s.J, luc=time.strftime("%Y-%m-%d %H:%M"), nguon=[dict(kenh=x["kenh"], url=x["url"], vu=s.dem_vu(x), nho=len(x["clip"])) for x in s.nguon if s.dem_vu(x) or x["clip"]], da_hoi=s.hoi)
        J["nguon"].sort(key=lambda x: -x["vu"]); J["vu"] = [{k: ([{a: b for a, b in c.items() if not a.startswith("_")} for c in x] if k == "parts" else x) for k, x in v.items() if not k.startswith("_")} for v in s.J["vu"]]
        f = os.path.join(s.D, "du-lieu.json"); json.dump(J, open(f + ".tam", "w", encoding="utf-8"), ensure_ascii=False, indent=1); doi_ten(f + ".tam", f); print("CAPNHAT " + s.D, flush=True)
    def dem_vu(s, n): return sum(1 for v in s.J["vu"] if v["trang"] == "trung" and v["ket_qua"] and v["ket_qua"][0]["kenh_url"] == n["url"])
    # ---- han muc YouTube
    def con(s): return 0 if T.CHAN.is_set() or s.cach <= T.NGHI else max(0, min(MOI_LUOT - s.hoi, T.MOI_GIO - s.n_gio - s.hoi))
    def duoc_tim(s, n): return 0 if s.con() <= 0 else max(0, min(n, MOI_LUOT_TIM - s.cau))
    # ---- clip
    def nghe(s, c):
        """-> (W, C, dai) hoac None. Loi clip nho theo ma clip, lan sau khong tai lai."""
        if c["id"] in s.chu: return s.chu[c["id"]]
        f = os.path.join(s.CHU, re.sub(r"[^\w-]", "", c["id"]) + ".json"); kq = None
        try: j = json.load(open(f, encoding="utf-8")); kq = ([tuple(x) for x in j["w"]], j["dai"])
        except (OSError, ValueError, KeyError):
            try:
                t = s.tep(c); d = T.do_dai(t); W = T.nghe(t, s.TAM); kq = (W, d)
                json.dump(dict(dai=d, w=W), open(f + ".tam", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.replace(f + ".tam", f)
            except SystemExit as e: c["loi"] = str(e.code)
        s.chu[c["id"]] = (kq[0], [(a, T.chuan(w)) for a, w in kq[0]], kq[1]) if kq else None
        if kq: c["dai"] = round(kq[1])
        return s.chu[c["id"]]
    def da_nghe(s, c): return c["id"] in s.chu or os.path.exists(os.path.join(s.CHU, re.sub(r"[^\w-]", "", c["id"]) + ".json"))
    def tai_truoc(s, c):
        try: s.tep(c)
        except (SystemExit, Exception): pass                                      # nghe() se tai lai va ghi ro loi
    def tep(s, c):
        if not (c.get("_tep") and os.path.exists(c["_tep"])): c["_tep"] = T.lay_clip(c["link"], s.TAM)[0]
        return c["_tep"]
    def nghe_vu(s, v, n):
        """Nghe n Part dai nhat (nhieu loi, de lo dia danh). -> cac clip nghe duoc, it nhat 25 chu"""
        R = []
        for c in sorted(v["parts"], key=lambda c: -min(c["dai"] or 0, 600)):
            x = s.nghe(c)
            if x and len(x[1]) >= 25: R.append(c)
            if len(R) >= n: break
        return R
    # ---- so
    def nhan(s, v, c, r):
        """r: video co % khop voi clip c. Giu ban tot nhat cua vu."""
        for x in r:
            if x["khop"] >= T.CO_THE and (x["id"] not in v["_r"] or x["khop"] > v["_r"][x["id"]][0]["khop"]): v["_r"][x["id"]] = (x, c)
        return max((x["khop"] for x, _ in v["_r"].values()), default=0) >= T.CHAC
    def so_may(s, v, L):
        for c in L:
            _, C, d = s.chu[c["id"]]
            if s.nhan(v, c, T.so_kho(s.KHO, C, d, c["id"])): return True
        return False
    def so_mang(s, v, L, X, toi):
        """Lay phu de cac video X (toi da `toi`) roi so voi moi clip da nghe cua vu"""
        co = {x[:-5] for x in os.listdir(s.KHO)}; X = [x for x in X if x["id"] not in co and x["id"] not in v["_xem"]][:min(toi, s.con())]
        for i in range(0, len(X), DOT):
            k = X[i:i + DOT]; _, C, d = s.chu[L[0]["id"]]; v["_xem"] |= {x["id"] for x in k}
            r = T.so_loi(k, C, d, s.PD, s.KHO); n = sum(x.get("hoi", 0) for x in k); s.hoi += n; T.so_tay(s.ra, them=n); v["so_video"] = v.get("so_video", 0) + n
            for x in os.listdir(s.PD):
                try: os.remove(os.path.join(s.PD, x))
                except OSError: pass
            if s.nhan(v, L[0], r): return True
            trung = False
            for u in s.J["vu"]:                                                   # Part khac cua vu nay + cac vu con thieu: phu de vua lay da nam tren may, so khong ton luot
                if u is not v and (u["trang"] in ("trung", "loi") or not u.get("_L")): continue
                for c in (L[1:] if u is v else u["_L"]):
                    _, C2, d2 = s.chu[c["id"]]; y = [y for y in (s.so_id(x["id"], C2, d2) for x in r) if y]
                    if y and s.nhan(u, c, y):
                        if u is v: trung = True
                        else: s.chot(u, True); s.moi.append(u)
                        break
            if trung: return True
            if s.con() <= 0: break
        return False
    def so_id(s, vid, C, d):
        try: j = json.load(open(os.path.join(s.KHO, vid + ".json"), encoding="utf-8"))
        except (OSError, ValueError): return None
        V = j.pop("w"); return T.cham(dict(j, diem=0., mo=j.get("mo") or ""), C, V, d)
    # ---- ung vien
    def tu_khoa(s, v, L):
        W = [w for c in L for w in s.chu[c["id"]][0]]; Q, dd, bang, _ = T.cau_tim(W, v["ten"], s.goi if not s.url_goi() else ""); ti = T.tach(v["ten"]); ti |= {y for x in ti for y in CUNG.get(x, "").split()}
        dem = collections.Counter(T.chuan(w) for _, w in W); hay = T.tach(" ".join(w for w, _ in collections.Counter({w: n for w, n in dem.items() if len(w) > 2 and w not in T.THUONG and w not in T.NGAN}).most_common(120)))
        rieng = {T.chuan(b[1]) for a, b in zip(W, W[1:]) if b[1][:1].isupper() and not re.search(r"[.?!]$", a[1])}; rieng = {re.sub(r"'s$", "", w) for w in rieng if len(re.sub(r"'s$", "", w)) > 2 and w not in T.THUONG and w not in T.NGAN and w not in T.KHONG and w not in T.TEN}
        v["nghe_ra"] = dd + bang; return Q, dd + bang, ti, hay, rieng
    def cham_diem(s, X, tk, dai):
        """Xep video theo tieu de: chu hiem trong danh sach nang ky hon chu video nao cung co"""
        _, noi, ti, hay, rieng = tk; X = [x for x in X if x["dai"] and x["dai"] >= min(dai * .6, 90)]; W = [T.tach(x["tieu_de"]) for x in X]; df = collections.Counter(w for y in W for w in y); n = len(X) + 1
        idf = lambda w: math.log(n / df[w]) if df[w] else 0; N = []
        for p in noi:                                                             # dia danh: ten day du hoac ", ID" trong tieu de. Kenh toan quay 1 bang thi bang do khong con la dau hieu
            t = VIET_TAT.get(p); k = [bool(re.search(r"\b" + re.escape(p) + r"\b", x["tieu_de"] + " " + x["mo"], re.I) or t and re.search(r",\s*" + t + r"\b", x["tieu_de"])) for x in X]; g = min(4, 1.3 * math.log(n / max(1, sum(k)))); N.append([g if a else 0 for a in k])
        D = [(2 * sum(idf(w) for w in y & ti) + 1.5 * sum(idf(w) for w in (y & rieng) - ti) + .6 * sum(idf(w) for w in (y & hay) - ti - rieng) + sum(a[i] for a in N) + .3 * x["diem"], x) for i, (x, y) in enumerate(zip(X, W))]
        return [x for _, x in sorted(D, key=lambda a: -a[0])]
    def url_goi(s): m = re.search(r"https?://\S*youtube\.com/(?:@[\w.%-]+|channel/[\w-]+|c/[^\s/]+|user/[^\s/]+)", s.goi or ""); return m.group(0) if m else ""
    def ds(s, n):
        if n["url"] not in s.kho_ds:
            if s.con() <= 0: return []
            buoc("Lấy danh sách video của kênh nguồn %s…" % (n["kenh"] or n["url"])); s.kho_ds[n["url"]] = T.ds_kenh(n["url"], n["kenh"])
        return list(s.kho_ds[n["url"]].values())
    def ung_nguon(s, doan):
        """Kenh nguon dang biet; doan=True: them 1 kenh chua trung nhung hay hien ra o nhieu vu khac nhau khi tim"""
        g = s.url_goi(); R = ([dict(kenh="", url=g)] if g else []) + sorted(s.nguon, key=lambda x: (-s.dem_vu(x), -len(x["clip"])))[:2]
        if doan:
            co = {x["url"] for x in R}; P = sorted(((len(k), u, t) for (u, t), k in s.phieu.items() if u and u not in co and len(k) >= 2), reverse=True)[:1]; R += [dict(kenh=t, url=u) for _, u, t in P]
        return R
    def tim(s, v, Q):
        Q = Q[:s.duoc_tim(len(Q))]
        if not Q: return []
        s.cau += len(Q); s.n_gio += len(Q); T.so_tay(s.ra, them=len(Q)); U = T.tim(Q); U = {k: x for k, x in U.items() if k not in {c["id"] for c in v["parts"]}}
        for x in U.values(): s.phieu[(x["kenh_url"], x["kenh"])].add(v["khoa"])
        return list(U.values())
    # ---- 1 vu
    def mo_vu(s, v, n):
        """Nghe n Part, so voi phu de co san tren may. -> True neu trung ngay"""
        v.setdefault("_r", {}); v.setdefault("_xem", set()); L = v["_L"] = s.nghe_vu(v, n)
        if not L: v["trang"] = "loi" if all(c.get("loi") for c in v["parts"]) else "chua"; v["ghi"] = next((c["loi"] for c in v["parts"] if c.get("loi")), "Clip gần như không có lời nói nên không so được."); return False
        v["_tk"] = s.tu_khoa(v, L); v["_dai"] = s.chu[L[0]["id"]][2]; ok = s.so_may(v, L); s.chot(v, ok); return ok
    def quet_nguon(s, v, toi, doan=False):
        """Toi da `toi` video hop tieu de nhat trong kenh nguon"""
        for n in s.ung_nguon(doan):
            k = v.get("so_video", 0)
            if s.so_mang(v, v["_L"], s.cham_diem(s.ds(n), v["_tk"], v["_dai"]), toi): return True
            toi -= v.get("so_video", 0) - k
            if toi <= 0: break
        return False
    def tim_chu(s, v, toi, tu=0, den=4):
        """Tim YouTube bang chu: cau thu tu..den, so toi da `toi` video"""
        v["_tim"] = den; return s.so_mang(v, v["_L"], s.cham_diem(s.tim(v, v["_tk"][0][tu:den]), v["_tk"], v["_dai"]), toi)
    def chot(s, v, ok):
        R = sorted(v["_r"].values(), key=lambda a: -a[0]["khop"]); chac = [a for a in R if a[0]["khop"] >= T.CHAC]
        if not chac:
            v["trang"] = "cothe" if R else "chua"; v["ket_qua"] = [s.gon(*a, "Có thể, chưa chắc") for a in R[:3]]; v["ghi"] = s.vi_sao(v); return
        g = min(chac, key=lambda a: (a[0].get("ngay") or "9", -(a[0]["dai"] or 0))); chac = [g] + [a for a in chac if a is not g]; v["trang"] = "trung"; v["ghi"] = ""; v["_g"] = g
        v["ket_qua"] = [s.gon(*a, "BẢN GỐC" if a is g else "Bản đăng lại / cắt lại") for a in chac[:4]]
        T.nguon_ghi(s.ra, s.kenh, g[0], v["khoa"]); u = g[0]["kenh_url"]
        if u and not any(x["url"] == u for x in s.nguon): s.nguon.append(dict(kenh=g[0]["kenh"], url=u, clip={v["khoa"]}))
    def vi_sao(s, v):
        n = v.get("so_video", 0); t = "Đã so %d video YouTube mới, chưa thấy." % n if n else "Đã so với phụ đề có sẵn trên máy, chưa thấy."
        if T.CHAN.is_set() or s.cach <= T.NGHI: return t + " YouTube đang tạm chặn, để yên khoảng 1 tiếng rồi dò tiếp."
        if s.con() <= 0: return t + " Hết lượt hỏi YouTube, nghỉ một lúc rồi dò tiếp."
        return t
    @staticmethod
    def gon(x, c, loai): return dict({k: x.get(k) for k in ("id", "tieu_de", "kenh", "kenh_url", "view", "dai", "ngay", "anh", "moc_anh", "hinh")}, loai=loai, clip=c["id"], khop=round(100 * x["khop"]), tu=int(x["tu"]), den=int(min(x["den"], x["dai"] or x["den"])), link="https://www.youtube.com/watch?v=" + x["id"])
    def hinh(s, v, cu):
        """So 3 cap khung cho ban goc cua vu"""
        x, c = v["_g"]; d = os.path.join(s.D, v["khoa"]); os.makedirs(d, exist_ok=True); k = next((dict(y, anh=os.path.basename(y.get("anh") or "")) for y in (cu or {}).get("ket_qua", []) if y["id"] == x["id"]), None); l = None
        try:
            co = k and k["anh"] and k.get("hinh") and abs(k["tu"] - x["tu"]) < 3 and os.path.exists(os.path.join(d, k["anh"])); l = T.so_hinh("" if co else s.tep(c), x, s.chu[c["id"]][2], d, k)
        except (SystemExit, Exception) as e: print("  so hinh loi:", v["khoa"], type(e).__name__, e, flush=True)
        y = v["ket_qua"][0]; y["anh"] = v["khoa"] + "/" + x["anh"] if x.get("anh") else None; y["hinh"] = x.get("hinh"); y["moc_anh"] = x.get("moc_anh"); v["lat"] = l
    def don(s, v):
        for c in v["parts"]:
            if c.get("_tep") and os.path.dirname(os.path.abspath(c["_tep"])) == os.path.abspath(s.TAM):
                try: os.remove(c.pop("_tep"))
                except OSError: pass
    def dinh_vi(s, v):
        """Tung Part nam o phut nao cua video goc"""
        g = v["_g"][0]["id"]
        for c in v["parts"]:
            x = s.nghe(c); y = s.so_id(g, x[1], x[2]) if x else None
            if y and y["khop"] >= T.CHAC: c["tu"], c["den"], c["khop"] = int(y["tu"]), int(min(y["den"], v["_g"][0]["dai"] or y["den"])), round(100 * y["khop"])
            elif x: c["khop"] = round(100 * y["khop"]) if y else 0
            s.don(v)
        P = [c for c in v["parts"] if c.get("tu") is not None] or [v["ket_qua"][0]]; v["tu"], v["den"] = min(c["tu"] for c in P), max(c["den"] for c in P)

def main():
    A = sys.argv[1:]; O = {}
    while A: a = A.pop(0); O[a.lstrip("-")] = A.pop(0) if A else ""
    ra, goi, vu1 = O.get("ra"), O.get("goi-y", ""), O.get("vu", "")
    if not ra: sys.exit("Thiếu thư mục ra")
    t0 = time.time(); os.makedirs(ra, exist_ok=True); GOC_PT(1); hut = 0
    if O.get("links"):
        lk = list(dict.fromkeys(re.findall(r"https?://\S+", open(O["links"], encoding="utf-8-sig").read())))[:30]
        if not lk: sys.exit("Ô Clip cụ thể chưa có link nào")
        D = os.path.join(ra, "clip-" + hashlib.md5("\n".join(sorted(lk)).encode()).hexdigest()[:10])
    else:
        url = link_kenh(O.get("kenh", ""))
        if not url: sys.exit("Link này không phải kênh TikTok (cần dạng tiktok.com/@tenkenh)")
        D = os.path.join(ra, "kenh-" + url.split("@")[1].lower())
    os.makedirs(D, exist_ok=True)
    if O.get("links"): open(os.path.join(D, "links.txt"), "w", encoding="utf-8").write("\n".join(lk))      # de bam "Do tiep vu nay" ve sau
    try: CU = json.load(open(os.path.join(D, "du-lieu.json"), encoding="utf-8"))
    except (OSError, ValueError): CU = {}
    if vu1:
        if not any(v["khoa"] == vu1 for v in CU.get("vu", [])): sys.exit("Không thấy vụ này trong kết quả cũ, bấm TÌM VIDEO GỐC để chạy lại")
        J = {k: CU[k] for k in ("kieu", "kenh", "so_clip", "hut", "nguon_vao") if k in CU}; J["vu"] = CU["vu"]; ten = CU["kenh"]
    else:
        buoc("Đọc danh sách clip trên TikTok…")
        L = doc_clip(T.yt(["--skip-download", "--no-playlist", "--print", F, *lk], 200, canh=False)) if O.get("links") else lay_ds(url, max(1, min(60, int(O.get("so") or 20))))
        L = list({c["id"]: c for c in L}.values())
        if not L: sys.exit("TikTok không trả về clip nào (link sai, kênh riêng tư hoặc mạng bị TikTok chặn)")
        hut = max(0, len(lk) - len(L)) if O.get("links") else 0; ten = collections.Counter(c["kenh"] for c in L).most_common(1)[0][0] or "?"
        for c in L:
            if c["kenh"] and "tiktok" in c["link"] and "/@" not in c["link"]: c["link"] = "https://www.tiktok.com/@%s/video/%s" % (c["kenh"], c["id"])
        J = dict(kieu="goc-kenh", kenh=ten, so_clip=len(L), hut=hut, vu=gom(L))
    s = Lam(ra, D, ten, goi, J); cu = {v["khoa"]: v for v in CU.get("vu", [])}; V = [v for v in J["vu"] if v["khoa"] == vu1] if vu1 else J["vu"]; n = len(V); s.ghi(); GOC_PT(4)
    def xong_vu(v, ok):
        """Chot 1 vu + cac vu khac vua trung nho video lay ve; so hinh; bao giao dien"""
        if v.get("_L"): s.chot(v, ok)
        for u in [v] + s.moi:
            if u["trang"] == "trung" and not u.get("_hinh"): u["_hinh"] = 1; s.hinh(u, cu.get(u["khoa"]))
        s.moi.clear(); s.ghi()
        if T.CHAN.is_set() and s.cach > T.NGHI: T.so_tay(ra, chan=True); s.cach = 0
    def lam(v, loi, viec):
        if v["trang"] == "trung" or not v.get("_L"): return
        buoc(loi + v["ten"][:60]); v["trang"] = "dang"; s.ghi(); xong_vu(v, viec(v))
    thieu = lambda: [v for v in V if v["trang"] != "trung" and v.get("_L")]
    g = [x.strip() for x in re.split(r"[,;\n]", goi) if len(re.sub(r"[\W_]", "", x)) >= 4]
    if g and not s.url_goi() and s.duoc_tim(1):                                 # goi y la ten kenh YouTube: tim ra kenh do roi quet thang
        s.cau += 1; lien = lambda x: re.sub(r"[\W_]", "", x.lower()); x = next((x for x in T.tim([g[0]]).values() if x["kenh_url"] and lien(x["kenh"]) == lien(g[0])), None)
        if x and not any(y["url"] == x["kenh_url"] for y in s.nguon): s.nguon.insert(0, dict(kenh=x["kenh"], url=x["kenh_url"], clip=set()))
    try:
        # 1. nghe loi moi vu (tai 3 clip cung luc, nghe lan luot), so ngay voi kho tren may
        ex = cf.ThreadPoolExecutor(3); cho = {}
        for v in V:
            for c in sorted(v["parts"], key=lambda c: -min(c["dai"] or 0, 600))[:3 if vu1 else 1]:
                if not s.da_nghe(c): cho[c["id"]] = ex.submit(s.tai_truoc, c)
        for i, v in enumerate(V):
            buoc("Nghe lời vụ %d trên %d: %s" % (i + 1, n, v["ten"][:60])); v["trang"] = "dang"; s.ghi()
            for c in v["parts"]:
                if c["id"] in cho: cho[c["id"]].result()
            xong_vu(v, s.mo_vu(v, 3 if vu1 else 1)); GOC_PT(4 + int(31 * (i + 1) / n))
        ex.shutdown()
        if vu1:
            v = V[0]; lam(v, "Dò kỹ trong kênh nguồn: ", lambda v: s.quet_nguon(v, 36, True)); GOC_PT(60)
            da = v.get("so_video", 0); lam(v, "Dò kỹ bằng cách tìm chữ: ", lambda v: s.tim_chu(v, max(12, T.MOI_LAN + T.THEM_BAN - da), 0, 14)); GOC_PT(85)
        else:
            # 2. chua biet kenh nguon: tim bang chu, vu nghe ra dia danh lam truoc. Trung 1 vu la lo kenh nguon thi dung ngay; 4 vu lien khong trung thi thoi, khong dot het luot
            de = sorted(thieu(), key=lambda v: (-min(3, len(v["_tk"][1])), -len(v["_tk"][4]), -len(T.tach(v["ten"]))))
            for i, v in enumerate(de[:4]):
                if s.url_goi() or s.nguon: break
                lam(v, "Tìm kênh nguồn, thử vụ %d: " % (i + 1), lambda v: s.tim_chu(v, 14)); GOC_PT(38 + 4 * i)
            # 3. quet kenh nguon: moi vong 12 video/vu, video lay ve so voi moi vu con thieu
            for vong in range(4):
                if vong == 1:                                                     # nghe them 1 Part cua vu con thieu truoc khi quet sau hon: Part sau hay lo dia danh
                    for v in thieu():
                        if len(v["parts"]) > 1: buoc("Nghe thêm 1 Part: " + v["ten"][:60]); v["_2"] = 1; xong_vu(v, s.mo_vu(v, 2))
                H = thieu()
                if not H or s.con() <= 0: break
                for i, v in enumerate(H):
                    if s.con() <= 0: break
                    lam(v, "Tìm trong kênh nguồn, còn %d vụ: " % len(thieu()), lambda v: s.quet_nguon(v, 12, True)); GOC_PT(52 + int(10 * (vong + (i + 1) / len(H))) if vong < 3 else 84)
                    if vong == 1 and s.con() > 0 and not v.get("_tim"): lam(v, "Tìm bằng chữ: ", lambda v: s.tim_chu(v, 14))
            # 4. vu con thieu: nghe them 1 Part nua, so voi moi phu de da co (khong ton luot YouTube)
            for v in thieu():
                if len(v["parts"]) > 1 and not v.get("_2"): buoc("Nghe thêm 1 Part: " + v["ten"][:60]); xong_vu(v, s.mo_vu(v, 2))
        Y = [v for v in V if v["trang"] == "trung"]
        for i, v in enumerate(Y): buoc("Xác định phút của từng Part, vụ %d trên %d…" % (i + 1, len(Y))); s.dinh_vi(v); GOC_PT(int(85 + 14 * (i + 1) / len(Y))); s.ghi()
    finally:
        for d in (s.TAM, s.PD): shutil.rmtree(d, ignore_errors=True)
    tr = sum(v["trang"] == "trung" for v in J["vu"]); J["ket_luan"] = ["%d clip gom lại còn %d vụ, trúng %d." % (J["so_clip"], len(J["vu"]), tr)]
    if J.get("hut"): J["ket_luan"].append("%d link không đọc được." % J["hut"])
    if s.cach <= T.NGHI: J["ket_luan"].append("YouTube đang tạm chặn mạng này. Để yên khoảng 1 tiếng rồi dò tiếp.")
    elif tr < len(J["vu"]) and s.con() <= 0: J["ket_luan"].append("Đã hết lượt hỏi YouTube cho lần này. Nghỉ một lúc rồi bấm lại, tool làm tiếp từ chỗ dở.")
    J["giay"] = round(time.time() - t0); s.ghi(); GOC_PT(100); print("XONG " + D, flush=True)

if __name__ == "__main__":
    try: main()
    except SystemExit as e:
        if e.code not in (None, 0): print("LOI " + str(e.code), flush=True); sys.exit(1)
    except Exception as e:
        import traceback; o = [f"{os.path.basename(x.filename)}:{x.lineno}" for x in traceback.extract_tb(e.__traceback__)][-3:]
        print("LOI " + " ".join(str(e).split()) + " (" + " > ".join(o) + ")", flush=True); sys.exit(1)
