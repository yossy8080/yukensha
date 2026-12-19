/* 有権者 — 共通スクリプト
   データ: data/sources.json（府省の一覧）, data/news.json（公開済みの記事）
   記事の形: {id, date, ministry, also[], featured, tags[], title, summary, points[], source_url, source_title, site,
             explain[{q, a}]（任意・はじめての人向けの背景）, refs[{title, site, url}]（任意・背景の説明に使った公式ページ）,
             photos[{src, alt, credit, page_url, license, people, ok_license, ok_people, width?, height?}]（任意・写真。README の「写真」を参照）}
   地方の記事（data/local_news.json）は ministry / also の代わりに pref（都道府県id）/ pref_also[]。site は「〇〇県ホームページ」 */

const Y = (() => {
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  async function load(path) {
    const r = await fetch(path, { cache: "no-store" });
    if (!r.ok) throw new Error(path + " を読み込めませんでした");
    return r.json();
  }

  function fmtDate(iso) {
    const [y, m, d] = iso.split("-").map(Number);
    const w = "日月火水木金土"[new Date(y, m - 1, d).getDay()];
    return `${m}月${d}日（${w}）`;
  }

  function byDateDesc(a, b) {
    return b.date.localeCompare(a.date) || (b.featured === true) - (a.featured === true);
  }

  function sourceLine(it) {
    return `<p class="source">出典：<a href="${esc(it.source_url)}" target="_blank" rel="noopener">「${esc(it.source_title)}」（${esc(it.site)}）</a>をもとに有権者が要約して作成</p>`;
  }

  // 背景の説明に使った公式ページ
  function refsLine(it) {
    const refs = (it.refs || []).filter((r) => r && r.url);
    if (!refs.length) return "";
    const links = refs.map((r) => `<a href="${esc(r.url)}" target="_blank" rel="noopener">「${esc(r.title)}」（${esc(r.site)}）</a>`).join("、");
    return `<p class="source source-refs">背景の説明：${links}を参考に有権者が作成</p>`;
  }

  // 背景の説明（短い Q&A。すべての記事を、前提知識のない人が読む前提で書く）
  function explain(it) {
    const qa = (it.explain || []).filter((x) => x && (x.q || x.a));
    if (!qa.length) return "";
    return `<section class="explain" aria-label="背景の説明"><dl>${qa.map((x) => `<dt>${esc(x.q)}</dt><dd>${esc(x.a)}</dd>`).join("")}</dl></section>`;
  }

  // 地方の記事（pref 欄がある）は都道府県名と local.html?p=… へのリンク。srcMap はそのとき都道府県の表（data/prefectures.json）
  function ministryLabel(it, srcMap) {
    const local = !!it.pref;
    const ids = local ? [it.pref, ...(it.pref_also || [])] : [it.ministry, ...(it.also || [])];
    return ids.map((id) => {
      const s = srcMap[id];
      return s ? `<a class="kicker-ministry" href="${local ? "local.html?p=" : "ministries.html?m="}${esc(id)}">${esc(s.name)}</a>` : "";
    }).join("<span class='sep'>・</span>");
  }

  // 発言の引用（総理・官房長官の発言）
  function quotes(it) {
    if (!(it.quotes || []).length) return "";
    const who = [it.speaker, it.scene].filter(Boolean).map(esc).join("・");
    return `<figure class="quotes">${it.quotes.map((q) => `<blockquote>「${esc(q)}」</blockquote>`).join("")}${who ? `<figcaption>— ${who}</figcaption>` : ""}</figure>`;
  }

  // 写真を出してよいか：ライセンスを Roy が確認済み、かつ人物が写っていないか人物も確認済み
  // （確認が済んでいない写真は news.json に入っていても出さない）
  const photoOk = (p) => !!p && !!p.src && p.ok_license === true && (p.people === false || p.ok_people === true);

  // 写真1枚（説明文 alt・クレジット・出典ページへのリンク）
  function photo(p) {
    const w = Number(p.width) || 0, h = Number(p.height) || 0;
    const size = w && h ? ` width="${w}" height="${h}" style="aspect-ratio:${w}/${h}"` : "";
    const link = /^https?:\/\//.test(p.page_url || "") ? `（<a href="${esc(p.page_url)}" target="_blank" rel="noopener">出典ページ ↗</a>）` : "";
    const cap = esc(p.credit) + link;
    return `<figure class="photo"><img src="${esc(p.src)}" alt="${esc(p.alt)}" loading="lazy" decoding="async"${size}>${cap ? `<figcaption>${cap}</figcaption>` : ""}</figure>`;
  }

  // 1件の記事（大きい表示）
  function article(it, srcMap) {
    const pts = (it.points || []).map((p) => `<li>${esc(p)}</li>`).join("");
    const tags = (it.tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join("");
    const ex = explain(it);
    const ph = (Array.isArray(it.photos) ? it.photos : []).filter(photoOk).map(photo);
    return `
      <article class="item" id="${esc(it.id)}">
        <p class="kicker"><time datetime="${esc(it.date)}">${fmtDate(it.date)}</time>${ministryLabel(it, srcMap)}</p>
        <h3 class="headline">${esc(it.title)}</h3>
        ${ph[0] || ""}
        <p class="summary">${esc(it.summary)}</p>
        ${ex}${quotes(it)}
        ${pts ? `${ex ? `<p class="points-label" data-no-gloss>今回のポイント</p>` : ""}<ul class="points">${pts}</ul>` : ""}
        ${ph.slice(1).join("")}
        ${sourceLine(it)}${refsLine(it)}
        ${tags ? `<p class="tags">${tags}</p>` : ""}
      </article>`;
  }

  // 1行の記事（一覧用）
  function row(it, srcMap) {
    return `
      <li class="row">
        <time datetime="${esc(it.date)}">${fmtDate(it.date)}</time>
        <span class="row-ministry">${esc(srcMap[it.ministry]?.short || "")}</span>
        <a href="ministries.html?m=${esc(it.ministry)}#${esc(it.id)}">${esc(it.title)}</a>
      </li>`;
  }

  function empty(msg) {
    return `<p class="empty">${esc(msg)}</p>`;
  }

  function markNav() {
    const page = location.pathname.split("/").pop() || "index.html";
    document.querySelectorAll(".nav a").forEach((a) => {
      if (a.getAttribute("href") === page) a.setAttribute("aria-current", "page");
    });
    const today = new Date();
    const el = document.querySelector("[data-today]");
    if (el) el.textContent = `${today.getFullYear()}年${today.getMonth() + 1}月${today.getDate()}日`;
  }

  const visible = (sources) => sources.filter((s) => !s.hidden);

  // オピニオン（今週の論点など）
  function opinion(p, byId, srcMap) {
    const topics = (p.topics || []).map((t, i) => {
      const rel = (t.article_ids || []).map((id) => byId[id]).filter(Boolean)
        .map((n) => `<li><time>${fmtDate(n.date)}</time> <a href="ministries.html?m=${esc(n.ministry)}#${esc(n.id)}">${esc(n.title)}</a> <span class="row-ministry">${esc(srcMap[n.ministry]?.short || "")}</span></li>`).join("");
      return `<section class="topic"><h4><span class="topic-n">${i + 1}</span>${esc(t.name)}${t.count ? `<small>関連の発表 ${esc(t.count)}件</small>` : ""}</h4>
        <p>${esc(t.summary || "")}</p>${rel ? `<ul class="topic-rel">${rel}</ul>` : ""}</section>`;
    }).join("");
    const body = (p.body || []).map((x) => `<p>${esc(x)}</p>`).join("");
    return `<article class="item opinion" id="${esc(p.id)}">
      <p class="kicker"><span class="kicker-ministry">${esc(p.kind || "オピニオン")}</span><time datetime="${esc(p.date)}">${fmtDate(p.date)}</time>${p.period ? `<span>対象：${esc(p.period)}</span>` : ""}</p>
      <h3 class="headline">${esc(p.title)}</h3>
      ${p.lead ? `<p class="summary">${esc(p.lead)}</p>` : ""}
      ${topics}
      ${body ? `<div class="op-body"><h4>編集部メモ</h4>${body}</div>` : ""}
      <p class="source">${esc(p.author || "有権者編集部")}</p>
    </article>`;
  }

  // 要点画像（data/youten.json にある記事だけ。画像は tools/build_youten.py が作る a/img/<id>-youten.webp）。
  // youten.json は1回だけ読む（無い・読めないときは何も出さない）。記事のページ（a/）と同じ figure を見出しのすぐ下に入れる
  let youtenData = null;
  const loadYouten = () => youtenData || (youtenData = load("data/youten.json").catch(() => ({})));
  async function addYouten(root, it) {
    const map = await loadYouten();
    if (!map || !Object.prototype.hasOwnProperty.call(map, it.id)) return;
    const art = root.querySelector("article.item");
    const h = art && art.id === it.id && !art.querySelector(".youten") && art.querySelector(".headline");
    if (!h) return; // 読み込みのあいだにほかの記事に移った
    const src = `/a/img/${encodeURIComponent(it.id)}-youten.webp`;
    h.insertAdjacentHTML("afterend", `<figure class="youten"><a href="${esc(src)}"><img src="${esc(src)}" width="1600" height="900" alt="${esc(it.summary)}" loading="eager" decoding="async"></a><figcaption>この記事の要点（タップで拡大）</figcaption></figure>`);
    const fig = h.nextElementSibling;
    fig.querySelector("img").addEventListener("error", () => fig.remove()); // 画像がまだ無いとき
  }

  return { esc, load, fmtDate, byDateDesc, article, row, empty, markNav, quotes, visible, opinion, photoOk, loadYouten, addYouten };
})();

document.addEventListener("DOMContentLoaded", Y.markNav);
