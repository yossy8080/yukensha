/* 有権者 — 新しいトップ（index.html）の組み立てと演出（ES module）
   0. ヒーローのすぐ下に「新着ニュース」（news.json と local_news.json の、いちばん新しい公開日の記事）
      その下に「特集」の入口（data/features.json の新しい3件。0件なら出さない）
   1. news.json から「府省の章」を作る（記事が1件以上ある府省を sources.json の順に。0件の府省は最後に名前だけ）
   2. スクロール位置から「章の位置 f」（-1=ヒーロー, 0..n-1=各章, 小数=章のあいだ）を計算し、背面の WebGL（scene3d.js）に渡す
      （スクロールの乗っ取りはしない）。3D の物体は画面に貼り付いた1つだけで、f に合わせて府省の物体どうしが変形する
   3. WebGL のときは天の川の帯が府省をつなぐ。使えないときは、ページを貫く1本の光の線（SVG）を描く
   4. 物体（3D はクリック判定に Raycaster、キーボードは透明ボタン）→ その府省の記事ビュー（hall.js）
   WebGL2 が使えない・three の読み込みに失敗・動きを減らす設定のときは、CSS の明朝文字のエンブレムで同じ操作ができる。 */

/* global Y */
import { initHall } from "./hall.js";
import { ministryIcon } from "./ministry-icons.js";

/* 2026-12：記事は1件ずつのページ（a/<id>.html）、府省の記事は一覧ページ（m/<id>.html）で読む。
   前のカードの輪のビューへのリンク（#a=… / #m=…）は、そのページへ移す */
{
  const h = location.hash;
  if (/^#a=./.test(h)) location.replace("/a/" + h.slice(3) + ".html");
  else if (/^#m=./.test(h)) location.replace("/m/" + h.slice(3) + ".html");
}


const html = document.documentElement;
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const isMobile = matchMedia("(max-width: 720px)").matches || matchMedia("(pointer: coarse)").matches;
const $ = (s, el = document) => el.querySelector(s);
const clamp01 = (v) => Math.max(0, Math.min(1, v));
const pad2 = (n) => String(n).padStart(2, "0");

/* ── ローディング：光のリングが 0→100 を数え、ロゴの位置へ縮んで畳まれる（1.5 秒以内） ── */
const loader = $("#loader");
const loaderStart = performance.now();
function finishLoader() {
  if (!loader) return Promise.resolve();
  if (reduced) { loader.remove(); return Promise.resolve(); }
  const num = $(".loader-num", loader);
  const ring = $(".loader-ring circle.on", loader);
  const total = 1050; // 数える時間（ms）
  return new Promise((resolve) => {
    const step = (t) => {
      const p = clamp01((t - loaderStart) / total);
      const e = 1 - Math.pow(1 - p, 3);
      if (num) num.textContent = String(Math.round(e * 100));
      if (ring) ring.style.strokeDashoffset = String(1 - e);
      if (p < 1) requestAnimationFrame(step);
      else fold().then(resolve);
    };
    requestAnimationFrame(step);
  });
}
function fold() {
  const box = $(".loader-box", loader);
  const logo = $(".site-logo");
  if (!box || !logo || !box.animate) { loader.remove(); return Promise.resolve(); }
  const a = box.getBoundingClientRect(), b = logo.getBoundingClientRect();
  const dx = b.left + b.width / 2 - (a.left + a.width / 2);
  const dy = b.top + b.height / 2 - (a.top + a.height / 2);
  const s = Math.max(0.06, b.height / a.height);
  const anim = box.animate(
    [{ transform: "none", opacity: 1 }, { transform: `translate(${dx}px, ${dy}px) scale(${s})`, opacity: 0.2 }],
    { duration: 380, easing: "cubic-bezier(.6,0,.3,1)", fill: "forwards" });
  loader.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 380, delay: 80, fill: "forwards" });
  return anim.finished.catch(() => {}).then(() => {
    loader.remove();
    logo.classList.add("is-arrived");
  });
}

