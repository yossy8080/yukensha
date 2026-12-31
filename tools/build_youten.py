"""有権者：記事ごとの「要点画像」（この記事の要点）を作る

使い方: python tools/build_youten.py [--force] [--id 記事id] [--drafts]
- --drafts：下書きの試し作り。drafts/youten_drafts.json（{下書きid: 図データ}）を drafts/drafts.json の下書きの
  府省・県と日付で drafts/youten_preview/<id>-youten.webp に作る（a/img には書かない。管理ページの下書きに出る）
- data/youten.json の1件 = 1枚。a/img/<記事id>-youten.webp（1600x900・WebP 品質85）
  形（図解）：{"<記事id>": {head, src, blocks: [1〜3個]}}。blocks の type は wariai・jikei・nagare・taiwa・bars・kazu・note
  （中身は check_block と README の「要点画像」）。上から順に縦に並べて tools/youten_zukai.html に入れる
  古い形：{head, lines: [3行], rows: [[項目, 中身] x3], bottom, src} → tools/youten_template.html（そのまま使える）
- 文字はエスケープしてから入れ（\n は <br>）、Edge（無ければ Chrome）の headless で画面写真を撮る → Pillow で WebP
- はみ出しの確認：ひな形の script が、はみ出さない・重ならない一番大きい段を選んで <title> を "OK step=N" / "OVERFLOW" にする
  （1回目に --dump-dom で読む）。step が 0 でないときは「文字を〇段小さくした」と出す。OVERFLOW なら止まって id を出す
- 作り直すのは中身が変わったものだけ：a/img/youten-hash.json に「できあがりの HTML」の hash を覚えておく。
  --force は全部、--id はその1件だけ（hash が同じでも作り直す）
- 特集：data/youten_features.json（{"<slug>": 図データ}）の1件 = t/img/<slug>-youten.webp（build_features。hash は t/img/youten-hash.json）
- data/ の JSON には書き込まない。確認ページ（tools/review_server.py）の公開のときにも build_pages の前に呼ばれる
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "youten_template.html"  # 古い形（lines・rows・bottom）
ZUKAI = Path(__file__).resolve().parent / "youten_zukai.html"  # 図解（blocks）
BROWSERS = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "C:/Program Files/Google/Chrome/Application/chrome.exe"]
W, H, QUALITY = 1600, 900, 85
PREVIEW_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")  # 下書きの試し作りに使える id（review_server が出すものと同じ）


class YoutenError(Exception):
    pass


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def read_json(p: Path, default):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def find_browser():
    return next((b for b in BROWSERS if Path(b).is_file()), None)


def articles(root: Path) -> dict:
    """記事 id → (記事, 府省・県の名前)。"""
    src = {s["id"]: s.get("name", "") for s in read_json(root / "data" / "sources.json", [])}
    pref = {p["id"]: p.get("name", "") for p in read_json(root / "data" / "prefectures.json", [])}
    out = {}
    for it in read_json(root / "data" / "news.json", []):
        out[it.get("id")] = (it, src.get(it.get("ministry"), ""))
    for it in read_json(root / "data" / "local_news.json", []):
        out[it.get("id")] = (it, pref.get(it.get("pref"), ""))
    return out


def _str(v, need=True) -> bool:
    return isinstance(v, str) and (bool(v.strip()) or not need)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


def _list(v, lo, hi) -> bool:
    return isinstance(v, list) and lo <= len(v) <= hi


def check_block(where, b):
    """blocks の1個を検査する。おかしければ YoutenError。"""
    def bad(msg):
        raise YoutenError(f"{where}: {msg}")

    if not isinstance(b, dict):
        bad("オブジェクトではない")
    t = b.get("type")
    for k in ("title", "note"):
        if k in b and not _str(b[k]):
            bad(f"{k} は文字")
    if t == "wariai":
        parts = b.get("parts")
        if not _list(parts, 2, 5):
            bad("wariai の parts は2〜5個")
        for p in parts:
            if not isinstance(p, dict) or not _str(p.get("label"), need=False) or not _num(p.get("value")) or p["value"] <= 0:
                bad("wariai の parts は {label, value（0より大きい数）}")
            if "sub" in p and not _str(p["sub"], need=False):
                bad("wariai の sub は文字")
            if p.get("color") not in (None, "accent", "gray"):
                bad('wariai の color は "accent" か "gray"')
    elif t == "jikei":
        steps = b.get("steps")
        if not _list(steps, 3, 5):
            bad("jikei の steps は3〜5個")
        if any(not isinstance(s, dict) or not _str(s.get("d")) or not _str(s.get("t")) for s in steps):
            bad("jikei の steps は {d, t}")
    elif t == "nagare":
        nodes = b.get("nodes")
        if not _list(nodes, 2, 3):
            bad("nagare の nodes は2〜3個")
        if any(not isinstance(n, dict) or not all(_str(n.get(k)) for k in ("who", "big", "what")) for n in nodes):
            bad("nagare の nodes は {who, big, what}")
    elif t == "taiwa":
        if not _str(b.get("mid")):
            bad("taiwa に mid がありません")
        for side in ("left", "right"):
            s = b.get(side)
            if not isinstance(s, dict) or not _str(s.get("name")) or not _list(s.get("items"), 1, 4) \
                    or not all(_str(x) for x in s["items"]):
                bad(f"taiwa の {side} は {{name, items（1〜4個）}}")
        both = b.get("both")
        if not isinstance(both, dict) or not _str(both.get("head")) or not _str(both.get("text")):
            bad("taiwa の both は {head, text}")
    elif t == "bars":
        items = b.get("items")
        if not _list(items, 2, 6):
            bad("bars の items は2〜6個")
        if any(not isinstance(i, dict) or not _str(i.get("label")) or not _num(i.get("value")) or not _str(i.get("text"))
               for i in items):
            bad("bars の items は {label, value（0以上の数）, text}")
        if max(i["value"] for i in items) <= 0:
            bad("bars の value がぜんぶ0")
    elif t == "kazu":
        cards = b.get("cards")
        if not _list(cards, 2, 4):
            bad("kazu の cards は2〜4枚")
        if any(not isinstance(c, dict) or not _str(c.get("big")) or not _str(c.get("label", ""), need=False)
               or ("sub" in c and not _str(c["sub"], need=False)) for c in cards):
            bad("kazu の cards は {label, big, sub?}")
    elif t == "note":
        if not _str(b.get("text")):
            bad("note に text がありません")
    else:
        bad(f"知らない type です（{t!r}）")


def check_entry(aid, e):
    if not isinstance(e, dict):
        raise YoutenError(f"{aid}: 形が違います（オブジェクトではない）")
    if "blocks" in e:  # 図解（tools/youten_zukai.html）
        if not _str(e.get("head")) or not _str(e.get("src")):
            raise YoutenError(f"{aid}: head・src のどれかがありません")
        if not _list(e["blocks"], 1, 3):
            raise YoutenError(f"{aid}: blocks は1〜3個")
        for i, b in enumerate(e["blocks"]):
            check_block(f"{aid}: blocks[{i}]", b)
        return
    # 古い形（lines・rows・bottom。tools/youten_template.html）
    if not e.get("head") or not e.get("bottom") or not e.get("src"):
        raise YoutenError(f"{aid}: head・bottom・src のどれかがありません")
    lines, rows = e.get("lines"), e.get("rows")
    if not isinstance(lines, list) or len(lines) != 3:
        raise YoutenError(f"{aid}: lines は3行")
    if not isinstance(rows, list) or len(rows) != 3 or any(not isinstance(r, list) or len(r) != 2 for r in rows):
        raise YoutenError(f"{aid}: rows は [項目, 中身] を3つ")


def br(s) -> str:
    """エスケープしてから改行（\\n）を <br> に。"""
    return esc(s).replace("\n", "<br>")


def _ymd(date: str):
    if not isinstance(date, str):
        raise YoutenError(f"記事の日付がありません（{date!r}）")
    y, m, d = (int(x) for x in date[:10].split("-"))
    dt.date(y, m, d)  # 日付として正しいか
    return y, m, d


def _head(head) -> str:
    # 見出しが2行になるときは空白（「令和7年の水害被害額　約3,100億円」の全角の空白）で折る
    return "　".join(f'<span class="hp">{esc(p)}</span>' for p in re.split(r"[\s　]+", str(head).strip()))


def _put(template: str, parts: dict) -> str:
    # 1回で置き換える（入れた文字の中の {{…}} がもう一度置き換わらないように）
    return re.sub(r"\{\{(\w+)\}\}", lambda m: parts.get(m.group(1), m.group(0)), template)


def fill(template: str, e: dict, name: str, date: str) -> str:
    """古い形（lines・rows・bottom）を tools/youten_template.html に入れる。"""
    y, m, d = _ymd(date)
    return _put(template, {
        "pill": esc(name),
        "date": f"{m}月{d}日",
        "head": _head(e["head"]),
        "lines": "".join(f"<li>{esc(x)}</li>" for x in e["lines"]),
        "rows": "".join(f'<tr><td class="l">{esc(a)}</td><td class="ar">→</td><td>{esc(b)}</td></tr>' for a, b in e["rows"]),
        "bottom": esc(e["bottom"]),
        "src": esc(e["src"]),
    })


# ---- 図解のブロック（見た目は tools/youten_zukai.html の CSS。.x = 重なりを調べる文字のかたまり） ----

def _num_css(v) -> str:
    return f"{float(v):g}"


def blk_wariai(b) -> str:
    parts, titled = b["parts"], bool(b.get("title"))
    total = sum(p["value"] for p in parts)
    segs, outs, n_plain = [], [], 0
    for i, p in enumerate(parts):
        col = p.get("color") or ""
        if not col:
            col = "alt" if n_plain % 2 else ""  # 色の指定が無い区切りが続くときは青を交互に
            n_plain += 1
        cls = "sg " + col + (" lft" if i == 0 and not titled and p["value"] / total >= 0.5 else "")
        label, sub = p.get("label", "").strip(), p.get("sub", "").strip()
        if titled:  # 細い帯：1行
            inner = f'<div class="in f40">{br(label)}{(" " + br(sub)) if sub else ""}</div>' if label or sub else ""
        else:
            inner = ((f'<div class="in"><div class="f64">{br(label)}</div>' if label else '<div class="in">')
                     + (f'<div class="f44">{br(sub)}</div>' if sub else "") + "</div>") if label or sub else ""
        segs.append(f'<div class="{cls.strip()}" style="flex:{_num_css(p["value"])} 1 0">{inner}</div>')
        olt = " ".join(x for x in (br(label), br(sub)) if x)
        outs.append(f'<div class="ol x f38 {p.get("color") or ""}" style="display:none">{olt}</div>')
    bar = f'<div class="wbar"><div class="bar">{"".join(segs)}</div><div class="wo">{"".join(outs)}</div></div>'
    if titled:
        bar = f'<div class="wt"><div class="wl x f44">{br(b["title"])}</div><div class="wb">{bar}</div></div>'
    note = f'<div class="wnote x f40 gr">{br(b["note"])}</div>' if b.get("note") else ""
    return bar + note


def blk_jikei(b) -> str:
    return '<div class="tl">' + "".join(
        f'<div class="st{" now" if s.get("now") else ""}"><div class="dot"></div>'
        f'<div class="d x f44">{br(s["d"])}</div><div class="t x f40">{br(s["t"])}</div></div>' for s in b["steps"]) + "</div>"


def blk_nagare(b) -> str:
    boxes = [f'<div class="box x{" o" if n.get("accent") else ""}"><div class="who f40">{br(n["who"])}</div>'
             f'<div class="amt f62">{br(n["big"])}</div><div class="what f38">{br(n["what"])}</div></div>' for n in b["nodes"]]
    return '<div class="row">' + '<div class="arr x">➜</div>'.join(boxes) + "</div>"


def blk_taiwa(b) -> str:
    def side(s, cls):
        return (f'<div class="p x{cls}"><div class="nm f50">{br(s["name"])}</div><ul>'
                + "".join(f'<li class="f40">{br(x)}</li>' for x in s["items"]) + "</ul></div>")
    return (f'<div class="g">{side(b["left"], "")}<div class="mid x"><div class="x2">⇄</div>'
            f'<div class="m f40 gr">{br(b["mid"])}</div></div>{side(b["right"], " r")}</div>'
            f'<div class="both x"><div class="f40 gr">{br(b["both"]["head"])}</div>'
            f'<div class="f52">{br(b["both"]["text"])}</div></div>')


def blk_bars(b) -> str:
    mx = max(i["value"] for i in b["items"])
    rows = "".join(f'<div class="lb x f40">{br(i["label"])}</div><div class="tr">'
                   f'<div class="fill" style="width:{i["value"] / mx * 100:.3f}%"></div><div class="bt x f40">{br(i["text"])}</div></div>'
                   for i in b["items"])
    title = f'<div class="bh x f40">{br(b["title"])}</div>' if b.get("title") else ""
    return f'{title}<div class="bg">{rows}</div>'


def blk_kazu(b) -> str:
    cards = "".join(
        f'<div class="card x{" o" if c.get("accent") else ""}">'
        + (f'<div class="kl f40">{br(c["label"])}</div>' if c.get("label", "").strip() else "")
        + f'<div class="kb f62">{br(c["big"])}</div>'
        + (f'<div class="ks f38">{br(c["sub"])}</div>' if c.get("sub", "").strip() else "") + "</div>" for c in b["cards"])
    title = f'<div class="kh x f40">{br(b["title"])}</div>' if b.get("title") else ""
    return f'{title}<div class="cards n{len(b["cards"])}">{cards}</div>'


def blk_note(b) -> str:
    return f'<div class="nt x f38">{br(b["text"])}</div>'


BLOCKS = {"wariai": blk_wariai, "jikei": blk_jikei, "nagare": blk_nagare, "taiwa": blk_taiwa,
          "bars": blk_bars, "kazu": blk_kazu, "note": blk_note}


def fill_zukai(template: str, e: dict, name: str, date: str) -> str:
    """図解（blocks）を tools/youten_zukai.html に入れる。ブロックは上から順に縦に並べる。"""
    y, m, d = _ymd(date)
    blocks = "\n".join(f'<div class="blk b-{b["type"]}">{BLOCKS[b["type"]](b)}</div>' for b in e["blocks"])
    return _put(template, {"pill": esc(name), "date": f"{y}年{m}月{d}日", "head": _head(e["head"]),
                           "src": esc(e["src"]), "blocks": blocks})


# 紙の配色（2026-12-22 から。サイトの新デザインに合わせた生成り・墨・藍）。ひな形の紺の色を後ろから上書きする。
# ひな形そのものを変えないのは、前に作った紺の画像の hash を有効なままにして、600枚あまりの作り直しを防ぐため
PAPER_CSS = """
body{background:#f8f6f1;color:#1e1e1c}
.c{border-top:14px solid #24426b}
.min{background:#24426b;color:#fff;border-radius:0}
.date,.foot,.gr,.nt{color:#5c5a54}
.tag{color:#24426b;border-color:#24426b;border-radius:0}
.bl,.bh,.kh,.arr,.ol,.ol.accent{color:#24426b}.ol.gray{color:#5c5a54}
.bar{border-color:#1e1e1c;border-radius:0}.wt .bar{border-radius:0}
.sg{background:#c3cddc}.sg.alt{background:#dde3eb}.sg.accent{background:#24426b;color:#fff}.sg.gray{background:#ddd8cc}
.tl:before{background:#a9b7cb}
.dot{background:#a9b7cb;border-color:#f8f6f1}.st.now .dot{background:#24426b}
.st .d,.st.now .d{color:#24426b}
.box,.card,.p,.both{background:#fffefb;border-color:#24426b;border-radius:0}
.box .who,.card .kl,.p .nm{color:#24426b}
.box.o,.card.o{background:#24426b;border-color:#24426b;color:#fff}.box.o .who,.card.o .kl{color:#d5deea}
.p.r{border-color:#1e1e1c}.p.r .nm{color:#1e1e1c}
.mid .x2{color:#24426b}.both{border-color:#1e1e1c}
.fill{background:#b9c5d6;border-radius:0}
li{border-bottom-color:#a9b7cb}.p li{border-bottom:0}
table{border-color:#24426b;border-radius:0}td.ar{color:#24426b}
.bottom{border-color:#24426b;border-radius:0;background:#fffefb}
"""


def make_page(e: dict, name: str, date: str, paper: bool = True) -> str:
    """1件の HTML（blocks があれば図解、無ければ古い形）。paper=False は前の紺の配色（hash を比べるためだけに使う）。"""
    if "blocks" in e:
        page = fill_zukai(ZUKAI.read_text(encoding="utf-8"), e, name, date)
    else:
        page = fill(TEMPLATE.read_text(encoding="utf-8"), e, name, date)
    return page.replace("</style>", PAPER_CSS + "</style>", 1) if paper else page


def entry_hash(page_html: str) -> str:
    # できあがりの HTML（中身・府省の名前・日付・ひな形・ブロックの組み立て方をぜんぶ含む）の hash
    return hashlib.sha256(page_html.encode("utf-8")).hexdigest()[:16]


def run_browser(browser, args, tmp: Path, timeout=60):
    base = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
            f"--window-size={W},{H}", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            f"--user-data-dir={tmp / 'profile'}"]
    r = subprocess.run(base + args, capture_output=True, timeout=timeout)
    return r.stdout.decode("utf-8", "replace")


def render(browser, page_html: str, out: Path, tmp: Path) -> int:
    """1枚作る。はみ出さない段（0 がいちばん大きい）を返す。はみ出したら YoutenError。"""
    from PIL import Image  # Pillow（WebP）

    src = tmp / "youten.html"
    png = tmp / "youten.png"
    with open(src, "w", encoding="utf-8", newline="") as f:
        f.write(page_html)
    url = src.resolve().as_uri()
    dom = run_browser(browser, ["--dump-dom", url], tmp)
    i, j = dom.find("<title>"), dom.find("</title>")
    title = dom[i + 7:j] if 0 <= i < j else ""
    if not title.startswith("OK step="):
        raise YoutenError(f"はみ出しました（{title or 'ページを読めませんでした'}）")
    step = int(title.split("=")[1])
    if png.exists():
        png.unlink()
    run_browser(browser, [f"--screenshot={png}", url], tmp)
    if not png.exists():
        raise YoutenError("画面写真を撮れませんでした")
    with Image.open(png) as im:
        if im.width < W or im.height < H:
            raise YoutenError(f"画面写真が小さい（{im.width}x{im.height}）")
        im = im.convert("RGB").crop((0, 0, W, H))
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_suffix(".tmp.webp")
        im.save(part, "WEBP", quality=QUALITY, method=6)
        part.replace(out)
    return step


def build(root=ROOT, force=False, only=None, log=print) -> dict:
    """要点画像を作る。{"made": [(id, step)], "skipped": [...], "errors": [(id, 理由)], "browser": パス or None} を返す。"""
    root = Path(root)
    data = read_json(root / "data" / "youten.json", {})
    if not isinstance(data, dict):
        raise YoutenError("data/youten.json の形が違います（{記事id: {...}} のはず）")
    if only and only not in data:
        raise YoutenError(f"data/youten.json に {only} がありません")
    arts = articles(root)
    img_dir = root / "a" / "img"
    hash_path = img_dir / "youten-hash.json"
    hashes = read_json(hash_path, {})
    res = {"made": [], "skipped": [], "errors": [], "browser": find_browser()}
    todo = []
    for aid, e in data.items():
        if only and aid != only:
            continue
        try:
            if aid not in arts:
                raise YoutenError("公開中の記事（news.json・local_news.json）にありません")
            check_entry(aid, e)
            it, name = arts[aid]
            page_html = make_page(e, name, it.get("date", ""))
            h = entry_hash(page_html)
            out = img_dir / f"{aid}-youten.webp"
            # 中身が同じなら、前の紺の配色で作った画像もそのまま使う（紙の配色になるのは新しい・直した記事から）
            same = (h, entry_hash(make_page(e, name, it.get("date", ""), paper=False)))
            if not force and not only and out.exists() and hashes.get(aid) in same:
                res["skipped"].append(aid)
                continue
            todo.append((aid, page_html, out, h))
        except (YoutenError, ValueError, KeyError, TypeError) as ex:
            res["errors"].append((aid, str(ex)))
    for aid, h in render_all(root, todo, res, log):
        hashes[aid] = h
    if res["made"]:
        img_dir.mkdir(parents=True, exist_ok=True)
        text = json.dumps(dict(sorted(hashes.items())), ensure_ascii=False, indent=1) + "\n"
        with open(hash_path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    return res


def build_features(root=ROOT, force=False, only=None, log=print) -> dict:
    """特集の要点画像（data/youten_features.json → t/img/<slug>-youten.webp）。日付は特集の最終更新日。返す形は build と同じ。"""
    root = Path(root)
    data = read_json(root / "data" / "youten_features.json", {})
    if not isinstance(data, dict):
        raise YoutenError("data/youten_features.json の形が違います（{slug: {...}} のはず）")
    feats = {f.get("slug"): f for f in read_json(root / "data" / "features.json", []) if isinstance(f, dict)}
    img_dir = root / "t" / "img"
    hash_path = img_dir / "youten-hash.json"
    hashes = read_json(hash_path, {})
    res = {"made": [], "skipped": [], "errors": [], "browser": find_browser()}
    todo = []
    for slug, e in data.items():
        if only and slug != only:
            continue
        try:
            f = feats.get(slug)
            if f is None or not PREVIEW_ID.fullmatch(slug) or ".." in slug:
                raise YoutenError("公開中の特集（data/features.json）にありません")
            check_entry(slug, e)
            page_html = make_page(e, "特集", str(f.get("updated_at") or f.get("published_at") or "")[:10])
            page_html = page_html.replace("この記事の要点", "この特集の要点")
            h = entry_hash(page_html)
            out = img_dir / f"{slug}-youten.webp"
            if not force and out.exists() and hashes.get(slug) == h:
                res["skipped"].append(slug)
                continue
            todo.append((slug, page_html, out, h))
        except (YoutenError, ValueError, KeyError, TypeError) as ex:
            res["errors"].append((slug, str(ex)))
    for slug, h in render_all(root, todo, res, log):
        hashes[slug] = h
    if res["made"]:
        with open(hash_path, "w", encoding="utf-8", newline="") as fp:
            fp.write(json.dumps(dict(sorted(hashes.items())), ensure_ascii=False, indent=1) + "\n")
    return res


def render_all(root: Path, todo: list, res: dict, log):
    """todo = [(id, HTML, 出力先, hash)] を順に撮る。できた分の (id, hash) を返す（失敗は res["errors"] へ）。"""
    if todo and not res["browser"]:
        res["errors"] += [(aid, "Edge・Chrome が見つかりません") for aid, *_ in todo]
        return []
    done = []
    if todo:
        tmp = Path(tempfile.mkdtemp(prefix="yk_youten_"))
        try:
            for aid, page_html, out, h in todo:
                try:
                    step = render(res["browser"], page_html, out, tmp)
                except (YoutenError, OSError, subprocess.TimeoutExpired) as ex:
                    res["errors"].append((aid, str(ex)))
                    continue
                done.append((aid, h))
                res["made"].append((aid, step))
                log(f"作成 {out.relative_to(root).as_posix()}（{out.stat().st_size // 1024}KB）"
                    + (f" ※はみ出すので文字を{step}段小さくしました" if step else ""))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return done


def build_drafts(root=ROOT, log=print) -> dict:
    """下書きの要点画像を試しに作る（drafts/youten_drafts.json → drafts/youten_preview/<id>-youten.webp）。
    府省・県の名前と日付は drafts/drafts.json の下書きから。公開済みの a/img には書かない。毎回ぜんぶ作り直す。"""
    root = Path(root)
    data = read_json(root / "drafts" / "youten_drafts.json", {})
    if not isinstance(data, dict):
        raise YoutenError("drafts/youten_drafts.json の形が違います（{下書きid: {...}} のはず）")
    src = {s["id"]: s.get("name", "") for s in read_json(root / "data" / "sources.json", [])}
    pref = {p["id"]: p.get("name", "") for p in read_json(root / "data" / "prefectures.json", [])}
    drafts = {d.get("id"): d for d in read_json(root / "drafts" / "drafts.json", []) if isinstance(d, dict)}
    out_dir = root / "drafts" / "youten_preview"
    res = {"made": [], "skipped": [], "errors": [], "browser": find_browser()}
    todo = []
    for did, e in data.items():
        try:
            d = drafts.get(did)
            if d is None:
                raise YoutenError("下書きにありません")
            if not PREVIEW_ID.fullmatch(did) or ".." in did:
                raise YoutenError("id がファイル名に使えません（英数字と - _ . だけ）")
            check_entry(did, e)
            local = d.get("scope") == "local"  # 地方の下書き（review_server の is_local と同じ）
            name = pref.get(d.get("pref"), "") if local else src.get(d.get("ministry"), "")
            todo.append((did, make_page(e, name, d.get("date", "")), out_dir / f"{did}-youten.webp", ""))
        except (YoutenError, ValueError, KeyError, TypeError) as ex:
            res["errors"].append((did, str(ex)))
    render_all(root, todo, res, log)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="記事の要点画像（a/img/<id>-youten.webp）を作る")
    ap.add_argument("--force", action="store_true", help="変わっていなくても全部作り直す")
    ap.add_argument("--id", help="この記事（特集は slug）だけ作る")
    ap.add_argument("--drafts", action="store_true",
                    help="下書き（drafts/youten_drafts.json）の画像を drafts/youten_preview/ に試し作り")
    a = ap.parse_args(argv)
    try:
        if a.drafts:
            r = build_drafts(ROOT)
        elif a.id and a.id in read_json(ROOT / "data" / "youten_features.json", {}):
            r = build_features(ROOT, force=True, only=a.id)
        else:
            r = build(ROOT, force=a.force, only=a.id)
            if not a.id:
                t = build_features(ROOT, force=a.force)
                r = {**r, **{k: r[k] + t[k] for k in ("made", "skipped", "errors")}}
    except YoutenError as ex:
        print("エラー:", ex)
        return 1
    if a.drafts:
        print(f"要点画像（下書きの試し作り）：作成 {len(r['made'])}枚")
    else:
        print(f"要点画像：作成 {len(r['made'])}枚・そのまま {len(r['skipped'])}枚")
    for aid, why in r["errors"]:
        print(f"失敗 {aid}: {why}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
