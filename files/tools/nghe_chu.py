# Nghe moc TUNG CHU cho phu de tab Cat clip.
# python nghe_chu.py <clip> <ra.json> [--lang en]  -> [{"s","e","w"}]
# In "PT <so>" de C# ve tien do.
import json, os, sys, subprocess
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nghe import doc_tieng, nghe_tu, _card, MODEL, SR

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

def main():
    a = sys.argv[1:]; lang = "en"
    if "--lang" in a: i = a.index("--lang"); lang = a[i + 1]; del a[i:i + 2]
    clip, out = a[0], a[1]
    print("BUOC Tách tiếng từ clip…", flush=True)
    x = doc_tieng(clip)
    print("BUOC Nạp Whisper…", flush=True)
    import torch, transformers
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    transformers.logging.set_verbosity_error(); transformers.logging.disable_progress_bar()
    dev, dt = _card(); print("nghe bang", dev, flush=True); print("BUOC Nghe bằng " + ("card màn hình (cuda)" if dev == "cuda" else "CPU (chậm hơn)") + "…", flush=True)
    pr = WhisperProcessor.from_pretrained(MODEL, local_files_only=True)
    md = WhisperForConditionalGeneration.from_pretrained(MODEL, dtype=dt, local_files_only=True).to(dev).eval()
    p = nghe_tu(pr, md, dev, dt)
    gk = {"task": "transcribe"}
    if lang != "auto": gk["language"] = lang
    W = []
    h = SR // 10; env = np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(1) + 1e-12)
    for s, e, w in p(x, gk, lambda q: print("PT", min(100, int(100 * q)), flush=True)):
        e = max(s + .3 if e is None else e, s + .05)
        if env[int(s * 10):int(e * 10) + 1].max(initial=0) < 2e-3: continue          # chu ma tren doan im
        W.append({"s": round(s, 2), "e": round(e, 2), "w": w})
    W = bo_lui(W)                                             # cho noi 2 khuc 30 giay: bo phan chu bi nghe lap (truoc day chi kep moc, chu lap van con)
    for i in range(1, len(W)):                                # moc lech vai phan tram giay: giu thu tu tang dan
        if W[i]["s"] < W[i - 1]["s"]: W[i]["s"] = W[i - 1]["s"]; W[i]["e"] = max(W[i]["e"], round(W[i]["s"] + .05, 2))
    # bo lap vo nghia: 1 chu lap > 6 lan lien
    R = []
    for w in W:
        if len(R) >= 6 and all(q["w"].lower() == w["w"].lower() for q in R[-6:]): continue
        R.append(w)
    print("BUOC Nghe xong " + str(len(R)) + " chữ, đang lưu…", flush=True)
    tmp = out + ".tam"; json.dump(R, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, out)
    print("XONG", len(R), "chu", flush=True)

if __name__ == "__main__":
    main()
