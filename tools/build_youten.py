"""有権者：記事ごとの「要点画像」（この記事の要点）を作る

使い方: python tools/build_youten.py [--force] [--id 記事id]
- data/youten.json の1件 = 1枚。a/img/<記事id>-youten.webp（1600x900・WebP 品質85）
  形：{"<記事id>": {head, lines: [3行], rows: [[項目, 中身] x3], bottom, src}}
- tools/youten_template.html に文字を（エスケープして）入れ、Edge（無ければ Chrome）の headless で画面写真を撮る → Pillow で WebP
- はみ出しの確認：ひな形の script が、はみ出さない一番大きい段を選んで <title> を "OK step=N" / "OVERFLOW" にする
  （1回目に --dump-dom で読む）。step が 0 でないときは「文字を1段小さくした」と出す。OVERFLOW なら止まって id を出す
- 作り直すのは中身が変わったものだけ：a/img/youten-hash.json に「1件の中身 + ひな形」の hash を覚えておく。
  --force は全部、--id はその1件だけ（hash が同じでも作り直す）
- data/ の JSON には書き込まない。確認ページ（tools/review_server.py）の公開のときにも build_pages の前に呼ばれる
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "youten_template.html"
BROWSERS = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "C:/Program Files/Google/Chrome/Application/chrome.exe"]
W, H, QUALITY = 1600, 900, 85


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


def check_entry(aid, e):
    if not isinstance(e, dict):
        raise YoutenError(f"{aid}: 形が違います（オブジェクトではない）")
    if not e.get("head") or not e.get("bottom") or not e.get("src"):
        raise YoutenError(f"{aid}: head・bottom・src のどれかがありません")
    lines, rows = e.get("lines"), e.get("rows")
    if not isinstance(lines, list) or len(lines) != 3:
        raise YoutenError(f"{aid}: lines は3行")
    if not isinstance(rows, list) or len(rows) != 3 or any(not isinstance(r, list) or len(r) != 2 for r in rows):
        raise YoutenError(f"{aid}: rows は [項目, 中身] を3つ")


def fill(template: str, e: dict, name: str, date: str) -> str:
    y, m, d = (int(x) for x in date[:10].split("-"))
    dt.date(y, m, d)  # 日付として正しいか
    parts = {
        "pill": esc(name),
        "date": f"{m}月{d}日",
        # 見出しが2行になるときは空白（「令和7年の水害被害額　約3,100億円」の全角の空白）で折る
        "head": "　".join(f'<span class="hp">{esc(p)}</span>' for p in re.split(r"[\s　]+", str(e["head"]).strip())),
        "lines": "".join(f"<li>{esc(x)}</li>" for x in e["lines"]),
        "rows": "".join(f'<tr><td class="l">{esc(a)}</td><td class="ar">→</td><td>{esc(b)}</td></tr>' for a, b in e["rows"]),
        "bottom": esc(e["bottom"]),
        "src": esc(e["src"]),
    }
    out = template
    for k, v in parts.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def entry_hash(e, name, date, template) -> str:
    raw = json.dumps({"e": e, "name": name, "date": date}, ensure_ascii=False, sort_keys=True) + "\n" + template
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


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
    template = TEMPLATE.read_text(encoding="utf-8")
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
            h = entry_hash(e, name, it.get("date", ""), template)
            out = img_dir / f"{aid}-youten.webp"
            if not force and not only and out.exists() and hashes.get(aid) == h:
                res["skipped"].append(aid)
                continue
            todo.append((aid, fill(template, e, name, it.get("date", "")), out, h))
        except (YoutenError, ValueError, KeyError) as ex:
            res["errors"].append((aid, str(ex)))
    if todo and not res["browser"]:
        res["errors"] += [(aid, "Edge・Chrome が見つかりません") for aid, *_ in todo]
        return res
    if todo:
        tmp = Path(tempfile.mkdtemp(prefix="yk_youten_"))
        try:
            for aid, page_html, out, h in todo:
                try:
                    step = render(res["browser"], page_html, out, tmp)
                except (YoutenError, OSError, subprocess.TimeoutExpired) as ex:
                    res["errors"].append((aid, str(ex)))
                    continue
                hashes[aid] = h
                res["made"].append((aid, step))
                log(f"作成 {out.relative_to(root).as_posix()}（{out.stat().st_size // 1024}KB）"
                    + (f" ※はみ出すので文字を{step}段小さくしました" if step else ""))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        img_dir.mkdir(parents=True, exist_ok=True)
        text = json.dumps(dict(sorted(hashes.items())), ensure_ascii=False, indent=1) + "\n"
        with open(hash_path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="記事の要点画像（a/img/<id>-youten.webp）を作る")
    ap.add_argument("--force", action="store_true", help="変わっていなくても全部作り直す")
    ap.add_argument("--id", help="この記事だけ作る")
    a = ap.parse_args(argv)
    try:
        r = build(ROOT, force=a.force, only=a.id)
    except YoutenError as ex:
        print("エラー:", ex)
        return 1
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