/* ── 章の HTML ── */
function chapterHTML(s, i, n, items) {
  const latest = items.slice(0, 3).map((it) => `
      <li><time datetime="${Y.esc(it.date)}">${Y.fmtDate(it.date)}</time><a href="a/${encodeURIComponent(it.id)}.html">${Y.esc(it.title)}</a></li>`).join("");
  const id = Y.esc(s.id);
  // 物体はいつも同じ側（PC は右、スマホは上）。文章は PC は左、スマホは下
  return `
  <section class="chapter" id="ch-${id}" data-i="${i}" aria-labelledby="ch-${id}-title">
    <div class="ch-visual">
      <div class="ch-anchor">
        <a class="emblem-hit" href="m/${id}.html" aria-label="${Y.esc(s.name)}の記事一覧">
          <span class="emblem-fallback" aria-hidden="true">${ministryIcon(s.model) || `<span>${Y.esc(s.emblem || s.name.slice(0, 1))}</span>`}</span>
        </a>
      </div>
    </div>
    <div class="ch-text">
      <div class="ch-card reveal">
        <p class="ch-no"><b>${pad2(i + 1)}</b> / ${pad2(n)}</p>
        <h3 class="ch-name" id="ch-${id}-title"><a href="m/${id}.html">${Y.esc(s.name)}</a></h3>
        <p class="ch-count">記事 ${items.length}件${s.note ? `<span>${Y.esc(s.note)}</span>` : ""}</p>
        <ul class="ch-latest">${latest}</ul>
        <a class="ch-open" href="m/${id}.html">${Y.esc(s.name)}の記事一覧 <span aria-hidden="true">→</span></a>
      </div>
    </div>
  </section>`;
}

/* ── 新着ニュース（国の記事と地方の記事をまとめて、いちばん新しい公開日のものを先頭に） ── */
const FRESH_MIN = 6, FRESH_SHOW = 7; // 先頭の大きい1件＋6件
const jstDay = (t) => new Date(t + 9 * 3600e3).toISOString().slice(0, 10); // 日本時間の日付
function pickFresh(all) {
  const rows = all.map((it) => {
    const t = Date.parse(it.published_at || "");
    // published_at が無い記事は date（その日の日本時間 0 時）で数える
    const ts = Number.isNaN(t) ? Date.parse(it.date + "T00:00:00+09:00") || 0 : t;
    return { it, ts, day: Number.isNaN(t) ? it.date : jstDay(t) };
  });
  const day = rows.reduce((m, r) => (r.day > m ? r.day : m), "");
  const picked = rows.filter((r) => r.day === day);
  const sameDay = picked.length;
  if (picked.length < FRESH_MIN) {
    const rest = rows.filter((r) => r.day !== day)
      .sort((a, b) => b.ts - a.ts || b.it.date.localeCompare(a.it.date));
    picked.push(...rest.slice(0, FRESH_MIN - picked.length));
  }
  picked.sort((a, b) => Y.byDateDesc(a.it, b.it) || b.ts - a.ts);
  return { day, sameDay, items: picked.map((r) => r.it) };
}
/* 公開の時刻（published_at が無い記事は、その日の日本時間 0 時） */
const tsOf = (it) => { const t = Date.parse(it.published_at || ""); return Number.isNaN(t) ? Date.parse(it.date + "T00:00:00+09:00") || 0 : t; };
const V = window.YV || { prev: 0, isRead: () => false, paint: () => {} }; // visit.js（前回の訪問・読んだ記事）

