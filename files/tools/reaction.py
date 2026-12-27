# Reaction video audit: dung hinh roi giong George binh.
# python -I -B -X utf8 reaction.py viet <clip> [a b]      -> nghe + DeepSeek viet loi binh -> XONG <binh.json>
#                                   viet <clip> a b --part k/N -> viet cho Part k/N (hook nhac chuyen truoc, cau cuoi treo sang Part sau)
#                                   tim <clip>             -> clip dai: Claude doc ca loi thoai, chia Part hay -> XONG <reaction>\<ten>\parts.json
#                                   viet1 <binh.json> <i>  -> viet lai 1 cau
#                                   uoc <binh.json>        -> UOC <so chu> <tin dung du tinh> <con lai>
#                                   giong <binh.json> [i]  -> ai33 lam giong cac cau duoc tich (hoac cau i), chi lam cau doi chu
#                                   mo <binh.json>         -> DeepSeek chon (lai) doan mo dau 3-5s
# Nguoi viet: env REACT_VIET = claude (Claude Code tren may, mac dinh ban cua anh) | deepseek (mac dinh ban goi)
#                                   mp4 <binh.json> [--tron] / capcut <binh.json> / credits
# binh.json: {"clip","ten","a","b","tit","mo":{"a","b","bat","chuyen"},"cau":[{"t","chuyen","loi","bat","mp3","loi_mp3","dai"}]}
import copy, json, math, os, re, subprocess, sys, time, urllib.error, urllib.request, uuid, winreg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
B = os.environ.get("TT_BIN") or r"D:\Claude\installers\ffmpeg\ffmpeg-9.1-essentials_build\bin"
FF, FP = os.path.join(B, "ffmpeg.exe"), os.path.join(B, "ffprobe.exe")
LOC = os.environ.get("TT_LOC_RA") or r"D:\Claude\loc-doan-hay"
RA = os.environ.get("TT_REACTION_RA") or r"D:\Claude\reaction"
GEORGE, TOC_GIONG = "elevenlabs_JBFqnCBsd6RMkjVDRZzb", 1.05
GIONG = (os.environ.get("AI33_GIONG") or "").strip() or GEORGE      # giong chon o tab REACTION (mac dinh George)
TRUOC, SAU = .15, .25                                           # dung hinh truoc khi George noi / sau khi noi xong
GIA_CHU = 7                                                     # tin dung ai33 / chu (uoc luong, lo B6: ~1.100 cho ~165 chu)
NO_WIN = 0x08000000

