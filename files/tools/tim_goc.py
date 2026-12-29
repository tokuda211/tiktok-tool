# Tim video GOC tren YouTube cua 1 clip da cat (TikTok, Shorts, tep tren may).
# python -u -I -B -X utf8 tim_goc.py --clip <tep | link> --ra <thu muc> [--goi-y "ten thanh pho, chu tren bien hieu..."]
# Cach lam: Whisper chep loi clip -> nhat dia danh, co quan -> tim YouTube nhieu cau cung luc -> lay phu de tu dong cua ung vien,
# so tung cum 4 chu lien nhau ra % khop va phut goc -> so hinh (nhan ra clip bi lat guong). Khong ton tien, khong tai video goc ve.
# NHE TAY VOI YOUTUBE (24/12 so 160 video moi lan, 14 luong -> ca mang bi YouTube chan 429, anh khong tai duoc video): moi lan toi da 40 + 12 video, 4 luong,
# 150 video/gio (28/12: ~190 video trong 1 gio la bi chan, truoc do de 250); thay dau hieu chan la dung han, bao ro, 30 phut sau moi cho chay lai. Phu de da lay cat o kho-phu-de: lan sau so ngay tren may, bam lai thi so tiep video chua so.
# In "BUOC ...", "PT n", cuoi cung "XONG <thu muc>" (du-lieu.json + so-<id>.jpg) hoac "LOI ...".
import collections, concurrent.futures as cf, hashlib, json, os, re, subprocess, sys, threading, time
import numpy as np
DAY = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, DAY)
BIN = os.environ.get("TT_BIN") or r"D:\Claude\installers\ffmpeg\ffmpeg-9.1-essentials_build\bin"
YT = os.path.join(BIN, "yt-dlp.exe") if os.environ.get("TT_BIN") else r"D:\Claude\tai-clip\yt-dlp.exe"
FF, FP = os.path.join(BIN, "ffmpeg.exe"), os.path.join(BIN, "ffprobe.exe"); SEP = "|~|"
LENH = [YT]; MOI_LAN, THEM_BAN, LUONG, MOI_GIO, NGHI = 40, 12, 4, 150, 30 * 60; CHAN = threading.Event()
DAU_CHAN = re.compile(r"HTTP Error 429|Too Many Requests|confirm you.{0,8}not a bot|rate.limited", re.I)
AN = {"creationflags": 0x08000000} if os.name == "nt" else {}                       # khong nhay cua so den
CHAC, CO_THE = .25, .12                                                            # do that: video khac khop toi da ~5%, dung nguon >= 60%

def buoc(t): print("BUOC " + t, flush=True)
def pt(n): print("PT %d" % n, flush=True)
def so(x):
    try: return int(float(x))
    except (TypeError, ValueError): return None
def phut(s): s = int(max(0, s)); return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)
def chuan(w): return re.sub(r"[^\w']", "", w.lower().replace("’", "'"))
def yt(args, to=120, het=None, qua=None, canh=True):
    """Chay yt-dlp, tra stdout. Bo ngang khi: nhom khac da thay nguon (het), ca luot qua gio (qua), qua to giay, hoac YouTube da chan (CHAN). canh=False: goi TikTok, khong lien quan co chan cua YouTube."""
    if canh and CHAN.is_set(): return ""
    p = subprocess.Popen([*LENH, "--ignore-errors", "--encoding", "utf-8", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", **AN); t = time.time()
    while True:
        try: o, e = p.communicate(timeout=.4); break
        except subprocess.TimeoutExpired:
            if (canh and CHAN.is_set()) or (het and het.is_set()) or time.time() - t > to or (qua and time.time() > qua):
                if os.name == "nt": subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, **AN)
                p.kill(); o, e = p.communicate(); break
    if canh and DAU_CHAN.search(e or ""): CHAN.set()
    return o or ""

def so_tay(ra, them=0, chan=False):
    """So tay dung chung moi lan tim: da hoi bao nhieu video trong 1 gio qua, bi chan luc nao."""
    f = os.path.join(ra, "_so-tay.json")
    try: J = json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError): J = {}
    n = time.time(); J["lay"] = [x for x in J.get("lay", []) if n - x[0] < 3600] + ([[n, them]] if them else [])
    if chan: J["chan"] = n
    if them or chan: json.dump(J, open(f + ".tam", "w", encoding="utf-8")); os.replace(f + ".tam", f)
    return sum(x[1] for x in J["lay"]), n - J.get("chan", 0)
def dung_vi_chan(ra):
    if CHAN.is_set(): so_tay(ra, chan=True); sys.exit("YouTube đang tạm chặn mạng này vì bị hỏi nhiều quá. Để yên khoảng 1 tiếng rồi bấm lại. Lời clip đã nghe xong nên lần sau nhanh hơn.")

# ------------------------------------------------------------------ clip
def lay_clip(c, ra):
    """-> (tep, tieu de, id, kenh dang). Link thi tai ban nhe."""
    c = c.strip().strip('"')
    if re.match(r"https?://", c, re.I):
        buoc("Tải clip từ link…"); f = SEP.join(["%(id)s", "%(title)s", "%(uploader)s", "%(description).300s"])
        p = (yt(["--no-playlist", "--no-simulate", "-f", "w*[vcodec!=none][acodec!=none]/w/b", "-o", os.path.join(ra, "clip-%(id)s.%(ext)s"), "--print", f.replace("\n", " "), "--print", "after_move:TEP %(filepath)s", c], 300, canh=bool(re.search(r"youtu", c, re.I))))
        t = re.search(r"^TEP (.+)$", p, re.M); a = p.split("\nTEP ")[0].split(SEP)
        tep = t.group(1).strip() if t else next((os.path.join(ra, x) for x in os.listdir(ra) if a[0] and x.startswith("clip-" + a[0] + ".") and not x.endswith(".part")), None)
        if len(a) < 4 or not tep: sys.exit("Không tải được clip từ link này (link sai, video riêng tư hoặc bị chặn)")
        return tep, (a[1] + " " + a[3]) if a[1][:40] not in a[3] else a[3], a[0], a[2]
    if not os.path.exists(c): sys.exit("Không thấy tệp clip: " + c)
    ten = os.path.splitext(os.path.basename(c))[0]; m = re.search(r"\[([\w-]{6,})\]\s*$", ten)
    return c, re.sub(r"\s*\[[\w-]{6,}\]\s*$", "", ten), m.group(1) if m else ma_da_tai(c), os.path.basename(os.path.dirname(c))