let YOUTEN = {};
function freshHTML(it, i, srcMap, prefMap, isNew, lead) {
  const local = !!it.pref;
  const href = `a/${encodeURIComponent(it.id)}.html`; // 国も地方も、記事は1件ずつのページで読む
  const name = local ? `地方・${prefMap[it.pref]?.name || ""}` : srcMap[it.ministry]?.name || "";
  const p = Array.isArray(it.photos) && it.photos[0];
  // 先頭の1件（lead）は要点画像を大きく出す（図の文字が読めるように、切り取らず全体を）。要点画像が無いときは写真
  const img = !(lead && YOUTEN[it.id]) && p && p.src && p.ok_license === true && p.ok_people === true
    ? `<span class="fresh-ph"><img src="${Y.esc(p.src)}" alt="${Y.esc(p.alt)}" loading="lazy" decoding="async"${p.width && p.height ? ` width="${Number(p.width)}" height="${Number(p.height)}"` : ""}></span>`
    : YOUTEN[it.id] ? `<span class="fresh-ph fresh-zu"><img src="a/img/${encodeURIComponent(it.id)}-youten.webp" alt="" width="1600" height="900"${lead ? "" : ` loading="lazy"`} decoding="async" onerror="this.parentElement.remove()"></span>` : "";
  return `
      <li${lead ? ` class="fresh-lead"` : ""}${i >= FRESH_SHOW ? " hidden" : ""}><a class="fresh-card${V.isRead(it.id) ? " is-read" : ""}" href="${href}">${img}
        <span class="fresh-body">
          <span class="fresh-kicker">${V.isRead(it.id) ? `<span class="fresh-read">既読</span>` : isNew ? `<span class="fresh-badge">NEW</span>` : ""}${it.featured ? `<span class="fresh-star">★ 重要</span>` : ""}<time datetime="${Y.esc(it.date)}">${Y.fmtDate(it.date)}</time><span class="fresh-m">${Y.esc(name)}</span></span>
          <span class="fresh-headline">${Y.esc(it.title)}</span>
          <span class="fresh-sum">${Y.esc(it.summary)}</span>
        </span></a></li>`;
}

/* ── これからの予定（features.json の timeline。date は 2026-12-19 / 2026-12 / 2026-12-下旬 / 2027-春 など） ── */
const YOTEI_MAX = 6;
const PART = { "上旬": [1, 10], "中旬": [11, 20], "下旬": [21, 31], "末": [25, 31], "春": [3, 5], "夏": [6, 8], "秋": [9, 11], "冬": [12, 14] };
function yoteiRange(s) {
  const m = /^(\d{4})(?:-(\d{2}))?(?:-(\d{2}|上旬|中旬|下旬|末))?$/.exec(s || "") || /^(\d{4})-(春|夏|秋|冬)$/.exec(s || "");
  if (!m) return null;
  const y = +m[1];
  if (/^[春夏秋冬]$/.test(m[2] || "")) { const [a, b] = PART[m[2]]; return [Date.UTC(y, a - 1, 1), Date.UTC(y, b, 0), `${y}年${m[2]}ごろ`]; }
  if (!m[2]) return [Date.UTC(y, 0, 1), Date.UTC(y, 11, 31), `${y}年`];
  const mo = +m[2] - 1;
  if (!m[3]) return [Date.UTC(y, mo, 1), Date.UTC(y, mo + 1, 0), `${y}年${mo + 1}月中`];
  if (PART[m[3]]) { const [a, b] = PART[m[3]]; return [Date.UTC(y, mo, a), Math.min(Date.UTC(y, mo, b), Date.UTC(y, mo + 1, 0)), `${mo + 1}月${m[3]}`]; }
  const d = new Date(Date.UTC(y, mo, +m[3]));
  return [d.getTime(), d.getTime(), `${mo + 1}月${+m[3]}日（${"日月火水木金土"[d.getUTCDay()]}）`];
}
function renderYotei(features) {
  const now = new Date(Date.now() + 9 * 3600e3);
  const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  const rows = [];
  for (const f of features) {
    if (!f || !SAFE_SLUG.test(f.slug || "")) continue;
    for (const t of f.timeline || []) {
      const r = yoteiRange(t && t.date);
      if (!r || r[1] < today || !t.event) continue;
      rows.push({ start: r[0], label: r[2], fixed: t.fixed === true, event: t.event, slug: f.slug, ftitle: f.title || "" });
    }
  }
  // 同じ日の同じできごと（複数の特集に出てくる）は1つに
  const seen = new Set();
  const list = rows.sort((a, b) => a.start - b.start || (b.fixed - a.fixed))
    .filter((r) => { const k = r.label + r.event.slice(0, 18); if (seen.has(k)) return false; seen.add(k); return true; })
    .slice(0, YOTEI_MAX);
  if (!list.length) return;
  const cut = (s, n) => (s.length > n ? s.slice(0, n - 1) + "…" : s);
  $("#yotei-list").innerHTML = list.map((r) => `
      <li><a class="yotei-item" href="t/${encodeURIComponent(r.slug)}.html">
        <span class="yotei-date">${Y.esc(r.label)}${r.fixed ? "" : `<span class="yotei-plan">予定</span>`}</span>
        <span class="yotei-event">${Y.esc(cut(r.event, 64))}</span>
        <span class="yotei-f">特集：${Y.esc(cut(r.ftitle, 30))}</span>
      </a></li>`).join("");
  $("#yotei").hidden = false;
}