def buoc(s): print("BUOC " + s, flush=True)
def sach(s): return re.sub(r"\s+", " ", re.sub(r"[^\w\s().'!-]", "", s)).strip(" .")[:60].rstrip(" .")
def ten_clip(clip): return sach(re.sub(r"\s*\[[A-Za-z0-9_-]{8,}\]$", "", os.path.splitext(os.path.basename(clip))[0])) or "clip"
def doc(p): return json.loads(open(p, encoding="utf-8-sig").read().replace("%LOCALAPPDATA%", os.environ.get("LOCALAPPDATA", "").replace("\\", "/")))
def ghi(p, J): json.dump(J, open(p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(p + ".tmp", p)
def dai_file(p): return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True, creationflags=NO_WIN).stdout.strip() or 0)
def thong_tin(clip):
    pr = json.loads(subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", clip], capture_output=True, text=True, encoding="utf-8", creationflags=NO_WIN).stdout)
    return pr["streams"][0]["width"], pr["streams"][0]["height"], float(pr["format"]["duration"])
def ff(*a, cwd=None):
    r = subprocess.run([FF, "-v", "error", "-y", *a], capture_output=True, cwd=cwd, creationflags=NO_WIN)
    if r.returncode: raise SystemExit("ffmpeg loi: " + " ".join(r.stderr.decode(errors="replace").split())[-400:])

# ---------- nguoi viet: Claude (Claude Code, goi gon: khong cong cu / MCP / skill) hoac DeepSeek ----------
VIET = (os.environ.get("REACT_VIET") or ("deepseek" if os.environ.get("TT_TOOLS") else "claude")).strip().lower()
TEN_VIET = "Claude" if VIET == "claude" else "DeepSeek"
def tim_claude():
    H = os.path.expanduser("~"); import shutil
    for f in (os.environ.get("BC_CLAUDE"), os.path.join(H, r".local\bin\claude.exe"), os.path.expandvars(r"%APPDATA%\npm\claude.cmd"),
              os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\claude.exe"), shutil.which("claude")):
        if f and os.path.exists(f): return f
    return ""
def mau_json(s):
    """Mo ta schema kieu Gemini thanh mau JSON de Claude tra dung khoa."""
    t = s.get("type")
    if t == "OBJECT": return {k: mau_json(v) for k, v in s.get("properties", {}).items()}
    if t == "ARRAY": return [mau_json(s.get("items", {}))]
    return {"NUMBER": 0.0, "INTEGER": 0, "BOOLEAN": True}.get(t, "...")
def claude_json(P, schema):
    exe = tim_claude()
    if not exe: raise SystemExit("May nay chua cai Claude Code (lenh claude). Cai Claude Code + dang nhap, hoac chon 'Viet bang: DeepSeek'.")
    P += ("\n\nReply with ONLY one JSON object, no markdown fences, no comments, exactly these keys:\n" + json.dumps(mau_json(schema), ensure_ascii=False))
    a = [exe, "-p", "--output-format", "json", "--tools", "", "--max-turns", "2", "--strict-mcp-config", "--disable-slash-commands",
         "--system-prompt", "You are a senior TikTok editor and comedy writer for UK audit / police confrontation reaction videos. You answer with JSON only."]
    for lan in range(2):
        q = subprocess.run(a, input=P, capture_output=True, encoding="utf-8", errors="replace", cwd=os.environ.get("TEMP") or None, creationflags=NO_WIN, timeout=900)
        try: e = json.loads(q.stdout)
        except ValueError: e = {"result": q.stdout}
        kq = str(e.get("result") or "")
        if re.search(r"not logged in|please run /login|invalid api key|oauth token", kq + (q.stderr or ""), re.I):
            raise SystemExit("Claude Code chua dang nhap: mo cmd go  claude  roi go /login, dang nhap xong lam lai.")
        if re.search(r"credit balance is too low|usage limit|rate limit|hit your limit", kq, re.I): raise SystemExit("Claude bao het luot: " + kq[:200])
        m = re.search(r"\{.*\}", kq, re.S)
        if m:
            try:
                r = json.loads(m.group(0)); print(f"TIEN Claude {round((e.get('duration_ms') or 0) / 1000)} giay", flush=True); return r, e
            except ValueError: pass
        buoc("Claude tra loi chua dung dang, hoi lai")
    raise SystemExit("Claude khong tra JSON: " + " ".join((kq or q.stderr or "").split())[:250])
def ai(P, schema):
    if VIET == "claude": return claude_json(P, schema)
    import deepseek; return deepseek.goi(P, schema)

# ---------- loi binh ----------
def loi_thoai(clip):
    import nghe
    D = os.path.join(LOC, ten_clip(clip)); os.makedirs(D, exist_ok=True); out = os.path.join(D, "loi-thoai.json")
    if os.path.exists(out): buoc("Dung lai loi thoai da nghe"); return doc(out)
    buoc("Nghe clip bang Whisper (lan dau hoi lau)"); return nghe.nghe(clip, out, nghe.doc_tieng(clip))

def chep(segs, a, b): return "\n".join(f"[{s['s']:.1f}-{s['e']:.1f}] {s['t']}" for s in segs if s["e"] > a and s["s"] < b)

LUAT = """You are George, a sharp British narrator who reacts to UK "audit" / police / security confrontation videos on TikTok.
The viewer watches the clip; at chosen moments the video FREEZES and you comment over the frozen frame, then the clip continues.
Write reaction lines in ENGLISH. Style: punchy, opinionated, funny or furious, like a mate watching with the viewer. Swearing is allowed (moderate: 'bloody', 'shit', 'bollocks', 'piss'), real stakes, strong emotion. Never explain what the viewer just saw word for word - add a judgement, a joke, a fact about UK law/rights, or a prediction ("watch what he does next").
STANCE: you are firmly ON THE AUDITOR'S SIDE. The auditor is exercising lawful rights (filming in public, refusing ID when not legally required, staying calm). Criticise and mock the police officers or security guards: their ignorance of the law, abuse of power, threats, bluffing, ego, unlawful demands, wasted public money. Praise the auditor when they stay calm or quote the law. Never side with the officers or guards, never call the auditor annoying or in the wrong.
NOT A CLASSIC AUDIT? (police incident, bodycam, road rage, public row, anything else): still write the full reaction in the same voice - never refuse, never return empty lines. Apply the stance only where it fits: be on the side of whoever is being wronged, never mock a victim of violence, and in serious cases trade jokes for shock and judgement.
Each line 6 to 22 words, speakable in 2-7 seconds. No emojis, no hashtags, no stage directions.
Timing: put each line RIGHT AFTER a heated or revealing moment ends (use the end time of that utterance), never in the middle of someone talking.
Line 1 is the HOOK at time {a:.1f}: a bold teaser about THIS clip that makes people stay (name who/what, tease the payoff).
The LAST line is at time {b:.1f}: a closing question about THIS clip that makes people comment (back the auditor, slam the officer/guard, then ask).
Write your own wording every time - never generic stock phrases.
BEFORE WRITING, read the WHOLE transcript and work out the story: who is filming (the auditor), who they are dealing with (police, PCSO, security, council/shop staff, member of the public), what the dispute is about, how it escalates, the turning point and the payoff (arrest, backing down, walking off, a brutal comeback, someone caught out on the law). Whisper may mis-hear words; read through obvious mistakes.
NEVER MISS THE PEAK: the 2-3 most heated or decisive moments of the clip (threat, arrest, hands-on, swearing match, an officer caught being wrong, the auditor's best comeback) must each get a line right after them. Do not waste lines on quiet chatter.
UK law you may use (only when it fits, never invent): no law against filming in public in the UK; you only have to give name and address in limited cases (e.g. s.50 Police Reform Act 2002 if an officer reasonably believes anti-social behaviour, or when arrested); trespass on its own is usually civil, not criminal; GDPR / Data Protection does not stop a member of the public filming; s.43 / s.47A Terrorism Act searches need proper grounds or an authorisation; "am I being detained?" is the classic question.
Total lines: {n} (including hook and closing). Spread them over the clip, at least 6 seconds apart.
For each line also write "chuyen": 1 short sentence in VIETNAMESE saying what just happened at that moment (for the editor).
Also write "tit": a short English title for the video, max 6 words, all caps style hook (e.g. "GUARD LOSES IT OVER CAMERA").
""" + "{mo}" + """
Transcript (seconds from the start of the original video):
{chep}"""
LUAT_MO = """Also pick "mo": the COLD OPEN. The single most explosive 3 to 5 seconds of the clip between {a:.1f} and {b:.1f} (a shout, threat, insult, swear, grab, arrest, a shocking or hilarious line), played FIRST before anything else so viewers cannot scroll away.
Give "mo" as {{"a": start, "b": end, "chuyen": 1 short VIETNAMESE sentence of what happens}}. Start where that line starts, end right after the punchline. Prefer a moment that makes people ask "what happened before this?".
How to choose "mo": list the candidate moments in your head and rank them: 1) arrest / hands-on / grabbing the camera, 2) a threat or ultimatum ("you'll be arrested", "get out or I'll..."), 3) a savage comeback or insult that clearly lands, 4) someone being caught out (an officer wrong about the law, a guard bluffing). A moment that is only loud, mumbled crosstalk or unclear words is NOT good - the words must be clear and understandable on their own without context. Use your best one.
The HOOK line 1 must tease exactly that payoff moment of THIS clip (who + what), so the viewer stays to see it.
"""
O_MO = {"type": "OBJECT", "properties": {"a": {"type": "NUMBER"}, "b": {"type": "NUMBER"}, "chuyen": {"type": "STRING"}}}
SCHEMA = {"type": "OBJECT", "properties": {"tit": {"type": "STRING"}, "mo": O_MO, "cau": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"t": {"type": "NUMBER"}, "chuyen": {"type": "STRING"}, "loi": {"type": "STRING"}}}}}}

def bam_mo(segs, r, a, b):
    """Doan mo dau 3-6s: dau keo ve dau cau (neu gan), cuoi keo ve cuoi cau gan nhat."""
    try: x, y = float(r.get("a")), float(r.get("b") or 0)
    except (TypeError, ValueError): return None
    if b - a < 4: return None
    x = max(a, min(x, b - 3)); y = y if y > x else x + 4
    S = [s for s in segs if s["e"] > a and s["s"] < b]
    for s in S:
        if s["s"] - .3 <= x < s["e"] and x - s["s"] < 2: x = max(a, s["s"] - .15); break
    E = [s["e"] + .25 for s in S if x + 2.5 <= s["e"] + .25 <= x + 6]
    y = min(E, key=lambda e: abs(e - y)) if E else x + max(3, min(5, y - x))
    y = min(y, b, x + 6)
    return dict(a=round(x, 2), b=round(y, 2), bat=True, chuyen=str(r.get("chuyen", "")).strip())