def ma_da_tai(c):
    """Tu 25/12 tep tai ve khong con [ma] trong ten: tra ma trong da-tai-ten.txt (tab TAI VIDEO ghi: ma, tab, ten tep) canh tep hoac thu muc cha."""
    c = os.path.abspath(c); d = os.path.dirname(c)
    for g in (d, os.path.dirname(d)):
        try: L = open(os.path.join(g, "da-tai-ten.txt"), encoding="utf-8-sig").read().splitlines()
        except OSError: continue
        for x in reversed(L):
            ma, _, t = x.partition("\t")
            if t and os.path.normcase(os.path.join(g, t)) == os.path.normcase(c): return re.sub(r"^([\w-]{11})_\d+-\d+$", r"\1", ma)
    return ""

def do_dai(f):
    r = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True, **AN); return float(r.stdout.strip() or 0)

def nghe(f, ra):
    """Chep loi tung chu. Clip dai chi nghe 10 phut dau. Nho ket qua theo tep."""
    s = os.stat(f); out = os.path.join(ra, "chu-%s.json" % hashlib.md5(f"{os.path.abspath(f)}|{s.st_size}|{int(s.st_mtime)}".encode()).hexdigest()[:10])
    if not os.path.exists(out):
        wav = os.path.join(ra, "tieng.wav"); r = subprocess.run([FF, "-v", "error", "-y", "-i", f, "-map", "0:a:0", "-t", "600", "-ac", "1", "-ar", "16000", wav], capture_output=True, **AN)
        if r.returncode: sys.exit("Clip không có tiếng, không nghe được lời để đi tìm")
        p = subprocess.Popen([sys.executable, "-u", "-I", "-B", "-X", "utf8", os.path.join(DAY, "nghe_chu.py"), wav, out, "--lang", "auto"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **AN); cuoi = ""
        for d in p.stdout:
            d = d.strip(); cuoi = d or cuoi
            if d.startswith("PT "): pt(5 + int(int(d[3:]) * .25))
        p.wait(); os.path.exists(wav) and os.remove(wav)
        if p.returncode or not os.path.exists(out): sys.exit("Nghe lời lỗi: " + cuoi[-200:])
    return [(w["s"], w["w"].strip()) for w in json.load(open(out, encoding="utf-8")) if chuan(w["w"])]

# ------------------------------------------------------------------ cau tim
BANG = "Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Georgia Hawaii Idaho Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota Mississippi Missouri Montana Nebraska Nevada Ohio Oklahoma Oregon Pennsylvania Tennessee Texas Utah Vermont Virginia Washington Wisconsin Wyoming".split() + \
    ["New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Rhode Island", "South Carolina", "South Dakota", "West Virginia"]
NUOC = "England Scotland Wales Ireland London Manchester Birmingham Liverpool Leeds Glasgow Bristol Canada Ontario Toronto Vancouver Australia Sydney Melbourne Queensland Germany France Spain Sweden".split()
SAU = r"police|county|city|pd|p\.d\.|sheriff'?s?|department|library|township|borough|council|town|village|airport|university|college|hospital|court|courthouse|parish|fire|constabulary|street|road|beach|park"
KHONG = set("i i'm i'll i've i'd ok okay yeah yes no god jesus christ sir ma'am mr mrs miss officer sergeant captain chief lieutenant deputy detective first second amendment constitution constitutional supreme court youtube facebook tiktok instagram google american americans english monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december covid gopro iphone live part dude bro man lady article section act code law laws state federal government".split())
CO_QUAN_MY = [("health department", "health environmental hazardous sanitation permit"), ("police department", "police officer sergeant precinct"), ("city hall", "city mayor clerk council"), ("county building", "county commissioner administrator"), ("post office", "post postal usps mail"), ("library", "library librarian books"),
              ("DMV", "dmv license driver"), ("courthouse", "court judge bailiff courthouse"), ("government building", "government federal state"), ("public works", "works utility water"), ("social services", "social welfare security benefits"), ("school district", "school student teacher"), ("fire department", "fire firefighter"),
              ("sheriff office", "sheriff deputy jail"), ("hospital", "hospital patient clinic nurse"), ("administrators call police", "administrator called call")]
CO_QUAN_ANH = [("council offices", "council"), ("police station", "police station officer constable"), ("job centre", "job centre benefits"), ("library", "library"), ("industrial estate", "estate factory site unit"), ("security guard", "security guard"), ("magistrates court", "court"), ("hospital", "hospital nhs"), ("test centre", "test driving dvla"), ("police called", "police")]
THUONG = set("""about above after again against all also always another any anybody anyone anything around asked asking because been before being behind below better between both bring building called came can't cannot come coming could couldn't didn't does doesn't doing don't done down each else even ever every everybody everyone everything explain fine first from front getting give given goes going gonna good gotta great guys happen happened hasn't have haven't having hello help here here's hold just keep kind know known later leave left let's like listen little long look looking made make making many matter maybe mean might mine more morning most much must myself name need needs never next nice nobody nothing number once only other otherwise ourselves outside over people person place please point probably pretty problem question questions quite rather ready really right said same saying says second seen should shouldn't show side since some somebody someone something sorry speak stand standing start started stay still stop story stuff such sure take taken talk talking tell telling thank thanks that that's their them themselves then there there's these they they're they've thing things think this those though through today together told tomorrow took trying turn under understand until very wait walk walking want wanted wants wasn't watch we'll we're we've well were weren't what what's whatever when where where's which while who's whole will with within without won't work working would wouldn't wrong yeah year years yesterday you'll you're you've your yours yourself inside minute minutes couple moment already actually alright anyway believe different exactly guess honest honestly literally obviously basically reason remember somewhere sometimes supposed understand""".split())

# tu ngan hay viet hoa giua cau (28/12: "Now police", "Bay" thanh dia danh, 12/14 cau tim ra rac)
NGAN = set("now the and but for nor yet so you she he his her him our out off too two one who why how all any are was were has had did does can may not new old get got let put see say way day man men hey huh hmm yep nope well bye hi hello it its if in on at of to do be we me my us or as an a by up go going gonna am is per via next last each both half public private local work office worker workers people audit auditor security guard manager supervisor".split())
HUONG = set("bay north south east west central center lake river valley park green big grand union port fort mount san santa los las saint st".split())   # le 1 minh thi khong phai ten: phai co chu di kem moi lay ("Bay County", "Green Bay")
TEN = set("dan daniel sean shawn eric mike michael john johnny james jim jimmy bob robert rob bill william will tom thomas steve steven stephen dave david mark paul peter pete chris christopher matt matthew andrew andy tony anthony joe joseph josh joshua kevin brian ryan scott jeff jeffrey greg gary larry jerry frank fred george henry harry jack jacob jake jason justin kyle luke nick nicholas patrick pat phil philip ray raymond rick richard dick ron ronald russell sam samuel ted tim timothy todd travis tyler victor vince walter wayne zach alex adam aaron ben benjamin brad brandon carl charles charlie chuck craig derek doug douglas ed eddie edward gabe glenn ian ivan keith ken kenneth lee leo louis martin max nathan neil norman oscar owen ralph roger roy simon stan stuart terry amy angela anna anne barbara becky beth betty brenda carol caroline cathy christina cindy claire debbie deborah diane donna emily emma heather helen jane janet jennifer jenny jessica joan julie karen kate kathy katie kelly kim laura linda lisa liz lori lucy maria marie martha mary megan melissa michelle nancy nicole pam patricia rachel rebecca ruth sally sandra sara sarah sharon sheila stephanie sue susan teresa tina tracy vicky wendy".split())
def dia_danh(W, them=""):
    """Dia danh nghe duoc: ten bang/nuoc, 'Murray Police', 'in Murray'... Ten nguoi (Dan, Sean) bi loai vi khong dung sau gioi tu / truoc 'Police', 'County'."""
    chu = [w for _, w in W]; D = collections.Counter(); txt = " ".join(chu) + " " + them
    bang = [b for b in BANG + NUOC if re.search(r"\b" + b + r"\b", txt)]
    n = len(chu); i = 0
    while i < n:
        w = chu[i]; dau = i == 0 or re.search(r"[.?!]$", chu[i - 1])
        if w[:1].isupper() and chuan(w) not in KHONG and len(chuan(w)) > 2 and not dau:
            j = i
            while j + 1 < n and not re.search(r"[.,?!]$", chu[j]) and chu[j + 1][:1].isupper() and chuan(chu[j + 1]) not in KHONG and j - i < 3: j += 1
            cum = [re.sub(r"[^\w'’-]", "", x) for x in chu[i:j + 1]]; loi = [x for x in cum if not re.fullmatch(SAU, x, re.I)]
            sau = chuan(chu[j + 1]) if j + 1 < n and not re.search(r"[.,?!]$", chu[j]) else ""; truoc = chuan(chu[i - 1])
            if loi and (len(loi) < len(cum) or re.fullmatch(SAU, sau) or truoc in ("in", "near", "of", "at")) and chuan(loi[0]) not in THUONG and chuan(loi[0]) not in TEN and chuan(loi[0]) not in NGAN and not (len(cum) == 1 and chuan(cum[0]) in HUONG): D[" ".join(cum if len(loi) == 1 and chuan(loi[0]) in HUONG else loi)] += 3 if len(loi) < len(cum) or re.fullmatch(SAU, sau) else 1
            i = j + 1; continue
        i += 1
    for b in bang: D.pop(b, None)
    return [k for k, _ in D.most_common(4)], bang[:2]

def ngach(txt):
    t = txt.lower(); d = lambda *L: sum(len(re.findall(r"\b" + x, t)) for x in L)
    anh = d("mate\\b", "council", "pcso", "constable", "section 43", "section 50", "anti-social", "premises", "gdpr", "solicitor", "cheers", "quid", "car park", "reception", "warrant card", "lovely", "bloke", "lads?\\b", "bobby", "headquarters")
    au = d("first amendment", "1st amendment", "amendment", "public (?:lobby|property|building|place|area)", "film", "camera", "record", "journalist", "press\\b", "trespass", "audit", "private property")
    cop = d("registration", "step out", "dui", "miranda", "under arrest", "handcuff", "dispatch", "warrant", "traffic stop", "sobriety", "behind your back", "body ?cam", "suspect", "driver'?s? licen[sc]e", "unlicensed", "pulled? (?:you |me |him |her )?over", "speeding", "citation", "cited", "windshield", "insurance", "back to (?:my|your) (?:car|vehicle)", "border patrol")
    if au >= 4 and au >= cop: return ("audit", ["uk auditor", "audit uk"], CO_QUAN_ANH) if anh >= 4 and "amendment" not in t else ("audit", ["first amendment audit", "auditor"], CO_QUAN_MY)
    if anh >= 3 and cop < 4: return "audit", ["uk auditor", "audit uk"], CO_QUAN_ANH            # giong Anh, quay phim noi cong cong: khong noi thang chu audit
    if cop >= 3: return "bodycam", ["police bodycam", "body cam arrest"], [("traffic stop", "stop registration license driver"), ("DUI arrest", "drunk dui drink"), ("shoplifting", "walmart store steal theft"), ("domestic", "wife husband girlfriend boyfriend"), ("chase", "chase run flee"), ("interrogation", "interview detective murder")]
    return "", [""], []

def cau_tim(W, tieu, goi_y):
    """14 cau tim, KHONG don het vao 1 huong doan: doan nham the loai (vd xe bi chan ma tuong audit) thi ca 14 cau deu ra rong."""
    txt = " ".join(w for _, w in W); tieu = re.sub(r"[#@]\S+|\(?\bpart\s*\d+\)?|[\"“”＂|]|\.\.\.$", " ", tieu, flags=re.I); tieu = " ".join(tieu.split())[:110]
    dd, bang = dia_danh(W, tieu); loai, tn, cq = ngach(txt + " " + tieu); C = [chuan(w) for _, w in W]; dem = collections.Counter(C)
    cq = [c for c, _ in sorted(cq, key=lambda c: -min(5, sum(dem[x] for x in c[1].split())))]
    noi = ([" ".join([d] + bang[:1]) for d in dd[:3]] or []) + bang[:1]; bo = set(chuan(x) for x in " ".join(noi).split())
    hiem = [w for w, c in dem.most_common(400) if len(w) >= 6 and w not in THUONG and w not in bo and not w.isdigit()][:9]
    doi = [" ".join(k) for k, n in collections.Counter(zip(C, C[1:])).most_common(300) if n >= 2 and all(len(x) >= 4 and x not in THUONG and x not in bo and ("'" not in x or len(x) > 6) for x in k)][:3]       # cum 2 chu nhac lai: border patrol, driver's license
    tuoi = re.findall(r"\b(\d{1,2})[- ]years?[- ]olds?\b", txt); chinh = ([tuoi[0] + " year old " + next((h for h in hiem if h.startswith("driver")), "")] if tuoi else []) + doi + hiem[:4]
    khac = {"audit": "police stop", "bodycam": "first amendment audit"}.get(loai, "police"); gy = [x.strip() for x in re.split(r"[,;\n]", goi_y or "") if x.strip()]; Q = []
    if gy:
        g = " ".join(gy); Q += [g, f"{g} {tn[0]}", f"{g} {tieu}"] + [f"{g} {x}" for x in chinh[:3]] + [f"{g} {tn[0]} {c}" for c in cq[:2]] + [f"{x} {tn[0]}" for x in gy[1:3]]
    if tieu: Q += [tieu, f"{tieu} {tn[0]}"]
    if noi:
        n = noi[0]; Q += [f"{n} video", f"{n} {tn[0]}", f"{n} {cq[0] if cq else 'video'} {tn[0]}", f"{n} {khac}"] + [f"{n} {x}" for x in chinh[:3]] + [f"{n} {tn[0]} {c}" for c in cq[1:6]] + [f"{dd[0]}" + " police" if dd else ""] + [f"{x} {tn[0]}" for x in noi[1:3]]
    else:
        Q += [f"{tn[0] or khac} {x}" for x in chinh[:4]] + [f"{tn[0]} {' '.join(hiem[i:i + 2])}" for i in (0, 2, 4) if hiem[i:i + 2]] + [f"{x} {c}" for x in tn[:2] for c in cq[:4]]
    return list(dict.fromkeys(" ".join(q.split()) for q in Q if len(q.split()) > 1))[:14], dd, bang, loai

MAU_DS = SEP.join(["%(id)s", "%(title)s", "%(channel)s", "%(channel_url)s", "%(duration)s", "%(view_count)s", "%(description).200j"])
def tach(x): return {w for w in re.findall(r"[a-z]{3,}|\d{2,}", x.lower().replace("’s", "").replace("'s", "")) if w not in THUONG}
def doc_ds(o, U, kenh=""):
    ds = o.splitlines(); n = len(ds)
    for i, d in enumerate(ds):
        p = d.split(SEP)
        if len(p) < 7 or len(p[0]) != 11: continue
        v = U.setdefault(p[0], dict(id=p[0], tieu_de=p[1], kenh=p[2] if p[2] != "NA" else kenh, kenh_url=p[3] if p[3].startswith("http") else "", dai=so(p[4]), view=so(p[5]), mo=p[6] if p[6] != "NA" else "", diem=0.)); v["diem"] += 0 if kenh else 1 + (n - i) / n
def tim(Q, n=20):
    U = {}
    with cf.ThreadPoolExecutor(LUONG) as ex:
        for o in ex.map(lambda q: yt(["--flat-playlist", "--print", MAU_DS, f"ytsearch{n}:{q}"], 45), Q): doc_ds(o, U)
    return U
def ca_kenh(goi, U):
    """Goi y la ten 1 kenh (chu in tren hinh): lay danh sach 300 video moi nhat cua kenh do vao dien ung vien. -> ten kenh"""
    lien = lambda x: re.sub(r"[\W_]", "", x.lower())
    for g in [x.strip() for x in re.split(r"[,;\n]", goi or "") if len(lien(x)) >= 4]:
        v = next((v for v in U.values() if v["kenh_url"] and lien(v["kenh"]) == lien(g)), None)
        if v:
            K = {}; doc_ds(yt(["--flat-playlist", "--playlist-end", "300", "--print", MAU_DS, v["kenh_url"] + "/videos"], 90), K, v["kenh"])
            for x in K.values(): x["kenh_url"] = x["kenh_url"] or v["kenh_url"]; U.setdefault(x["id"], x)["diem"] += 4
            return v["kenh"]
    return ""

# so nho: kenh TikTok nay cat tu kenh YouTube nao (nguon-kenh.json). Lan sau tim thang o do.
def _khoa_kenh(k): return re.sub(r"^@", "", (k or "").strip().lower())
def nguon_doc(ra, kenh):
    """-> [{kenh, url, clip: [ma clip da trung]}], kenh trung nhieu nhat dung dau"""
    try: J = json.load(open(os.path.join(ra, "nguon-kenh.json"), encoding="utf-8"))
    except (OSError, ValueError): return []
    return sorted(J.get(_khoa_kenh(kenh), []) if _khoa_kenh(kenh) else [], key=lambda x: -len(x["clip"]))
def nguon_ghi(ra, kenh, v, clip):
    k = _khoa_kenh(kenh); f = os.path.join(ra, "nguon-kenh.json")
    if not k or not v.get("kenh_url") or not clip: return
    try: J = json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError): J = {}
    L = J.setdefault(k, []); x = next((x for x in L if x["url"] == v["kenh_url"]), None)
    if not x: x = dict(kenh=v["kenh"], url=v["kenh_url"], clip=[]); L.append(x)
    if clip not in x["clip"]: x["clip"] = (x["clip"] + [clip])[-200:]
    json.dump(J, open(f + ".tam", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(f + ".tam", f)
def ds_kenh(url, ten="", n=300):
    """n video moi nhat cua 1 kenh YouTube -> {id: video}"""
    K = {}; doc_ds(yt(["--flat-playlist", "--playlist-end", str(n), "--print", MAU_DS, url.rstrip("/") + "/videos"], 90), K, ten)
    for x in K.values(): x["kenh_url"] = x["kenh_url"] or url
    return K

# ------------------------------------------------------------------ so loi
def doc_phu_de(f):
    V = []
    try: E = json.load(open(f, encoding="utf-8")).get("events", [])
    except (OSError, ValueError): return V
    for e in E:
        t0 = e.get("tStartMs", 0)
        for s in e.get("segs") or []:
            for w in s.get("utf8", "").split():
                w = chuan(w)
                if w: V.append(((t0 + s.get("tOffsetMs", 0)) / 1000, w))
    return V

def khop(C, V, dai):
    """Bo phieu do lech gio cua moi cum 4 chu trung nhau: dung nguon thi do lech don ve 1 cho. -> (ti le chu khop, tu, den, [(giay clip, giay goc)])"""
    if len(C) < 8 or len(V) < 8: return 0., 0, 0, []
    I = collections.defaultdict(list)
    for j in range(len(V) - 3): I[V[j][1], V[j + 1][1], V[j + 2][1], V[j + 3][1]].append(j)
    M = [(i, j, V[j][0] - C[i][0]) for i in range(len(C) - 3) for j in I.get((C[i][1], C[i + 1][1], C[i + 2][1], C[i + 3][1]), ())[:40]]
    if not M: return 0., 0, 0, []
    H = collections.Counter(int(o // 6) for *_, o in M); k = max(H, key=lambda b: H[b] + .9 * (H[b - 1] + H[b + 1])); g = k * 6 + 3; r = 25 + .12 * dai
    M = sorted((i, j) for i, j, o in M if abs(o - g) <= r); chu = {i + d for i, _ in M for d in range(4)}
    P = [(C[i][0], V[j][0]) for i, j in M]; giua = lambda L: sorted(b - a for a, b in L)[len(L) // 2]
    return len(chu) / len(C), max(0, P[0][0] + giua(P[:15])) if P[0][0] > 20 else max(0, giua(P[:15])), P[-1][1] + max(0, dai - P[-1][0]), P

# kho phu de tren may: moi video 1 tep nho, dung lai cho moi clip sau
def cat_kho(kho, v, V):
    t = os.path.join(kho, v["id"] + ".json"); json.dump(dict({k: v.get(k) for k in ("id", "tieu_de", "kenh", "kenh_url", "view", "dai", "ngay", "mo")}, w=[[round(a, 2), b] for a, b in V]), open(t + ".tam", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.replace(t + ".tam", t)
def cham(v, C, V, dai):
    v["khop"] = 0.; v["co"] = bool(V); r = khop(C, V, dai)
    if r[0] > 0: v["khop"], v["tu"], v["den"], v["moc"] = r
    return v
def so_kho(kho, C, dai, cid):
    """So clip voi moi phu de da co tren may, khong dung mang. Giu 1500 video gan nhat."""
    T = sorted((os.path.join(kho, x) for x in os.listdir(kho) if x.endswith(".json")), key=os.path.getmtime, reverse=True); R = []
    for x in T[1500:]: os.remove(x)
    for x in T[:1500]:
        try: v = json.load(open(x, encoding="utf-8"))
        except (OSError, ValueError): continue
        if v["id"] != cid: V = v.pop("w"); R.append(cham(dict(v, diem=0., mo=v.get("mo") or ""), C, V, dai))
    return R
def so_loi(L, C, dai, D, kho, tien=None, dung=True):
    """Lay phu de tu dong (tieng goc) + ngay dang, moi yt-dlp 2 video, LUONG tien trinh; nhom nao xong cham ngay nhom do. dung: thay 1 ban chac chan thi thoi."""
    het = threading.Event(); xong = []; qua = time.time() + (75 if dung else 20)
    def mot(k):
        if het.is_set() or CHAN.is_set() or time.time() > qua: return
        for v in k: v["hoi"] = 1
        o = yt(["--skip-download", "--no-simulate", "--ignore-no-formats-error", "--socket-timeout", "8", "--retries", "1", "--extractor-retries", "1", "--extractor-args", "youtube:skip=hls,dash", "--write-auto-subs", "--write-subs", "--sub-langs", ".*-orig", "--sub-format", "json3", "-o", os.path.join(D, "%(id)s"),
                "--print", SEP.join(["%(id)s", "%(upload_date)s", "%(channel)s", "%(channel_url)s", "%(view_count)s", "%(duration)s"]), *["https://www.youtube.com/watch?v=" + v["id"] for v in k]], 25, het, qua); ro = set()
        for d in o.splitlines():
            p = d.split(SEP); v = next((x for x in k if x["id"] == p[0]), None) if len(p) == 6 else None
            if v: ro.add(v["id"]); v["ngay"] = p[1] if p[1].isdigit() else ""; v["kenh"] = p[2] if p[2] != "NA" else v["kenh"]; v["kenh_url"] = p[3] if p[3].startswith("http") else v["kenh_url"]; v["view"] = so(p[4]) or v["view"]; v["dai"] = so(p[5]) or v["dai"]
        for v in k:
            F = [os.path.join(D, x) for x in os.listdir(D) if x.startswith(v["id"] + ".") and x.endswith(".json3")]; V = max((doc_phu_de(x) for x in F), key=len, default=[])
            if not V and (v["id"] not in ro or CHAN.is_set() or het.is_set()): continue        # chua hoi duoc video nay: khong tinh la da so, lan sau hoi lai
            cham(v, C, V, dai); cat_kho(kho, v, V); xong.append(v)
            if dung and v["khop"] >= CHAC: het.set()
        if tien: tien(len(xong))
    with cf.ThreadPoolExecutor(LUONG) as ex: list(ex.map(mot, [L[i:i + 2] for i in range(0, len(L), 2)]))
    return xong

# ------------------------------------------------------------------ so hinh
def _nho(a, r, c):
    """Doi co anh xam: lay trung binh khi thu nho, noi suy khi phong."""
    H, W = a.shape; k = max(1, int(min(H / r, W / c)))
    if k > 1: a = a[:H // k * k, :W // k * k].reshape(H // k, k, W // k, k).mean((1, 3)); H, W = a.shape
    y = np.linspace(0, H - 1, r); x = np.linspace(0, W - 1, c); i = np.minimum(y.astype(int), H - 2); j = np.minimum(x.astype(int), W - 2); u = (y - i)[:, None]; w = x - j
    return (a[i][:, j] * (1 - w) + a[i][:, j + 1] * w) * (1 - u) + (a[i + 1][:, j] * (1 - w) + a[i + 1][:, j + 1] * w) * u

def _ncc(anh, mau):
    """Diem trung cao nhat (-1..1) cua mau o moi vi tri trong anh."""
    H, W = anh.shape; h, w = mau.shape
    if h >= H or w >= W: return 0.
    m = mau - mau.mean(); sm = np.sqrt((m * m).sum())
    if sm < 1e-3: return 0.
    F = np.fft.rfft2(anh); G = np.fft.rfft2(m, (H, W)); tu = np.fft.irfft2(F * np.conj(G), (H, W))[:H - h + 1, :W - w + 1]
    def o(z): c = np.zeros((H + 1, W + 1)); c[1:, 1:] = z.cumsum(0).cumsum(1); return c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]
    v = o(anh * anh) - o(anh) ** 2 / (h * w); return float((tu / (sm * np.sqrt(np.maximum(v, h * w * 4.)))).max())

def _lat(h): return None if max(h) < .45 or abs(h[0] - h[1]) < .08 else h[1] > h[0]
def so_hinh(f, v, dai, ra, cu=None):
    """3 cap khung (clip | goc) cung cho. Do khung giua cua clip vao khung goc o nhieu co, ca ban xuoi lan ban lat guong. -> True neu clip bi lat, None neu khong ro. cu = ket qua lan truoc: co anh roi thi dung lai."""
    ten = "so-%s.jpg" % v["id"]
    if cu and cu.get("anh") == ten and cu.get("hinh") and abs(cu["tu"] - v["tu"]) < 3 and os.path.exists(os.path.join(ra, ten)):
        v["anh"] = ten; v["hinh"] = cu["hinh"]; v["moc_anh"] = cu.get("moc_anh"); return _lat(v["hinh"])
    P = v["moc"]; cap = []
    for ti in (.12, .5, .88):
        t = dai * ti; m = min(P, key=lambda p: abs(p[0] - t)); cap.append((m[0] + .15, max(0, m[1] + .15)))
    r = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", f], capture_output=True, text=True, **AN).stdout.strip().split(",")
    w, h = int(r[0]), int(r[1]); doc = h > w * 1.2; W2, H2 = 320, 180; Wc = 360; Hc = int(h * 360 / w) // 2 * 2; tam = lambda k, i: os.path.join(ra, "tam-%s-%s%d.jpg" % (v["id"], k, i))
    def goc(i, u):
        t = cap[i][1]; q = subprocess.run([FF, "-v", "error", "-y", "-ss", "%.2f" % max(0, t - .2), "-t", "0.8", "-i", u, "-an", "-filter_complex", f"[0:v]split[a][b];[a]fps=6,scale={W2}:{H2},format=gray[x];[b]scale=532:300:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=532:300:-1:-1[y]", "-map", "[x]", "-f", "rawvideo", "-", "-map", "[y]", "-frames:v", "1", "-q:v", "3", tam("g", i)], capture_output=True, timeout=45, **AN)
        if not q.stdout: print("  so hinh:", v["id"], "khung", i, (q.stderr or b"").decode("utf-8", "replace").replace(u, "<luong>").strip()[-160:], flush=True)
        a = np.frombuffer(q.stdout, np.uint8); return a[:len(a) // (W2 * H2) * W2 * H2].reshape(-1, H2, W2).astype(np.float64)
    def cl(i):
        t = cap[i][0]; cat = "crop=iw:iw*0.85," if doc else ""
        q = subprocess.run([FF, "-v", "error", "-y", "-ss", "%.2f" % t, "-i", f, "-an", "-filter_complex", f"[0:v]split[a][b];[a]scale={Wc}:{Hc},format=gray[x];[b]{cat}scale=400:300:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=400:300:-1:-1[y]", "-map", "[x]", "-frames:v", "1", "-f", "rawvideo", "-", "-map", "[y]", "-frames:v", "1", "-q:v", "3", tam("c", i)], capture_output=True, timeout=45, **AN)
        a = np.frombuffer(q.stdout, np.uint8); return a[:Wc * Hc].reshape(Hc, Wc).astype(np.float64) if len(a) >= Wc * Hc else None
    with cf.ThreadPoolExecutor(6) as ex:
        K = [ex.submit(cl, i) for i in range(3)]; G = [()] * 3
        for lan in range(2):                                                  # YouTube thinh thoang tra luong rong hoac link chet: xin lai DUNG 1 lan, link moi
            if lan: time.sleep(1.5)
            u = yt(["-f", ("bv*[height<=480][ext=mp4]/bv*[height<=480]/b", "bv*[height<=720]/b")[lan], "-g", "https://www.youtube.com/watch?v=" + v["id"]], 40).strip().split("\n")[0]
            if u.startswith("http"): G = list(ex.map(lambda i: goc(i, u), range(3)))
            else: print("  so hinh: khong lay duoc luong hinh cua", v["id"], "lan", lan + 1, flush=True)
            if any(len(x) for x in G) or CHAN.is_set(): break
        K = [x.result() for x in K]
    diem = [0., 0.]; co = []
    for i in range(3):
        if K[i] is None or not len(G[i]): continue
        co.append(i); th, tw = (int(Wc * .36), int(Wc * .66)); y0 = int(Hc * .5 - th * .72); x0 = (Wc - tw) // 2; M = K[i][y0:y0 + th, x0:x0 + tw]; tot = [0., 0.]
        for c in ([.42, .5, .56, .64, .74, .85, 1., 1.18, 1.4, 1.78] if doc else [.6, .7, .8, .9, 1.]):       # 1 diem anh clip (khung rong 1080) = c diem anh goc (rong 1920)
            k = c * (1080 / Wc) * (W2 / 1920) if doc else c * W2 / Wc; m = _nho(M, max(8, int(th * k)), max(8, int(tw * k)))
            for g in G[i][::2] if len(G[i]) > 3 else G[i]:
                for l in (0, 1): tot[l] = max(tot[l], _ncc(g, m[:, ::-1] if l else m))
        diem[0] += tot[0]; diem[1] += tot[1]
    if co and all(os.path.exists(tam(k, i)) for i in co for k in "cg"):
        vao = [x for i in co for k in "cg" for x in ("-i", tam(k, i))]; n = len(co)
        lt = ";".join(f"[{2 * j}:v]pad=iw+8:ih:0:0:white[l{j}];[l{j}][{2 * j + 1}:v]hstack,pad=iw:ih+8:0:0:white[h{j}]" for j in range(n)) + ";" + "".join(f"[h{j}]" for j in range(n)) + (f"vstack=inputs={n}" if n > 1 else "null")
        subprocess.run([FF, "-v", "error", "-y", *vao, "-filter_complex", lt, "-frames:v", "1", "-q:v", "3", os.path.join(ra, "so-%s.jpg" % v["id"])], capture_output=True, timeout=40, **AN)
        if os.path.exists(os.path.join(ra, "so-%s.jpg" % v["id"])): v["anh"] = "so-%s.jpg" % v["id"]; v["moc_anh"] = [[round(cap[i][0], 1), round(cap[i][1], 1)] for i in co]
    for i in range(3):
        for k in "cg": os.path.exists(tam(k, i)) and os.remove(tam(k, i))
    if not co: return None
    v["hinh"] = [round(x / len(co), 2) for x in diem]; return _lat(v["hinh"])

# ------------------------------------------------------------------ chinh
def main():
    A = sys.argv[1:]; clip = ra = None; goi = ""
    while A:
        a = A.pop(0)
        if a == "--clip": clip = A.pop(0)
        elif a == "--ra": ra = A.pop(0)
        elif a == "--goi-y": goi = A.pop(0)
    if not clip or not ra: sys.exit("Thiếu clip hoặc thư mục ra")
    t0 = time.time(); os.makedirs(ra, exist_ok=True); pt(2); f, tieu, cid, kenh = lay_clip(clip, ra); dai = do_dai(f)
    D = os.path.join(ra, hashlib.md5((cid or os.path.abspath(f)).encode()).hexdigest()[:12]); PD = os.path.join(D, "phu-de"); os.makedirs(PD, exist_ok=True); KHO = os.path.join(ra, "kho-phu-de"); os.makedirs(KHO, exist_ok=True)
    buoc("Nghe lời trong clip…"); W = nghe(f, D); C = [(t, chuan(w)) for t, w in W]; t1 = time.time()
    if len(C) < 25: sys.exit("Clip chỉ có %d chữ lời nói, quá ít để đi tìm" % len(C))
    Q, dd, bang, loai = cau_tim(W, tieu, goi); nghe_ra = dd + bang
    buoc("Nghe ra: " + (", ".join(nghe_ra) if nghe_ra else "không có địa danh nào") + ". Tìm YouTube bằng %d câu…" % len(Q)); pt(35)
    toi_thieu = min(dai * .6, 90); noi = [x.lower() for x in nghe_ra + [g.strip() for g in goi.split(",") if g.strip()]]
    da = so_kho(KHO, C, dai, cid); san = len(da); tot = max(da, key=lambda v: v["khop"], default=None); con = 0; ten_kenh = ""; U = {}; t2 = time.time(); n_gio, cach = so_tay(ra)
    duoc = cach > NGHI and n_gio < MOI_GIO                                    # duoc hoi YouTube luc nay khong
    if not (tot and tot["khop"] >= CHAC):
        if cach <= NGHI: sys.exit("YouTube vừa chặn tạm lúc %d phút trước. Để yên thêm khoảng %d phút rồi bấm lại, hỏi dồn thì bị chặn lâu hơn." % (cach // 60, (NGHI - cach) // 60 + 1))
        if not duoc: sys.exit("Một tiếng qua đã so %d video. Nghỉ một lúc rồi bấm lại để YouTube không chặn mạng nhà mình." % n_gio)
        U = tim(Q); dung_vi_chan(ra)
        if not U: sys.exit("YouTube không trả về video nào. Kiểm tra mạng, hoặc gõ thêm vào ô Gợi ý rồi bấm lại.")
        ten_kenh = ca_kenh(goi, U); dung_vi_chan(ra)
        for g in [] if ten_kenh else nguon_doc(ra, kenh)[:1]:                 # kenh TikTok nay da biet nguon: them video cua kenh nguon vao dien ung vien
            for x in ds_kenh(g["url"], g["kenh"]).values(): U.setdefault(x["id"], x)["diem"] += 2
        dung_vi_chan(ra); U.pop(cid, None); roi = {v["id"] for v in da}; chu_c = tach(" ".join(w for w, _ in collections.Counter(w for _, w in C if len(w) > 3 and w not in THUONG or w.isdigit()).most_common(120)))
        L = [v for v in U.values() if v["dai"] and v["dai"] >= toi_thieu and v["id"] not in roi]
        for v in L:
            x = (v["tieu_de"] + " " + v["mo"]).lower(); w = tach(v["tieu_de"]); v["diem"] += 3 * sum(y in x for y in noi) + 1.2 * len(tach(tieu) & w) + 1.2 * min(5, len(chu_c & w))
        L.sort(key=lambda v: -v["diem"]); con = max(0, len(L) - MOI_LAN); L = L[:min(MOI_LAN, MOI_GIO - n_gio)]; t2 = time.time(); buoc("So lời với %d video giống nhất%s…" % (len(L), " của kênh " + ten_kenh if ten_kenh else ""))
        x = so_loi(L, C, dai, PD, KHO, lambda n: pt(45 + int(30 * n / max(1, len(L))))); so_tay(ra, them=sum(v.get("hoi", 0) for v in L)); da += x; tot = max(da, key=lambda v: v["khop"], default=None)
        if not (tot and tot["khop"] >= CHAC): dung_vi_chan(ra)
    if tot and tot["khop"] >= CHAC and duoc and not CHAN.is_set():      # thay 1 ban: tim them ban khac cua cung canh (ban goc day du, ban kenh phu cat lai)
        pt(76); buoc("Thấy rồi (%s). Tìm thêm bản khác của cùng cảnh…" % tot["kenh"]); co = {v["id"] for v in da}; tk = re.sub(r"[^\w ]", " ", tot["kenh"]).lower().split(); tt = {x for x in map(chuan, tot["tieu_de"].split()) if len(x) > 3 and x not in THUONG}; mo = tot["mo"][:90]
        for v in tim([tot["tieu_de"], tot["kenh"] + " " + (nghe_ra[0] if nghe_ra else tot["tieu_de"])]).values(): U.setdefault(v["id"], v)
        giong = lambda v: (6 if len(mo) > 40 and v["mo"][:90] == mo else 0) + (3 if tk and all(x in v["kenh"].lower() for x in tk) else 0) + len(tt & set(map(chuan, v["tieu_de"].split()))) + sum(x in (v["tieu_de"] + " " + v["mo"]).lower() for x in noi)
        x = [v for v in U.values() if v["id"] not in co and v["id"] != cid and v["dai"] and v["dai"] >= toi_thieu and giong(v) >= 2]; x.sort(key=lambda v: -giong(v)); x = x[:THEM_BAN]; da += so_loi(x, C, dai, PD, KHO, dung=False); so_tay(ra, them=sum(v.get("hoi", 0) for v in x))
    if CHAN.is_set(): so_tay(ra, chan=True)
    t3 = time.time(); pt(85); R = sorted((v for v in da if v["khop"] >= CO_THE), key=lambda v: -v["khop"]); chac = [v for v in R if v["khop"] >= CHAC]; R = (chac or R)[:8]
    lat = None
    if chac:
        buoc("So hình clip với %d video tìm thấy…" % min(3, len(chac)))
        try: cu = {x["id"]: x for x in json.load(open(os.path.join(D, "du-lieu.json"), encoding="utf-8"))["ket_qua"]}
        except (OSError, ValueError, KeyError): cu = {}
        def mot(v):
            try: return so_hinh(f, v, dai, D, cu.get(v["id"]))
            except Exception as ex: print("  so hinh loi:", v["id"], type(ex).__name__, ex, flush=True); return None
        with cf.ThreadPoolExecutor(2) as ex: K = [x for x in ex.map(mot, chac[:3]) if x is not None]
        if K: lat = sum(K) * 2 > len(K)
        goc = min(chac, key=lambda v: (v.get("ngay") or "9", -(v["dai"] or 0))); dn = max(chac, key=lambda v: v["dai"] or 0)
        for v in chac: v["loai"] = "BẢN GỐC (đăng sớm nhất" + (", dài nhất)" if v is dn else ")") if v is goc else "Bản đăng lại / cắt lại"
        R.sort(key=lambda v: (v is not goc, -v["khop"])); nguon_ghi(ra, kenh, goc, cid)
    for v in R: v.setdefault("loai", "Có thể, chưa chắc")
    nn = lambda s: s[6:8] + "/" + s[4:6] + "/" + s[:4] if s and len(s) == 8 else "?"
    if chac:
        g = R[0]; kl = [f"Nguồn: {g['kenh']}, đăng {nn(g.get('ngay'))}, dài {phut(g['dai'])}.", f"Clip nằm ở {phut(g['tu'])} đến {phut(g['den'])} của video gốc.", f"Lời thoại trùng {100 * g['khop']:.0f}%."]
        if lat: kl.append("Clip bị lật gương so với gốc.")
        elif lat is False: kl.append("Hình khớp, clip không bị lật gương.")
        else: kl.append("Hình: máy không tự khẳng định được, anh nhìn 3 cặp khung bên dưới.")
        if len(chac) > 1: kl.append(f"Còn {len(chac) - 1} bản khác của cùng cảnh. Nên lấy bản dài {phut(max(v['dai'] for v in chac))}.")
    elif R: kl = ["Chưa chắc: lời chỉ trùng %.0f%%. Bấm đúp mở ra xem thử." % (100 * R[0]["khop"])]
    else:
        kl = ["Không thấy video gốc trong %d video đã so." % sum(1 for v in da if v.get("co")), "Nghe ra địa danh: " + (", ".join(nghe_ra) if nghe_ra else "không có") + "."]
        if con: kl.append("Còn %d video chưa so. Bấm TÌM VIDEO GỐC lần nữa để so tiếp." % con)
        kl.append("Dễ trúng nhất: gõ vào ô Gợi ý tên kênh in trên hình, tên thành phố hoặc chữ trên biển hiệu rồi bấm lại.")
    kp = sum(1 for v in da[san:] if not v.get("co"))
    if kp and not chac: kl.append("%d video không có phụ đề nên không so được." % kp)
    J = dict(kieu="goc", kenh=os.path.basename(f), clip=f, dai=round(dai, 1), luc=time.strftime("%Y-%m-%d %H:%M"), nghe_ra=nghe_ra, loai=loai, cau=Q, da_so=len(da) - san, san_kho=san, con=con, ten_kenh=ten_kenh, khong_phu_de=kp, lat=lat, ket_luan=kl, loi=" ".join(w for _, w in W)[:4000],
             ket_qua=[dict({k: v.get(k) for k in ("id", "tieu_de", "kenh", "kenh_url", "view", "dai", "ngay", "loai", "anh", "moc_anh", "hinh")}, khop=round(100 * v["khop"]), tu=int(v["tu"]), den=int(min(v["den"], v["dai"] or v["den"])), link="https://www.youtube.com/watch?v=" + v["id"]) for v in R],
             giay=dict(nghe=round(t1 - t0, 1), tim=round(t2 - t1, 1), so_loi=round(t3 - t2, 1), so_hinh=round(time.time() - t3, 1)), nhieu=sorted((round(100 * v["khop"], 1) for v in da if v not in R), reverse=True)[:5])
    t = os.path.join(D, "du-lieu.json"); json.dump(J, open(t + ".tam", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(t + ".tam", t)
    for x in os.listdir(PD):                                              # phu de chi de so, xong thi don (moi lan ~20 MB)
        try: os.remove(os.path.join(PD, x))
        except OSError: pass
    pt(100); print("XONG " + D, flush=True)

if __name__ == "__main__":
    try: main()
    except SystemExit as e:
        if e.code not in (None, 0): print("LOI " + str(e.code), flush=True); sys.exit(1)
    except Exception as e:
        import traceback; o = [f"{os.path.basename(x.filename)}:{x.lineno}" for x in traceback.extract_tb(e.__traceback__)][-3:]
        print("LOI " + " ".join(str(e).split()) + " (" + " > ".join(o) + ")", flush=True); sys.exit(1)