/* ── 特集の入口（data/features.json の最終更新が新しい順に最大3件。0件ならセクションごと隠したまま） ── */
const TOKUSHU_MAX = 3;
const SAFE_SLUG = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;
const ymd = (iso) => { const [y, m, d] = String(iso).slice(0, 10).split("-").map(Number); return `${y}年${m}月${d}日`; };
const tokushuUp = (f) => /^\d{4}-\d{2}-\d{2}/.test(String(f.updated_at || "")) ? f.updated_at : f.published_at;
function tokushuHTML(f) {
  const up = tokushuUp(f);
  return `
      <li><a class="fresh-card" href="t/${encodeURIComponent(f.slug)}.html">
        <span class="fresh-body">
          <span class="fresh-kicker"><span class="fresh-badge">特集</span><span>最終更新 <time datetime="${Y.esc(up)}">${ymd(up)}</time></span></span>
          <span class="fresh-headline">${Y.esc(f.title)}</span>
          <span class="fresh-sum">${Y.esc(f.lead)}</span>
        </span></a></li>`;
}
function renderTokushu(features) {
  const sec = $("#tokushu");
  if (!sec) return;
  const list = (Array.isArray(features) ? features : [])
    .filter((f) => f && typeof f.slug === "string" && typeof f.title === "string" && SAFE_SLUG.test(f.slug) && f.slug.toLowerCase() !== "index" && f.title && /^\d{4}-\d{2}-\d{2}/.test(f.published_at || ""))
    .sort((a, b) => String(tokushuUp(b)).localeCompare(String(tokushuUp(a))))
    .slice(0, TOKUSHU_MAX);
  if (!list.length) return;
  $("#tokushu-list").innerHTML = list.map(tokushuHTML).join("");
  sec.hidden = false;
}