def bam(segs, t, a, b):
    """Day moc t ve cuoi cau noi gan nhat de khong cat ngang loi."""
    if t <= a + .5: return a
    if t >= b - .5: return b
    E = [s["e"] for s in segs if a < s["e"] < b and abs(s["e"] - t) < 4]
    t = min(E, key=lambda e: abs(e - t)) if E else t
    for s in segs:                                              # dang co nguoi noi giua chung thi day ra sau cau do
        if s["s"] + .2 < t < s["e"] - .2: t = s["e"]
    return round(min(b, t), 2)

# ---------- clip dai: tim cac Part hay ----------
LUAT_TIM = """You are the editor of a UK audit / police confrontation reaction channel on TikTok (George reacts over freeze frames).
Below is the FULL transcript of one long video ({dur:.0f} seconds, ~{phut:.0f} minutes). Whisper may mis-hear words; read through mistakes.
FIRST understand the whole story: who is filming (the auditor), who they deal with (police, PCSO, security, staff, public), what the dispute is, how it escalates, turning points, the payoff.
THEN cut it into PARTS for separate TikTok videos:
- Each part is ONE continuous stretch of the original, {lo}-{hi} seconds long (ideal ~60s). Never shorter than {lo}s.
- Each part must work on its own: a clear set-up in the first seconds, real tension or conflict, a peak (threat, arrest, hands-on, swearing, someone caught wrong on the law, a brutal comeback), and an ending or a cliffhanger.
- Only keep stretches that are genuinely good. SKIP boring stretches (waiting around, walking, small talk, phone calls with nothing happening, repeated arguments that add nothing). It is fine to skip big chunks.
- Do NOT miss the best moments of the whole video: the top peaks must each be inside a part.
- Parts in chronological order, never overlapping. Usually {goi_y} parts for a video this long, but quality decides the number.
- Start a part at the start of a sentence, end it right after a sentence ends (a punchline, a reaction, or a cliffhanger line).
For each part give: "a" start second, "b" end second, "tit" a short English hook title (max 6 words, caps style), "hay" 1-2 sentences in VIETNAMESE saying why this part is good (what happens), "dinh" the second of its biggest moment, "chuyen" 1 short VIETNAMESE sentence summarising what happens in this part (used to link parts together), "diem" a score 1-10 for how viral it is.
Transcript (seconds from the start):
{chep}"""

def snap_dau(segs, t):
    """Keo moc bat dau ve dau cau (cau dang noi luc t, hoac cau ke tiep trong 3s)."""
    for s in segs:
        if s["s"] - .3 <= t < s["e"]: return max(0., s["s"] - .15)
    nx = [s["s"] for s in segs if t <= s["s"] <= t + 3]
    return max(0., (min(nx) - .15) if nx else t)

def tim(clip):
    w, h, dur = thong_tin(clip); segs = loi_thoai(clip); ten = ten_clip(clip)
    if dur < 150: raise SystemExit("Clip ngan (duoi 2,5 phut), khong can tim doan: bam VIET LOI BINH luon.")
    lo, hi = 45, 90; goi_y = f"{max(2, round(dur / 60 / 6))}-{max(3, round(dur / 60 / 3.5))}"
    buoc(f"{TEN_VIET} doc ca clip ({dur / 60:.0f} phut) tim doan hay")
    O = {"type": "OBJECT", "properties": {"a": {"type": "NUMBER"}, "b": {"type": "NUMBER"}, "tit": {"type": "STRING"}, "hay": {"type": "STRING"},
                                           "dinh": {"type": "NUMBER"}, "chuyen": {"type": "STRING"}, "diem": {"type": "NUMBER"}}}
    r, _ = ai(LUAT_TIM.format(dur=dur, phut=dur / 60, lo=lo, hi=hi, goi_y=goi_y, chep=chep(segs, 0, dur)), {"type": "OBJECT", "properties": {"parts": {"type": "ARRAY", "items": O}}})
    P = []
    for x in sorted(r.get("parts") or [], key=lambda x: float(x.get("a") or 0)):
        try: a, b = float(x["a"]), float(x["b"])
        except (KeyError, TypeError, ValueError): continue
        a = snap_dau(segs, max(0., a)); b = bam(segs, min(dur, b), a, dur)
        if b - a > hi + 15: b = bam(segs, a + hi, a, dur)
        if b - a < 30 or (P and a < P[-1]["b"] - 1): continue
        P.append(dict(a=round(a, 2), b=round(b, 2), tit=str(x.get("tit", "")).strip(), hay=str(x.get("hay", "")).strip(), chuyen=str(x.get("chuyen", "")).strip(),
                      dinh=round(float(x.get("dinh") or a), 1), diem=x.get("diem")))
    if not P: raise SystemExit(f"{TEN_VIET} khong tim duoc doan nao. Bam TIM lai.")
    D = os.path.join(RA, ten); os.makedirs(D, exist_ok=True); p = os.path.join(D, "parts.json")
    ghi(p, dict(clip=os.path.abspath(clip), ten=ten, dur=round(dur, 1), viet=TEN_VIET, parts=P)); print("XONG " + p, flush=True)

def ngu_canh_part(clip, a, part):
    """Cho Claude biet day la Part k/N + chuyen cac Part truoc/sau (doc parts.json neu co)."""
    try: k, N = [int(x) for x in str(part).split("/")]
    except ValueError: return "", 0, 0
    ds = []; p = os.path.join(RA, ten_clip(clip), "parts.json")
    if os.path.exists(p): ds = [x for x in doc(p).get("parts", []) if x.get("chuyen")]
    truoc = [x["chuyen"] for x in ds if x["b"] <= a + 1][-3:]; sau = [x["chuyen"] for x in ds if x["a"] >= a + 5][:1]
    s = f"\nTHIS IS PART {k} OF {N}, cut from one long video (viewers may not have seen the other parts)."
    if truoc: s += "\nEarlier parts (Vietnamese notes): " + " | ".join(truoc)
    if k > 1: s += f"\nLine 1 (hook): a few words of recap of the story so far, then tease what happens in THIS part."
    if k < N: s += "\nThe LAST line is a CLIFFHANGER into Part " + str(k + 1) + " (say 'Part " + str(k + 1) + "' in it), not a comment question" + (f" - next part (Vietnamese note): {sau[0]}" if sau else "") + "."
    return s + "\n", k, N