/* ── 光の流れ（ページ全長を貫く1本の線） ── */
const flow = { svg: null, glow: null, core: null, spark: null, len: 0, samples: [] };
function buildFlow(chapterEls) {
  const svg = $("#flow");
  if (!svg) return;
  const main = $("main");
  const W = main.clientWidth, H = main.scrollHeight;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.style.height = H + "px";
  const mr = main.getBoundingClientRect();
  const top = mr.top + scrollY;
  const yOf = (el) => el.getBoundingClientRect().top - mr.top; // main の中での位置
  const pts = [];
  const hero = $("#hero");
  pts.push([W / 2, yOf(hero) + hero.offsetHeight * 0.74]);
  const side = Math.max(10, W * 0.06);
  // 新着のカードの上は横切らない（左の余白を通す）
  const fresh = $("#new");
  if (fresh && !fresh.hidden) pts.push([side, yOf(fresh) + fresh.offsetHeight * 0.5]);
  const tokushu = $("#tokushu");
  if (tokushu && !tokushu.hidden) pts.push([side, yOf(tokushu) + tokushu.offsetHeight * 0.5]);
  const head = $(".stream-head");
  if (head) pts.push([W / 2, yOf(head) + head.offsetHeight * 0.5]);
  for (const ch of chapterEls) {
    const r = $(".ch-anchor", ch).getBoundingClientRect();
    const cx = r.left + r.width / 2 - mr.left;
    // エンブレムが止まる高さ（章の頭からほぼ画面中央）で、ページ中央側の縁に流れ込む（文字の上は横切らない）
    // スマホはエンブレムの下に章の文章が重なるので、左の余白を通す
    const x = isMobile ? side : cx + Math.sign(W / 2 - cx) * r.width * 0.36;
    pts.push([x, yOf(ch) + Math.min(ch.offsetHeight * 0.5, innerHeight * (isMobile ? 0.3 : 0.5))]);
  }
  // 後半の見出しは中央に大きく置くので、線は左の余白を通す
  document.querySelectorAll(".later").forEach((sec) => pts.push([side, yOf(sec) + sec.offsetHeight * 0.5]));
  pts.push([side, H - 2]);
  // 縦向きの接線でつなぐ滑らかな曲線
  let d = `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
  for (let k = 1; k < pts.length; k++) {
    const [x0, y0] = pts[k - 1], [x1, y1] = pts[k];
    const my = (y1 - y0) * 0.5;
    d += ` C${x0.toFixed(1)},${(y0 + my).toFixed(1)} ${x1.toFixed(1)},${(y1 - my).toFixed(1)} ${x1.toFixed(1)},${y1.toFixed(1)}`;
  }
  flow.glow = $(".flow-glow", svg);
  flow.core = $(".flow-core", svg);
  flow.spark = $(".flow-spark", svg);
  flow.glow.setAttribute("d", d);
  flow.core.setAttribute("d", d);
  flow.len = flow.core.getTotalLength();
  flow.samples = [];
  for (let k = 0; k <= 240; k++) {
    const L = (k / 240) * flow.len;
    flow.samples.push([L, flow.core.getPointAtLength(L).y]);
  }
  for (const p of [flow.glow, flow.core]) p.style.strokeDasharray = `${flow.len} ${flow.len}`;
  flow.svg = svg;
  flow.top = top;
}
function drawFlow() {
  if (!flow.svg || !flow.len) return;
  const y = scrollY + innerHeight * 0.62 - flow.top;
  const s = flow.samples;
  let L = 0;
  if (y >= s[s.length - 1][1]) L = flow.len;
  else {
    for (let k = 1; k < s.length; k++) {
      if (s[k][1] >= y) {
        const [l0, y0] = s[k - 1], [l1, y1] = s[k];
        L = l0 + (l1 - l0) * clamp01((y - y0) / Math.max(1e-3, y1 - y0));
        break;
      }
    }
  }
  const off = String(flow.len - L);
  flow.glow.style.strokeDashoffset = off;
  flow.core.style.strokeDashoffset = off;
  if (L > 2 && L < flow.len - 2) {
    const p = flow.core.getPointAtLength(L);
    flow.spark.setAttribute("cx", p.x.toFixed(1));
    flow.spark.setAttribute("cy", p.y.toFixed(1));
    flow.spark.style.opacity = "1";
  } else flow.spark.style.opacity = "0";
}

/* ── ピンボケから焦点が合って現れる ── */
function setupReveal() {
  const els = document.querySelectorAll(".reveal");
  if (!("IntersectionObserver" in window)) { els.forEach((el) => el.classList.add("is-in")); return; }
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add("is-in"); io.unobserve(e.target); }
  }, { rootMargin: "0px 0px -12% 0px", threshold: 0.15 });
  els.forEach((el) => io.observe(el));
}

const USE_3D = false;

function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGL2RenderingContext && c.getContext("webgl2")); // three r170 は WebGL2 だけに対応
  } catch (e) { return false; }
}

/* ── 組み立て ── */
async function main() {
  const [sources, news, prefs, localNews, features, youten] = await Promise.all([
    Y.load("data/sources.json"), Y.load("data/news.json"),
    Y.load("data/prefectures.json").catch(() => []), Y.load("data/local_news.json").catch(() => []),
    Y.load("data/features.json").catch(() => []),
    Y.load("data/youten.json").catch(() => ({})), // 要点画像がある記事（写真が無い記事は、この図を小さく出す）
  ]);
  YOUTEN = youten && typeof youten === "object" ? youten : {};
  const srcMap = Object.fromEntries(sources.map((s) => [s.id, s]));
  const prefMap = Object.fromEntries((Array.isArray(prefs) ? prefs : []).map((p) => [p.id, p]));
  news.sort(Y.byDateDesc);
  const has = (n, id) => n.ministry === id || (n.also || []).includes(id);
  const itemsOf = (id) => news.filter((n) => has(n, id));
  const visible = Y.visible(sources);
  const chapters = visible.filter((s) => itemsOf(s.id).length);
  const quiet = visible.filter((s) => !itemsOf(s.id).length);

  // ヒーロー：重要（featured）の記事のうち、日付がいちばん新しい1件を「注目」として出す（新着の欄からは外す）
  const top = news.find((n) => n.featured) || news[0];
  const latest = $("#hero-latest");
  if (top && latest) {
    latest.innerHTML = `<span class="hero-latest-label">注目</span><a href="a/${encodeURIComponent(top.id)}.html">${Y.esc(top.title)}</a><span class="hero-latest-m">${Y.esc(srcMap[top.ministry]?.name || "")}</span>`;
    latest.hidden = false;
  }

  // 今日の日付（記事を出さない日もあるので、号数は付けない）
  {
    const now = new Date(Date.now() + 9 * 3600e3);
    const wd = "日月火水木金土"[now.getUTCDay()];
    const el = $("#hero-issue");
    if (el) {
      el.innerHTML = `<span>${now.getUTCFullYear()}年${now.getUTCMonth() + 1}月${now.getUTCDate()}日（${wd}）</span>`;
      el.hidden = false;
    }
  }

  // これからの予定（特集の予定表から、今日以降のものを近い順に）
  renderYotei(Array.isArray(features) ? features : []);

  // 新着ニュース（地方の記事は県が分かるものだけ）
  const freshSec = $("#new");
  const inHero = latest && top ? top.id : null; // 「注目」に出した記事は新着に重ねて出さない
  const fresh = pickFresh([
    ...news.filter((n) => n.id && n.date && n.title && n.id !== inHero),
    ...(Array.isArray(localNews) ? localNews : []).filter((n) => n && n.id && n.date && n.title && prefMap[n.pref]),
  ]);
  const freshMore = $("#new-more");
  if (fresh.items.length) {
    const [, m, d] = fresh.day.split("-").map(Number);
    const extra = fresh.items.length > fresh.sameDay ? "と最近の記事" : "";
    $("#new-meta").textContent = `${m}月${d}日に公開した記事${extra} · ${fresh.items.length}件`;
    // NEW の印：前に来たことがある人は「前回の訪問のあとに公開された記事」だけ。初めての人は最新の日の記事
    const isNew = (it) => (V.prev ? tsOf(it) > V.prev : true);
    $("#new-list").innerHTML = fresh.items.map((it, i) => freshHTML(it, i, srcMap, prefMap, isNew(it), i === 0)).join("");
    if (V.prev) {
      const all = [...news, ...(Array.isArray(localNews) ? localNews : [])];
      const n = all.filter((it) => it && it.id && tsOf(it) > V.prev).length;
      const p = new Date(V.prev + 9 * 3600e3);
      const when = `${p.getUTCMonth() + 1}月${p.getUTCDate()}日`;
      const since = $("#new-since");
      since.innerHTML = n
        ? `おかえりなさい。前回（${when}）から <b>${n}件</b> の記事が増えました`
        : `おかえりなさい。前回（${when}）から新しい記事はまだありません。下の「これからの予定」や特集もどうぞ`;
      since.hidden = false;
    }
    const rest = fresh.items.length - FRESH_SHOW;
    if (rest > 0) {
      freshMore.textContent = `新着をすべて見る（${fresh.items.length}件）`;
      freshMore.parentElement.hidden = false;
    }
  } else freshSec.hidden = true;

  // 特集の入口（新着のすぐ下。府省の流れ #stream より前なので、3D の変形の始まりは今までどおり #stream）
  renderTokushu(features);

  // 府省の章
  $("#stream-meta").textContent = `${chapters.length}の府省 · ${news.length}件の記事`;
  const box = $("#chapters");
  box.innerHTML = chapters.map((s, i) => chapterHTML(s, i, chapters.length, itemsOf(s.id))).join("");
  if (quiet.length) {
    $("#quiet").hidden = false;
    $("#quiet-list").innerHTML = quiet.map((s) => `<li>${Y.esc(s.name)}</li>`).join("");
  }
  const chapterEls = [...box.querySelectorAll(".chapter")];

  // 記事ビュー（Mirror Hall）
  let scene = null;
  const hall = initHall({
    sources, news, srcMap, order: chapters.map((s) => s.id),
    onToggle: (open) => { if (scene) scene.setPaused(open); },
  });
  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest("[data-m]");
    if (b && (b.classList.contains("emblem-hit") || b.classList.contains("ch-open"))) hall.openMinistry(b.dataset.m);
  });

  setupReveal();
  V.paint(); // 読んだ記事に「既読」の印

  /* スクロール → WebGL の状態 */
  const hero = $("#hero"), stream = $("#stream");
  // スクロール量 → 章の位置 f の対応表（[scrollY, f] の折れ線）。レイアウトが変わったら測り直す
  //   PC：章の中央が画面の中央に来たとき f = 章の番号（その前後 0.24 は形を止めて見せる。scene3d.js の HOLD）
  //   スマホ：物体が上・文章が下。カードが画面の下から出てくるときには形が落ち着いていて（f = k - 0.24）、
  //          カードが物体の上を通り過ぎたら（f = k + 0.24）次の府省へ変形する。変形はカードとカードのすき間で見える
  let knots = [], stage = null;
  function measure() {
    const pageY = (el) => el.getBoundingClientRect().top + scrollY;
    const vh = innerHeight;
    // 物体を置く場所（画面に固定）：PC は右の列の中央、スマホは上
    const header = $(".site-header");
    const hh = header ? header.offsetHeight : 0;
    const vis = chapterEls[0] && $(".ch-visual", chapterEls[0]);
    const anc = chapterEls[0] && $(".ch-anchor", chapterEls[0]);
    const size = anc ? anc.offsetWidth : Math.min(innerWidth, vh) * 0.5;
    if (isMobile) stage = { x: innerWidth / 2, y: hh + vh * 0.03 + size / 2, size: size * 0.95 };
    else {
      const r = vis ? vis.getBoundingClientRect() : { left: innerWidth / 2, width: innerWidth / 2 };
      stage = { x: r.left + r.width / 2, y: vh / 2 + hh / 2, size: size * 0.95 };
    }
    const k = [[pageY(hero) + hero.offsetHeight / 2 - vh / 2, -1]];
    // 新着・特集の欄はヒーローの続き（f = -1 のまま）。その分だけ後ろへずらしてから、府省の流れ（#stream）で物体が集まり始める
    const gap = pageY(stream) - (pageY(hero) + hero.offsetHeight);
    if (gap > 1) k.push([k[0][0] + gap, -1]);
    chapterEls.forEach((ch, i) => {
      if (isMobile) {
        const card = $(".ch-card", ch), top = pageY(card), bottom = top + card.offsetHeight;
        k.push([top - vh * 0.86, i - 0.24]);
        k.push([bottom - stage.y, i + 0.24]);
      } else k.push([pageY(ch) + ch.offsetHeight / 2 - vh / 2, i]);
    });
    const [ly, lf] = k[k.length - 1];
    k.push([ly + vh * 0.8, Math.floor(lf) + 1]);
    for (let j = 1; j < k.length; j++) k[j][0] = Math.max(k[j][0], k[j - 1][0] + 1); // 単調に
    knots = k;
  }
  function computeState() {
    const vh = innerHeight;
    const hr = hero.getBoundingClientRect();
    // ヒーローのカメラは新着の欄の終わりまで保ち、#stream が画面の上に来るまでに府省の構図へ移る（新着が無いときは今までどおり）
    const st = { hero: clamp01(stream.getBoundingClientRect().top / Math.max(1, hr.height)), f: -1, anchor: stage, end: 0 };
    const y = scrollY, k = knots;
    if (k.length > 1) {
      if (y <= k[0][0]) st.f = k[0][1];
      else if (y >= k[k.length - 1][0]) st.f = k[k.length - 1][1];
      else {
        for (let j = 1; j < k.length; j++) {
          if (y <= k[j][0]) { st.f = k[j - 1][1] + (k[j][1] - k[j - 1][1]) * clamp01((y - k[j - 1][0]) / (k[j][0] - k[j - 1][0])); break; }
        }
      }
    }
    const sb = stream.getBoundingClientRect().bottom;
    st.end = clamp01((vh * 0.5 - sb) / vh);
    return st;
  }

  let ticking = false;
  function onScroll() {
    // 3D への状態はスクロールのたびに直接渡す（rAF が間引かれる環境でも章の切り替えが遅れないように）
    if (scene) scene.update(computeState());
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => {
      ticking = false;
      drawFlow();
    });
  }
  addEventListener("scroll", onScroll, { passive: true });

  let resizeT = 0;
  const relayout = () => { measure(); buildFlow(chapterEls); onScroll(); };
  addEventListener("resize", () => { clearTimeout(resizeT); resizeT = setTimeout(relayout, 150); });
  relayout();
  // 新着をすべて見る：その場で残りを広げる（ページの長さが変わるので測り直す）
  freshMore.addEventListener("click", () => {
    $("#new-list").querySelectorAll("li[hidden]").forEach((li) => { li.hidden = false; });
    freshMore.setAttribute("aria-expanded", "true");
    freshMore.parentElement.hidden = true;
    $("#new-list li:nth-child(" + (FRESH_SHOW + 1) + ") a")?.focus({ preventScroll: true });
    relayout();
  });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(relayout);
  addEventListener("load", relayout);

  // ローディングを終える（データの用意ができたら。最大 1.5 秒）
  const loaded = finishLoader();

  /* WebGL（2026-12 の紙面デザインでトップの 3D は使わない。戻すときは USE_3D を true に） */
  if (USE_3D && !reduced && webglAvailable()) {
    try {
      const mod = await import("./scene3d.js");
      scene = mod.createScene({
        canvas: $("#scene"),
        chapters: chapters.map((s) => ({ id: s.id, name: s.name, model: s.model })),
        dprMax: isMobile ? 1.5 : 1.75,
        isMobile,
      });
      html.classList.add("webgl");
      html.classList.remove("no-webgl");
      relayout(); // WebGL 用のレイアウト（スマホはカードの間隔が広がる）で測り直して、状態を渡す
      setupPicking(scene, chapters, hall);
    } catch (e) {
      scene = null;
      html.classList.add("no-webgl");
    }
  } else {
    html.classList.add("no-webgl");
  }
  await loaded;
}

/* 3D の物体をホバー・クリック（Raycaster）。今表示している府省の記事ビューを開く。文字や操作部品の上では何もしない */
function setupPicking(scene, chapters, hall) {
  const blocked = (t) => t.closest && t.closest("a, button, input, .ch-card, .site-header, .hero-inner, .fresh, .tokushu, .later, footer, .hall");
  let hover = -1, pending = null;
  addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    pending = e;
    requestAnimationFrame(() => {
      if (!pending) return;
      const ev = pending;
      pending = null;
      const i = blocked(ev.target) || html.classList.contains("hall-open") ? -1 : scene.pick(ev.clientX, ev.clientY);
      if (i !== hover) {
        hover = i;
        scene.setHover(i);
        html.classList.toggle("emblem-hover", i >= 0);
      }
    });
  }, { passive: true });
  addEventListener("click", (e) => {
    if (e.defaultPrevented || blocked(e.target) || html.classList.contains("hall-open")) return;
    const i = scene.pick(e.clientX, e.clientY);
    if (i >= 0 && chapters[i]) hall.openMinistry(chapters[i].id);
  });
  // キーボードで透明ボタンにフォーカスしたときも光らせる
  document.addEventListener("focusin", (e) => {
    const b = e.target.closest && e.target.closest(".emblem-hit");
    const i = b ? Number(b.closest(".chapter").dataset.i) : -1;
    if (b || hover >= 0) { hover = i; scene.setHover(i); }
  });
}

main().catch((e) => {
  const box = $("#chapters");
  if (box) box.innerHTML = Y.empty(e.message);
  html.classList.add("no-webgl");
  if (loader) loader.remove();
});