def viet(clip, a=None, b=None, part=None):
    w, h, dur = thong_tin(clip); a = max(0., float(a or 0)); b = min(dur, float(b)) if b else dur
    segs = loi_thoai(clip); ten = ten_clip(clip); D = os.path.join(RA, ten + (f" {int(a)}-{int(b)}" if a > 0 or b < dur - 1 else "")); os.makedirs(D, exist_ok=True)
    n = max(3, round((b - a) / 60 * 5)); buoc(f"{TEN_VIET} viet {n} cau binh")
    them, k, N = ngu_canh_part(clip, a, part) if part else ("", 0, 0)
    r, _ = ai(LUAT.format(a=a, b=b, n=n, chep=chep(segs, a, b), mo=LUAT_MO.format(a=a, b=b) + them), SCHEMA)
    if k: r["tit"] = f"PART {k} - " + re.sub(r"^\s*PART\s*\d+\s*[-:]?\s*", "", str(r.get("tit", "")), flags=re.I).strip()
    cau = []
    for c in sorted(r.get("cau", []), key=lambda c: float(c.get("t") or 0)):
        t = bam(segs, float(c.get("t") or 0), a, b); loi = " ".join(str(c.get("loi", "")).split())
        if loi and all(abs(t - x["t"]) > 2 for x in cau): cau.append(dict(t=t, chuyen=str(c.get("chuyen", "")).strip(), loi=loi, bat=True, mp3="", loi_mp3="", dai=0))
    if not cau: raise SystemExit(f"{TEN_VIET} khong viet duoc cau binh nao (loi thoai qua it hoac bi tu choi). Bam VIET lai, hoac doi nguoi viet.")
    p = os.path.join(D, "binh.json"); old = doc(p) if os.path.exists(p) else {}
    mo = bam_mo(segs, r.get("mo") or {}, a, b)
    ghi(p, dict(clip=os.path.abspath(clip), ten=ten, a=a, b=b, tit=str(r.get("tit", "")).strip(), cau=cau, **({"mo": mo} if mo else {}), **{k: old[k] for k in ("mau", "mau_cc", "lat") if k in old}))
    print("XONG " + p, flush=True)

def chon_mo(p):
    """Chon lai doan mo dau (bai cu chua co, hoac anh muon doan khac)."""
    J = doc(p); segs = loi_thoai(J["clip"]); a, b = J["a"], J["b"]; cu = J.get("mo") or {}
    buoc(f"{TEN_VIET} chon doan mo dau")
    P = (LUAT.split("STANCE:")[0] + LUAT_MO.format(a=a, b=b) + (f"\nDo NOT pick {cu['a']:.1f}-{cu['b']:.1f} again, pick a different moment." if cu.get("a") is not None else "")
         + "\n\nTranscript (seconds from the start of the original video):\n" + chep(segs, a, b))
    r, _ = ai(P, {"type": "OBJECT", "properties": {"mo": O_MO}})
    mo = bam_mo(segs, r.get("mo") or {}, a, b)
    if not mo: raise SystemExit(f"{TEN_VIET} khong chon duoc doan mo dau")
    J["mo"] = mo; ghi(p, J); print("XONG " + p, flush=True)

def viet1(p, i):
    J = doc(p); i = int(i); c = J["cau"][i]; segs = loi_thoai(J["clip"]); a, b = max(J["a"], c["t"] - 40), min(J["b"], c["t"] + 15)
    buoc(f"{TEN_VIET} viet lai cau {i + 1}")
    P = (LUAT.split("Timing:")[0] + f"\nWrite ONE new line for the freeze at {c['t']:.1f}s (replace: \"{c['loi']}\"). Different angle, stronger emotion."
         + ("\nThis is the HOOK at the very start." if i == 0 else "\nThis is the CLOSING line: end with a question for the comments." if i == len(J["cau"]) - 1 else "")
         + "\nAlso 'chuyen': 1 short VIETNAMESE sentence of what just happened.\n\nTranscript:\n" + chep(segs, a, b))
    r, _ = ai(P, {"type": "OBJECT", "properties": {"loi": {"type": "STRING"}, "chuyen": {"type": "STRING"}}})
    c["loi"] = " ".join(str(r.get("loi", c["loi"])).split()); c["chuyen"] = str(r.get("chuyen", c["chuyen"])).strip() or c["chuyen"]; ghi(p, J)
    print("XONG " + p, flush=True)

# ---------- giong (ai33) ----------
def khoa():
    k = ""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as r: k = winreg.QueryValueEx(r, "AI33_API_KEY")[0]
    except OSError: pass
    k = (k or os.environ.get("AI33_API_KEY") or "").strip()
    if not k: raise SystemExit("Chua co khoa AI33_API_KEY (dan o tab CAI DAT)")
    return k
class HangDay(Exception): pass                                  # ai33: hang cho day (toi da 10 viec), doi roi gui tiep
def api(path, data=None, ct=None):
    H = {"xi-api-key": khoa(), "User-Agent": "reaction/1.0"}
    if ct: H["Content-Type"] = ct
    for lan in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.ai33.pro" + path, data, H), timeout=120))
        except urllib.error.HTTPError as e:
            t = " ".join(e.read().decode(errors="replace").split())[:300]; tl = t.lower()
            if "queue_limit" in tl or "too many tasks" in tl or e.code == 429: raise HangDay(t)
            if e.code in (401, 403): raise SystemExit("ai33 loi khoa: " + t)
            if e.code == 402 or "insufficient" in tl or "not enough credit" in tl: raise SystemExit("ai33 het tin dung: " + t)
            if lan == 3: raise SystemExit(f"ai33 loi {e.code}: {t}")
        except OSError as e:
            if lan == 3: raise SystemExit("ai33 mang loi: " + str(e))
        time.sleep(3 * (lan + 1))
def credits(): return float(api("/v1/credits").get("credits") or 0)

def can_lam(J, i=None):
    return [k for k, c in enumerate(J["cau"]) if (i is None and c["bat"] or k == i) and not (c["mp3"] and os.path.exists(c["mp3"]) and c["loi_mp3"] == c["loi"] and c.get("giong_mp3", GEORGE) == GIONG)]
def uoc(p):
    J = doc(p); L = can_lam(J); chu = sum(len(J["cau"][k]["loi"].split()) for k in L)
    print(f"UOC {chu} {chu * GIA_CHU} {credits():.0f} {len(L)}", flush=True)

def tts(text):
    bd = "----r" + uuid.uuid4().hex; f = {"text": text, "voice_id": GIONG, "speed": str(TOC_GIONG), "with_transcript": "false"}
    body = "".join(f"--{bd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n" for k, v in f.items()) + f"--{bd}--\r\n"
    r = api("/v3/text-to-speech", body.encode("utf-8"), "multipart/form-data; boundary=" + bd)
    if not r.get("task_id"): raise SystemExit("ai33 khong nhan viec: " + json.dumps(r)[:200])
    return r["task_id"]

def giong(p, i=None):
    J = doc(p); L = can_lam(J, None if i is None else int(i)); D = os.path.join(os.path.dirname(p), "giong"); os.makedirs(D, exist_ok=True)
    if not L: print("XONG " + p, flush=True); return
    buoc(f"Gui {len(L)} cau len ai33"); task = {}; cho = list(L); tong = 0; t0 = time.time(); TOI_DA = 4   # ai33 cho toi da 10 viec trong hang: gui tung dot nho
    while task or cho:
        while cho and len(task) < TOI_DA:
            try: task[cho[0]] = tts(J["cau"][cho[0]]["loi"]); cho.pop(0); t0 = time.time()
            except HangDay:
                if not task and time.time() - t0 > 600: raise SystemExit("ai33 hang cho day qua 10 phut (co the viec cu con treo), thu lai sau")
                buoc(f"ai33 dang ban, cho gui tiep ({len(L) - len(cho)}/{len(L)})"); break
        time.sleep(2.5)
        for k, tid in list(task.items()):
            try: r = api("/v1/task/" + tid)
            except HangDay: continue
            st = r.get("status")
            if st == "error": raise SystemExit(f"ai33 loi o cau {k + 1}: " + str(r.get("error_message") or r)[:200])
            if st != "done": continue
            u = (r.get("metadata") or {}).get("audio_url")
            if not u: raise SystemExit("ai33 xong nhung khong co file: " + json.dumps(r)[:200])
            c = J["cau"][k]; out = os.path.join(D, f"{k:02d}-{uuid.uuid4().hex[:6]}.mp3")
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "reaction/1.0"}), timeout=120) as s, open(out, "wb") as f: f.write(s.read())
            if c["mp3"] and os.path.exists(c["mp3"]) and os.path.dirname(c["mp3"]) == D:
                try: os.remove(c["mp3"])
                except OSError: pass
            c.update(mp3=out, loi_mp3=c["loi"], giong_mp3=GIONG, dai=round(dai_file(out), 2)); tong += float(r.get("credit_cost") or 0); del task[k]; ghi(p, J)
            buoc(f"Xong giong {len(L) - len(task)}/{len(L)}")
        if time.time() - t0 > 600: raise SystemExit("ai33 cho qua 10 phut, thu lai sau")
    print(f"TON {tong:.0f}", flush=True); print("XONG " + p, flush=True)

# ---------- dung ----------
def lich(J):
    """[(loai, a, b, cau)]: 'chay' = phat clip a->b, 'dung' = dung hinh o giay a trong (dai+TRUOC+SAU)."""
    C = [c for c in J["cau"] if c["bat"] and c["mp3"] and os.path.exists(c["mp3"])]
    if not C: raise SystemExit("Chua co cau nao co giong. Bam LAM GIONG truoc.")
    if any(c["loi_mp3"] != c["loi"] for c in C): print("  (canh bao: co cau da sua chu nhung chua lam lai giong)", flush=True)
    L = []; x = J["a"]; mo = J.get("mo") or {}
    if mo.get("bat") and mo.get("b", 0) - mo.get("a", 0) > .5: L.append(("mo", float(mo["a"]), float(mo["b"]), None))   # doan dat gia nhat phat truoc
    for c in sorted(C, key=lambda c: c["t"]):
        t = min(max(c["t"], J["a"]), J["b"])
        if t - x > .05: L.append(("chay", x, t, None))
        L.append(("dung", t, t + c["dai"] + TRUOC + SAU, c)); x = t
    if J["b"] - x > .05: L.append(("chay", x, J["b"], None))
    return L

def ass_time(t): return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"
def chu_ass(s): return s.replace("\\", "/").replace("{", "(").replace("}", ")")
def phu_de(L, tit, out, W=1080, H=1920):
    """Loi George chia cum 2-4 chu, xuat hien dung luc noi (chia theo do dai chu)."""
    o = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
         "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
         "Style: Sub,Arial Black,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,6,2,5,60,60,0,1",
         "Style: Tit,Impact,92,&H0000FFF0,&H0000FFF0,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,6,0,8,50,50,90,1", "",
         "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    at = 0.; tong = sum(b - a for _, a, b, _ in L)
    if tit: o.append(f"Dialogue: 1,{ass_time(0)},{ass_time(tong)},Tit,,0,0,0,,{chu_ass(tit.upper())}")
    for loai, a, b, c in L:
        if loai == "dung":
            w = c["loi"].split(); cum = []; k = 0
            while k < len(w):
                n = 3 if len(w) - k != 4 else 2; cum.append(" ".join(w[k:k + n])); k += n
            nang = [len(x) + 3 for x in cum]; t = at + TRUOC; d = c["dai"]
            for x, m in zip(cum, nang):
                e = t + d * m / sum(nang)
                o.append(f"Dialogue: 0,{ass_time(t)},{ass_time(e if x != cum[-1] else at + b - a)},Sub,,0,0,0,,{{\\pos({W // 2},{int(H * .70)})\\c&H00F0FF&}}{chu_ass(x.upper())}")
                t = e
        at += b - a
    open(out, "w", encoding="utf-8-sig").write("\n".join(o) + "\n")

def anh(clip, a, png):
    """Trich 1 khung hinh o giay a. Sat cuoi clip -ss co the ra rong -> lui dan ve truoc, cuoi cung lay khung cuoi bang -sseof."""
    dur = thong_tin(clip)[2]
    for t in (a - .05, a - .3, a - 1, dur - .5, dur - 1.5):
        if os.path.exists(png): os.remove(png)
        try: ff("-ss", f"{max(0, min(t, dur - .1)):.3f}", "-i", clip, "-frames:v", "1", "-update", "1", png)
        except SystemExit: continue
        if os.path.exists(png) and os.path.getsize(png) > 0: return png
    ff("-sseof", "-1", "-i", clip, "-update", "1", png)
    if not os.path.exists(png): raise SystemExit(f"Khong trich duoc anh dung hinh o giay {a:.1f}")
    return png

def mp4(p):
    J = doc(p); D = os.path.dirname(p); T = os.path.join(D, "tam"); os.makedirs(T, exist_ok=True); clip = J["clip"]
    w, h, _ = thong_tin(clip); L = lich(J); sc = "scale=-2:720" if w >= h else "scale=720:-2"
    sc += ",setsar=1,fps=30,format=yuv420p"; ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    ds = []
    for k, (loai, a, b, c) in enumerate(L):
        buoc(f"Dung doan {k + 1}/{len(L)}"); o = os.path.join(T, f"{k:03d}.mp4"); ds.append(o)
        sau_mo = ",fade=t=in:d=0.2:color=white" if k > 0 and L[k - 1][0] == "mo" else ""   # sau doan mo dau: loe trang
        if loai == "mo":                                           # doan dat gia: tieng goc, cuoi loe trang
            d = b - a; f0 = max(0, d - .15)
            ff("-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", clip, "-map", "0:v:0", "-map", "0:a:0?", "-vf", sc + f",fade=t=out:st={f0:.3f}:d=0.15:color=white",
               "-af", f"aresample=48000,aformat=channel_layouts=stereo,afade=t=out:st={f0:.3f}:d=0.15", *ENC, o)
        elif loai == "chay":
            ff("-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", clip, "-map", "0:v:0", "-map", "0:a:0?", "-vf", sc + sau_mo, "-af", "aresample=48000,aformat=channel_layouts=stereo", *ENC, o)
        else:
            png = anh(clip, a, os.path.join(T, f"{k:03d}.png")); d = b - a; n = int(d * 30) + 1
            z = f"zoompan=z='min(1+0.10*on/{n},1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:fps=30:s=" + ("1280x720" if w >= h else "720x1280")
            ff("-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", png, "-i", c["mp3"],
               "-filter_complex", f"[0:v]{'scale=-2:720' if w >= h else 'scale=720:-2'},scale=iw*3:ih*3,{z},eq=brightness=-0.07:saturation=0.8{sau_mo},setsar=1,format=yuv420p[v];[1:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(TRUOC * 1000)}:all=1,apad,atrim=0:{d:.3f}[a]",
               "-map", "[v]", "-map", "[a]", "-t", f"{d:.3f}", *ENC, o)
    open(os.path.join(T, "ds.txt"), "w", encoding="utf-8").write("".join(f"file '{os.path.basename(x)}'\n" for x in ds))
    buoc("Ghep doan"); ff("-f", "concat", "-safe", "0", "-i", "ds.txt", "-c", "copy", "noi.mp4", cwd=T)
    phu_de(L, J.get("tit", ""), os.path.join(T, "sub.ass")); tron = J.get("mau") == "tron"
    LT = J.get("lat"); LT = float(LT) if LT is not None else (0 if tron else 4)   # lat ngang moi LT giay (0 = khong lat)
    vao = f"[0:v]split[s0][s1];[s1]hflip[s1f];[s0][s1f]overlay=enable='mod(floor(t/{LT:g}),2)'[fl];[fl]" if LT > 0 else "[0:v]"
    if tron:                                                   # nen mo + clip giua
        v = vao + "split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:2,eq=brightness=-0.15[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
    else:                                                      # New audit: 2 lop nghieng +-11 do
        fw, fh = (1080, round(1080 * 720 / 1280)) if w >= h else (round(1920 * 720 / 1280), 1920)
        sx, sy = round(fw * 1.27 / 2) * 2, round(fh * 2.1338 / 2) * 2
        v = (vao + f"scale={sx}:{sy},setsar=1,format=rgba,split[l1][l2];"
             f"color=black:s=1080x1920:r=30[bg];[l1]rotate=11*PI/180:ow=rotw(11*PI/180):oh=roth(11*PI/180):c=none[r1];[l2]rotate=-11*PI/180:ow=rotw(11*PI/180):oh=roth(11*PI/180):c=none[r2];"
             f"[bg][r1]overlay=(W-w)/2:(H-h)/2:shortest=1[m];[m][r2]overlay=(W-w)/2:(H-h)/2")
    buoc("Xuat mp4 9:16 + phu de"); ra = os.path.join(D, f"REACTION {J['ten'][:40]}.mp4")
    ff("-i", os.path.join(T, "noi.mp4"), "-filter_complex", v + ",subtitles=sub.ass:fontsdir=C\\\\:/Windows/Fonts,format=yuv420p[v]", "-map", "[v]", "-map", "0:a",
       "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", ra + ".tmp.mp4", cwd=T)
    os.replace(ra + ".tmp.mp4", ra); print(f"MP4 {ra} | {dai_file(ra):.0f}s", flush=True)

TRON = "Trơn (không hiệu ứng)"
def mau_rx(ten):
    """Mau CapCut cho reaction: file <mau>\\rx-<ten>.json (rut tu du an anh). 'Tron' = 1 lop video, khong hieu ung."""
    import dung
    if ten and ten != TRON:
        tho = re.sub(r'[\\/:*?"<>|]', "", ten); goc = tho.strip(" ."); k = goc[:40].rstrip(" ."); f = os.path.join(dung.MAU, "rx-" + tho + ".json")   # tep da luu dung ten nay (ke ca tep cu con dau cach cuoi ten) thi dung luon
        if not os.path.exists(f): f = os.path.join(dung.MAU, "rx-" + k + ".json")
        da = os.path.join(os.environ.get("TT_CAPCUT_DRAFTS") or r"D:\CapCut Drafts", ten); dc = os.path.join(da, "draft_content.json")   # ten la 1 du an CapCut dang co: rut mau tu no (chi doc), du an sua thi rut lai
        if len(goc) > 40 and os.path.exists(dc) and os.path.exists(f) and os.path.normcase(doc(f).get("nguon") or "") != os.path.normcase(da):   # du an khac trung 40 chu dau da giu ten nay: rut mau rieng (ten + ma bam), khong lay nham bo cuc cua du an kia
            k = goc[:33].rstrip(" .") + " " + __import__("hashlib").md5(goc.lower().encode()).hexdigest()[:6]; f = os.path.join(dung.MAU, "rx-" + k + ".json")
        if os.path.exists(dc) and (not os.path.exists(f) or (os.path.getmtime(dc) > os.path.getmtime(f) and os.path.normcase(doc(f).get("nguon") or "") == os.path.normcase(da))):
            try: rutmau(da, k)
            except (Exception, SystemExit) as e:                               # du an dang trong / CapCut dang luu do: mau da luu van dung duoc
                if not os.path.exists(f): raise
                print("  khong rut lai duoc mau tu du an, dung mau da luu: " + " ".join(str(e).split())[:120], flush=True)
        if os.path.exists(f): return doc(f)
        if ten != "New audit": raise SystemExit("Khong thay mau " + f)
    N = doc(os.path.join(dung.MAU, "rx-New audit.json") if os.path.exists(os.path.join(dung.MAU, "rx-New audit.json")) else os.path.join(dung.MAU, "mau-new-audit.json"))
    if ten != TRON: return N
    v = copy.deepcopy(N["video"][0]); v["seg"]["clip"].update(rotation=0.0, scale={"x": 1.0, "y": 1.0}, transform={"x": 0.0, "y": 0.0})
    v["refs"] = [r for r in v["refs"] if r[0] in ("speeds", "canvases", "sound_channel_mappings", "material_colors", "placeholder_infos", "vocal_separations")]
    return dict(video=[v], phu=[], tit=N.get("tit"), lat=False)

def rutmau(nguon, ten):
    """Rut mau tu 1 du an CapCut (CHI DOC): moi track video (lop video that) -> 1 lop; filter/effect/sticker/adjust/anh phu -> lop phu; text dau -> tit."""
    import dung
    ten = re.sub(r'[\\/:*?"<>|]', "", ten).strip(" .")[:40].rstrip(" .")      # cat xong moi bo cach/cham cuoi: goi lai voi ten da cat van ra dung tep
    if not ten or ten == TRON: raise SystemExit("Ten mau khong hop le")
    f = os.path.join(nguon, "draft_content.json")
    if not os.path.exists(f): raise SystemExit("Thu muc nay khong phai du an CapCut (khong co draft_content.json)")
    d = doc(f); M = d["materials"]
    by = {x["id"]: (k, x) for k, v in M.items() if isinstance(v, list) for x in v if isinstance(x, dict) and "id" in x}
    ov = {m["id"] for m in M.get("effects", []) if m.get("type") == "mix_mode"}
    def lop(t, g):
        g = copy.deepcopy(g); k, m = by[g["material_id"]]
        return dict(track=dict(type=t["type"], flag=t.get("flag", 0), attribute=t.get("attribute", 0)), seg=g, kind=k, mat=copy.deepcopy(m),
                    refs=[list(by[r]) for r in g["extra_material_refs"] if r in by and by[r][1].get("type") != "mix_mode"])
    vid, phu, tit = [], [], None
    for t in d["tracks"]:
        S = [g for g in t.get("segments", []) if g.get("material_id") in by]
        if not S: continue
        if t["type"] == "video":
            V = [g for g in S if by[g["material_id"]][1].get("type") == "video"]
            if V and (len(V) * 2 >= len(S)):                                      # track chinh chua video that
                g = next((g for g in V if not ov & set(g["extra_material_refs"]) and (g.get("clip") or {}).get("alpha", 1) == 1), V[0]); vid.append(lop(t, g))
            elif not V: phu.append(lop(t, S[0]))                                   # anh/khung phu tren video
        elif t["type"] in ("filter", "effect", "sticker", "adjust"): phu.append(lop(t, S[0]))
        elif t["type"] == "text" and tit is None and by[S[0]["material_id"]][0] == "texts": tit = lop(t, S[0])
    if not vid: raise SystemExit("Du an nay khong co lop video nao de lam mau")
    lat = any((g.get("clip") or {}).get("flip", {}).get("horizontal") for t in d["tracks"] if t["type"] == "video" for g in t.get("segments", []))
    O = dict(nguon=nguon, video=vid, phu=phu, tit=tit, lat=lat)
    json.dump(O, open(os.path.join(dung.MAU, "rx-" + ten + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"MAU {ten} | {len(vid)} lop video | " + ", ".join((x["mat"].get("name") or x["track"]["type"]) for x in phu) + (" | co tit" if tit else " | khong co tit"), flush=True)

def ds_mau():
    import dung
    L = [TRON] + sorted({os.path.basename(f)[3:-5] for f in os.listdir(dung.MAU) if f.startswith("rx-") and f.endswith(".json")} | {"New audit"})
    print("DSMAU " + "|".join(L), flush=True)

def capcut(*ps):
    """Du an CapCut theo mau (binh.json "mau_cc"): clip + anh dung hinh, lat moi N giay, giong George o track am thanh, chu loi binh.
    Nhieu binh.json -> 1 du an GOP: cac clip noi tiep nhau tren 1 timeline, moi clip tit rieng (mau lay theo bai dau)."""
    import dung
    J0 = doc(ps[0]); US = dung.US; nid = dung.nid; A = doc(dung.MAU + r"\mau-capcut.json"); N = mau_rx(J0.get("mau_cc") or "New audit")
    ten = ("REACTION " + J0["ten"][:40].strip(" .")) if len(ps) == 1 else f"REACTION LO {len(ps)} clip {time.strftime('%d-%m %Hh%M')}"; name, k = ten, 2
    while os.path.exists(os.path.join(dung.ROOT, name)): name = f"{ten} ({k})"; k += 1
    D = copy.deepcopy(A["draft"]); D.update(id=nid(), name=name); M = D["materials"]
    def them(kind, x, **kw): y = copy.deepcopy(x); y.update(kw, id=nid()); M.setdefault(kind, []).append(y); return y["id"]
    def track(t, flag=0, attr=0): x = {"id": nid(), "type": t, "flag": flag, "attribute": attr, "name": "", "is_default_name": True, "segments": []}; D["tracks"].append(x); return x
    VT = [track(Lp["track"]["type"], Lp["track"]["flag"], Lp["track"]["attribute"]) for Lp in N["video"]]; AT = track("audio"); at = 0; bai = []
    O = doc(dung.MAU + r"\mau-mojca.json"); TT = N.get("tit") or mau_rx("New audit")["tit"]
    def dat(Lp, tr, t0, T_, mat, kind="videos", **kw):
        g = copy.deepcopy(Lp["seg"]); r = [them(k, x) for k, x in Lp["refs"] if k != "audio_effects"]
        g.update(kw, id=nid(), material_id=them(kind, mat), extra_material_refs=r, target_timerange={"start": t0, "duration": T_}); tr["segments"].append(g); return g
    for sb, p in enumerate(ps):
      J = doc(p); T = os.path.join(os.path.dirname(p), "tam"); os.makedirs(T, exist_ok=True); clip = os.path.abspath(J["clip"]); L = lich(J)
      w, h, dur = thong_tin(clip); pc = clip.replace("\\", "/"); mid = str(uuid.uuid4()); bd = at
      LT = J.get("lat"); NL = round(float(LT) * US) if LT is not None else (4 * US if N.get("lat", True) else 0)
      def lat(u, NL=NL, bd=bd): return bool(NL and ((u - bd) // NL) % 2)
      for k, (loai, a, b, c) in enumerate(L):
        buoc((f"Clip {sb + 1}/{len(ps)}: " if len(ps) > 1 else "") + f"CapCut doan {k + 1}/{len(L)}")
        if loai in ("chay", "mo"):
            s0, T_ = round(a * US), round(b * US) - round(a * US); u = 0
            while u < T_:                                       # chia o moc lat 4s
                v = min(T_, (at + u - bd) // NL * NL + NL - (at - bd)) if NL else T_
                if T_ - v < 100000: v = T_
                for Lp, tr in zip(N["video"], VT):
                    m = dict(Lp["mat"], path=pc, material_name=os.path.basename(pc), duration=int(dur * US), width=w, height=h, local_material_id=mid)
                    g = dat(Lp, tr, at + u, v - u, m, speed=1.0, source_timerange={"start": s0 + u, "duration": v - u}); g["clip"]["flip"] = {"vertical": False, "horizontal": lat(at + u)}
                u = v
            at += T_
        else:
            png = anh(clip, a, os.path.join(T, f"cc{k:03d}.png")); T_ = round((b - a) * US); pp = png.replace("\\", "/")
            for Lp, tr in zip(N["video"], VT):
                m = dict(O["photo"]["mat"], path=pp, material_name=os.path.basename(pp), width=w, height=h, local_id="", crop=Lp["mat"].get("crop", O["photo"]["mat"].get("crop")), crop_ratio="free")
                g = dat(Lp, tr, at, T_, m, speed=1.0, source_timerange={"start": 0, "duration": T_}); g["clip"]["flip"] = {"vertical": False, "horizontal": lat(at)}
            mp = c["mp3"].replace("\\", "/"); dA = round(c["dai"] * US)
            am = them("audios", {"app_id": 0, "category_id": "", "category_name": "local", "check_flag": 1, "copyright_limit_type": "none", "duration": dA, "effect_id": "", "formula_id": "", "intensifies_path": "", "is_ai_clone_tone": False, "is_text_edit_overdub": False, "is_ugc": False, "local_material_id": str(uuid.uuid4()), "music_id": str(uuid.uuid4()), "name": os.path.basename(mp), "path": mp, "query": "", "request_id": "", "resource_id": "", "search_id": "", "source_from": "", "source_platform": 0, "team_id": "", "text_id": "", "tone_category_id": "", "tone_category_name": "", "tone_effect_id": "", "tone_effect_name": "", "tone_platform": "", "tone_second_category_id": "", "tone_second_category_name": "", "tone_speaker": "", "tone_type": "", "type": "extract_music", "video_id": "", "wave_points": []})
            sp = them("speeds", {"curve_speed": None, "mode": 0, "speed": 1.0, "type": "speed"})
            AT["segments"].append({"id": nid(), "material_id": am, "source_timerange": {"start": 0, "duration": dA}, "target_timerange": {"start": at + round(TRUOC * US), "duration": dA}, "speed": 1.0, "volume": 1.0, "last_nonzero_volume": 1.0,
                                   "extra_material_refs": [sp], "clip": None, "hdr_settings": None, "uniform_scale": None, "render_index": 0, "track_render_index": 0, "track_attribute": 0, "visible": True, "reverse": False, "is_tone_modify": False, "intensifies_audio": False,
                                   "keyframe_refs": [], "common_keyframes": [], "enable_adjust": False, "enable_lut": False, "enable_color_curves": True, "enable_hsl_curves": True, "enable_color_wheels": True, "enable_hsl": False, "group_id": "", "is_placeholder": False,
                                   "template_id": "", "template_scene": "default", "cartoon": False, "is_loop": False, "state": 0, "desc": "", "render_timerange": {"start": 0, "duration": 0}, "source": "segmentsourcenormal", "responsive_layout": {"enable": False, "target_follow": "", "size_layout": 0, "horizontal_pos_layout": 0, "vertical_pos_layout": 0}})
            at += T_
      bai.append((bd, at - bd, J, L))
    for Lp in N["phu"]:
        g = dat(Lp, track(Lp["track"]["type"], Lp["track"]["flag"], Lp["track"]["attribute"]), 0, at, Lp["mat"], Lp["kind"])
        if g.get("source_timerange"): g["source_timerange"] = {"start": 0, "duration": at}
    def chu(tr, s, t0, T_, y, co=None):
        st = json.loads(TT["mat"]["content"]); st["text"] = s; st["styles"] = st["styles"][:1]; st["styles"][0]["range"] = [0, len(s.encode("utf-16-le")) // 2]
        if co: st["styles"][0]["size"] = co
        g = copy.deepcopy(TT["seg"]); g.update(id=nid(), material_id=them("texts", TT["mat"], content=json.dumps(st, ensure_ascii=False)), extra_material_refs=[them(k, x) for k, x in TT["refs"]], target_timerange={"start": t0, "duration": T_})
        g["clip"] = dict(g["clip"], transform={"x": 0.0, "y": y}); tr["segments"].append(g)
    tt = track("text") if any(J.get("tit") for _, _, J, _ in bai) else None; ts = track("text"); nd = 0
    for bd, dl, J, L in bai:
        if J.get("tit"): chu(tt, J["tit"].upper(), bd, dl, TT["seg"]["clip"]["transform"]["y"])
        x = bd
        for loai, a, b, c in L:
            T_ = round((b - a) * US)
            if loai == "dung": chu(ts, c["loi"], x, T_, -.45, 7); nd += 1
            x += T_
    D["duration"] = at; now = int(time.time() * US); out = os.path.join(dung.ROOT, name); tmp = out + ".dang-tao"; os.makedirs(tmp)
    json.dump(D, open(os.path.join(tmp, "draft_content.json"), "w", encoding="utf-8"), ensure_ascii=False)
    me = copy.deepcopy(A["meta"]); me.update(draft_id=nid(), draft_name=name, draft_fold_path=out.replace("\\", "/"), draft_root_path=dung.ROOT.replace("\\", "/"), tm_duration=at, tm_draft_create=now, tm_draft_modified=now)
    json.dump(me, open(os.path.join(tmp, "draft_meta_info.json"), "w", encoding="utf-8"), ensure_ascii=False)
    os.rename(tmp, out); print(f"CAPCUT {name} | {at / US:.0f}s | {nd} lan dung hinh" + (f" | {len(ps)} clip" if len(ps) > 1 else ""), flush=True)

if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if not a: raise SystemExit("thieu lenh")
        if a[0] == "credits": print(f"CREDITS {credits():.0f}", flush=True)
        elif a[0] == "dsmau": ds_mau()
        elif a[0] == "rutmau": rutmau(a[1], a[2])
        elif a[0] == "viet":
            pa = a.index("--part") if "--part" in a else -1; part = a[pa + 1] if pa > 0 else None
            if pa > 0: a = a[:pa] + a[pa + 2:]
            viet(*a[1:4], part=part)
        elif a[0] == "tim": tim(a[1])
        elif a[0] == "mo": chon_mo(a[1])
        else: {"viet1": viet1, "uoc": uoc, "giong": giong, "mp4": mp4, "capcut": capcut}[a[0]](*a[1:])
    except SystemExit as e:
        if e.code not in (0, None): print("LOI " + str(e.code), flush=True); sys.exit(1)
    except Exception as e:
        import traceback; tb = traceback.extract_tb(e.__traceback__)[-3:]
        print("LOI " + type(e).__name__ + " " + " ".join(str(e).split())[:300] + " @ " + " < ".join(f"{os.path.basename(f.filename)}:{f.lineno}" for f in tb), flush=True); sys.exit(1)
