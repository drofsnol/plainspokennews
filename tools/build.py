#!/usr/bin/env python3
"""Build the Plain Spoken News site from content/ into static pages.

Run from the repo root:  python3 tools/build.py

Content:
  content/articles/<id>.html  one file per article. First lines are a meta block:
        <!--meta
        {"id": "...", "headline": "...", "category": "Congress", "date": "2026-12-07",
         "dek": "One-sentence summary.", "byline": "Plain Spoken News · Dec. 7, 2026",
         "time": "14:30", "card": "cards/<id>.png"}
        date and time are when it was first published (Central time); card is optional.
        -->
        then the article body HTML (paragraphs, <h3> sections, tables, Sources list).
        Link to another article with {{url:<id>}}.
        Optional "background": ["<explainer id>", ...] adds a box linking those explainers.
  content/explainers/<id>.html  one file per background explainer (the section named by SECTION below). Meta block:
        {"id": "...", "title": "How a government shutdown works", "subject": "Congress",
         "dek": "One-sentence summary.", "reviewed": "2026-12-08"}
        then the body, like an article. Link to an explainer with {{explainer:<id>}}.
  content/front.html   the front-page lead block. Its meta block names the lead: {"lead": "<id>"}.
                       Use {{url:<id>}} for links to articles.
  content/about.html   the About page body.
  content/privacy.html, content/terms.html   the Privacy policy and Terms of use bodies (same format as About).

Output (all generated, do not edit by hand):
  index.html                     front page: lead block + six newest other stories
  stories/index.html             every article, newest first, grouped by month, with topic links
  topics/<topic>/index.html      one page per category
  about/index.html, privacy/index.html, terms/index.html
  <SECTION_SLUG>/index.html      every explainer, grouped by subject
  <SECTION_SLUG>/<id>/index.html one page per explainer, listing the stories that use it
  <yyyy>/<mm>/<id>/index.html    one page per article, with share-preview tags
  sitemap.xml, robots.txt, feed.xml, assets/search.json (for the search bar)
Old links like /#<id> are forwarded to the article page by a script on the front page.
"""
import datetime as dt, hashlib, html, json, pathlib, re, sys
from email.utils import format_datetime
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://plainspokennews.com"
NAME = "Plain Spoken News"
TAG = "Say what we mean. Mean what we say."
ABOUT_LINE = "News from every side, plainly spoken."
TZ = ZoneInfo("America/Chicago")
SECTION = "Plainly put"          # name of the explainers section (nav, page titles, labels)
SECTION_SLUG = "plainly-put"     # its address: /plainly-put/
MONTHS = ["Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]

def fail(msg):
    print("BUILD ERROR:", msg, file=sys.stderr); sys.exit(1)

def read_meta(path):
    text = path.read_text()
    m = re.match(r"<!--meta\s*(\{.*?\})\s*-->\s*", text, re.S)
    if not m: fail(f"{path} has no <!--meta {{...}} --> block at the top")
    try: meta = json.loads(m.group(1))
    except json.JSONDecodeError as e: fail(f"{path} meta is not valid JSON: {e}")
    return meta, text[m.end():]

def asset(rel):
    """Asset URL with a content hash, so browsers fetch the new file as soon as it changes."""
    return f"/{rel}?v=" + hashlib.sha1((ROOT / rel).read_bytes()).hexdigest()[:8]

def short_date(d): return f"{MONTHS[d.month-1]} {d.day}"
def esc(s): return html.escape(str(s), quote=True)

def load_articles():
    arts = []
    for p in sorted((ROOT / "content/articles").glob("*.html")):
        meta, body = read_meta(p)
        for k in ("id", "headline", "category", "date", "dek", "byline"):
            if not meta.get(k): fail(f"{p.name}: meta is missing '{k}'")
        if meta["id"] != p.stem: fail(f"{p.name}: meta id '{meta['id']}' must match the file name")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", meta["id"]): fail(f"{p.name}: id must be lowercase words joined by hyphens")
        try: meta["d"] = dt.date.fromisoformat(meta["date"])
        except ValueError: fail(f"{p.name}: date must look like 2026-12-07")
        if meta.get("card") and not (ROOT / meta["card"]).exists(): fail(f"{p.name}: card file {meta['card']} not found")
        meta["path"] = f"/{meta['d'].year}/{meta['d'].month:02d}/{meta['id']}/"
        meta["body"] = body
        meta["mtime"] = p.stat().st_mtime
        arts.append(meta)
    # newest first: by date, then by most recently edited file
    arts.sort(key=lambda a: (a["d"], a.get("time", "00:00"), a["mtime"]), reverse=True)
    return arts

def long_date(d): return f"{MONTHS[d.month-1]} {d.day}, {d.year}"

def load_explainers():
    exps = []
    folder = ROOT / "content/explainers"
    for p in sorted(folder.glob("*.html")) if folder.exists() else []:
        meta, body = read_meta(p)
        for k in ("id", "title", "subject", "dek", "reviewed"):
            if not meta.get(k): fail(f"explainers/{p.name}: meta is missing '{k}'")
        if meta["id"] != p.stem: fail(f"explainers/{p.name}: meta id '{meta['id']}' must match the file name")
        try: meta["d"] = dt.date.fromisoformat(meta["reviewed"])
        except ValueError: fail(f"explainers/{p.name}: reviewed must look like 2026-12-08")
        meta["path"] = f"/{SECTION_SLUG}/{meta['id']}/"
        meta["body"] = body
        exps.append(meta)
    exps.sort(key=lambda e: (e["subject"], e["title"]))
    return exps

def fill_explainers(text, ex_by_id, where):
    def rep(m):
        i = m.group(1)
        if i not in ex_by_id: fail(f"{where}: {{{{explainer:{i}}}}} points to an explainer that doesn't exist")
        return ex_by_id[i]["path"]
    return re.sub(r"\{\{explainer:([a-z0-9-]+)\}\}", rep, text)

def background_box(ids, ex_by_id, where):
    if not ids: return ""
    items = []
    for i in ids:
        if i not in ex_by_id: fail(f"{where}: background '{i}' is not an explainer id")
        e = ex_by_id[i]
        items.append(f'<li><a href="{e["path"]}">{esc(e["title"])}</a><span>{esc(e["dek"])}</span></li>')
    return f'<aside class="bg" aria-label="{SECTION}"><p class="label sans">{SECTION}</p><ul>{"".join(items)}</ul></aside>\n'

def fill_urls(text, by_id, where):
    def rep(m):
        i = m.group(1)
        if i not in by_id: fail(f"{where}: {{{{url:{i}}}}} points to an article that doesn't exist")
        return by_id[i]["path"]
    out = re.sub(r"\{\{url:([a-z0-9-]+)\}\}", rep, text)
    for bad in re.findall(r'href="#([a-z0-9-]+)"', out):
        fail(f"{where}: link href=\"#{bad}\" is the old style; use {{{{url:{bad}}}}}")
    return out

def page(title, body, *, active="", desc=ABOUT_LINE, url="/", image="/assets/share.png", og_type="website", extra_head=""):
    today = dt.datetime.now(TZ)
    dateline = today.strftime("%A, ") + f"{today.strftime('%B')} {today.day}, {today.year}"
    nav = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if key == active else ""}>{label}</a>'
        for key, href, label in (("front", "/", "Front page"), ("stories", "/stories/", "All stories"), ("explainers", f"/{SECTION_SLUG}/", SECTION), ("about", "/about/", "About us")))
    full_title = title if title == NAME else f"{title} | {NAME}"
    plate_tag = "h1" if active == "front" else "div"   # the front page's only h1 is the nameplate
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}{url}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}{url}">
<meta property="og:image" content="{SITE}{image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="/feed.xml">
<link rel="preload" href="/assets/fonts/newsreader-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{asset('assets/site.css')}">
<script>try{{const t=localStorage.getItem('theme');if(t)document.documentElement.dataset.theme=t;}}catch(e){{}}</script>
<script src="{asset('assets/site.js')}" defer></script>
{extra_head}</head>
<body>
<a class="skip sans" href="#main">Skip to main content</a>
<div class="mini sans" inert><div class="wrap"><a class="mini-name" href="/">{NAME}</a><nav aria-label="Quick links">{nav}</nav><button type="button" class="mini-search" aria-label="Search stories">Search</button></div></div>
<header class="wrap">
<div class="top sans"><span id="today">{dateline}</span><button type="button" class="theme sans" id="theme" aria-label="Switch to dark mode">Dark mode</button></div>
<div class="plate"><a href="/"><{plate_tag} class="h1">{NAME}</{plate_tag}></a><p>{TAG}</p></div>
<div class="dbl"></div>
<nav class="sans" aria-label="Main">{nav}</nav>
<form class="search sans" role="search" action="/stories/" onsubmit="return false">
<label for="q" class="vh">Search stories</label>
<input id="q" type="search" placeholder="Search stories" autocomplete="off" aria-controls="results">
<ul id="results" class="results" hidden></ul>
<p id="search-status" class="vh" aria-live="polite"></p>
</form>
</header>
<main class="wrap" id="main" tabindex="-1">
{body}
</main>
<footer><div class="wrap sans"><p class="legal">© {today.year} {NAME} · <a href="/privacy/">Privacy</a> · <a href="/terms/">Terms</a> · <a href="/about/#corrections">Corrections</a></p>
<details class="contact"><summary>Contact us</summary>
<ul>
<li><a href="https://facebook.com/PlainSpokenNews">Facebook</a></li>
<li><a href="https://instagram.com/plainspokennews">Instagram</a></li>
<li><a href="mailto:plainspokennews@gmail.com">plainspokennews@gmail.com</a></li>
</ul></details></div></footer>
<script>{{const d=new Date();document.getElementById('today').textContent=d.toLocaleDateString('en-US',{{weekday:'long',month:'long',day:'numeric',year:'numeric'}});}}</script>
</body>
</html>
"""

def slug(text): return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")

def topic_bar(topics, current=""):
    links = "".join(
        f'<a href="/topics/{slug(t)}/"{" aria-current=\"page\"" if t == current else ""}>{esc(t)} <span>{len(items)}</span></a>'
        for t, items in topics)
    all_link = f'<a href="/stories/"{" aria-current=\"page\"" if not current else ""}>All <span>{sum(len(i) for _, i in topics)}</span></a>'
    return f'<nav class="topics sans" aria-label="Topics">{all_link}{links}</nav>'

def by_month(arts):
    out, cur = [], None
    for a in arts:
        m = f"{a['d'].strftime('%B')} {a['d'].year}"
        if m != cur:
            if cur: out.append("</ol>")
            out.append(f'<h2 class="month sans">{m}</h2>\n<ol>'); cur = m
        out.append(f"<li>{card_link(a)}</li>")
    if cur: out.append("</ol>")
    return "\n".join(out)

def card_link(a, tag="a"):
    return (f'<a href="{a["path"]}"><span class="label sans">{esc(a["category"])} · {short_date(a["d"])}</span>'
            f'<h3>{esc(a["headline"])}</h3><p>{esc(a["dek"])}</p></a>')

def section_heads(body):
    """Body files use <h3> for section heads; on the page they sit right under the h1, so make them h2."""
    return re.sub(r"<(/?)h3\b", r"<\1h2", body)

def write(rel, text):
    p = ROOT / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)

def main():
    arts = load_articles()
    if not arts: fail("no articles in content/articles")
    by_id = {a["id"]: a for a in arts}
    if len(by_id) != len(arts): fail("two articles share an id")
    exps = load_explainers()
    ex_by_id = {e["id"]: e for e in exps}
    if len(ex_by_id) != len(exps): fail("two explainers share an id")

    # article pages
    for a in arts:
        same = [o for o in arts if o["id"] != a["id"] and o["category"] == a["category"]]
        others = (same + [o for o in arts if o["id"] != a["id"] and o not in same])[:3]
        more_label = f"More on {esc(a['category'])}" if same else "More stories"
        body = section_heads(fill_explainers(fill_urls(a["body"], by_id, a["id"]), ex_by_id, a["id"]))
        bg = background_box(a.get("background", []), ex_by_id, a["id"])
        more = "".join(card_link(o) for o in others)
        img = "/" + a["card"] if a.get("card") else "/assets/share.png"
        ld = json.dumps({"@context": "https://schema.org", "@type": "NewsArticle", "headline": a["headline"],
                         "datePublished": a["date"], "description": a["dek"], "image": [SITE + img],
                         "publisher": {"@type": "Organization", "name": NAME}}, ensure_ascii=False)
        html_body = f"""<article class="story">
<p class="label sans"><a href="/topics/{slug(a["category"])}/">{esc(a["category"])}</a></p>
<h1 class="h2">{esc(a["headline"])}</h1>
<p class="by sans">{esc(a["byline"])}</p>
{bg}{body}
</article>
<section class="morelist after">
<p class="label sans">{more_label}</p>
<div class="grid3">{more}</div>
<p><a class="more sans" href="/topics/{slug(a["category"])}/">Everything on {esc(a["category"])}</a> · <a class="more sans" href="/stories/">All stories</a></p>
</section>"""
        write(a["path"].strip("/") + "/index.html",
              page(a["headline"], html_body, desc=a["dek"], url=a["path"], image=img, og_type="article",
                   extra_head=f'<meta property="article:published_time" content="{a["date"]}">\n<script type="application/ld+json">{ld}</script>\n'))

    # explainers
    for e in exps:
        body = section_heads(fill_explainers(fill_urls(e["body"], by_id, e["id"]), ex_by_id, e["id"]))
        used = [a for a in arts if e["id"] in a.get("background", [])]
        uses = (f'<section class="uses"><p class="label sans">Stories that use this</p><ul>' +
                "".join(f'<li><a href="{a["path"]}">{esc(a["headline"])}</a> <span class="sans">{short_date(a["d"])}</span></li>' for a in used) +
                "</ul></section>") if used else ""
        ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": e["title"], "dateModified": e["reviewed"],
                         "description": e["dek"], "publisher": {"@type": "Organization", "name": NAME}}, ensure_ascii=False)
        write(e["path"].strip("/") + "/index.html", page(e["title"], f"""<article class="story explainer">
<p class="label sans"><a href="/{SECTION_SLUG}/">{SECTION}</a> · {esc(e["subject"])}</p>
<h1 class="h2">{esc(e["title"])}</h1>
<p class="deck">{esc(e["dek"])}</p>
<p class="by sans">Plain Spoken News · Last reviewed {long_date(e["d"])}</p>
{body}
{uses}
</article>""", active="explainers", desc=e["dek"], url=e["path"], og_type="article",
            extra_head=f'<script type="application/ld+json">{ld}</script>\n'))
    groups = {}
    for e in exps: groups.setdefault(e["subject"], []).append(e)
    sections = "\n".join(f'<h2 class="label sans">{esc(sub)}</h2>\n<ol>\n' +
        "\n".join(f'<li><a href="{e["path"]}"><h3>{esc(e["title"])}</h3><p>{esc(e["dek"])}</p></a></li>' for e in es) + "\n</ol>"
        for sub, es in sorted(groups.items()))
    if exps:
        write(f"{SECTION_SLUG}/index.html", page(SECTION, f'<section class="arch exps">\n<h1 class="h2">{SECTION}</h1>\n'
            f'<p class="note">The background behind stories that keep coming up: how things work, in plain words. We review each one when the news touches it.</p>\n{sections}\n</section>',
            active="explainers", url=f"/{SECTION_SLUG}/", desc="Plain-spoken background on how government, courts and the economy work."))

    # front page
    fmeta, front = read_meta(ROOT / "content/front.html")
    lead = fmeta.get("lead")
    if lead not in by_id: fail(f"content/front.html: lead '{lead}' is not an article id")
    front = fill_urls(front, by_id, "content/front.html")
    rest = [a for a in arts if a["id"] != lead][:6]
    redirects = {a["id"]: a["path"] for a in arts}
    redirects.update({"stories": "/stories/", "how-we-work": "/about/"})
    fwd = ("<script>{const r=" + json.dumps(redirects) +
           ";const go=()=>{const h=location.hash.slice(1);if(r[h])location.replace(r[h]);};go();addEventListener('hashchange',go);}</script>\n")
    front_body = f"""{front}
<div class="morelist">
<p class="label sans">More stories</p>
<div class="grid3">
{chr(10).join(card_link(a) for a in rest)}
</div>
<p><a class="more sans" href="/stories/">All stories</a></p>
</div>"""
    write("index.html", page(NAME, front_body, active="front", extra_head=fwd))

    # all stories
    groups = {}
    for a in arts: groups.setdefault(a["category"], []).append(a)
    topics = sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    if len({slug(t) for t, _ in topics}) != len(topics): fail("two categories make the same topic address")
    write("stories/index.html", page("All stories", f'<section class="arch">\n<h1 class="h2">All stories</h1>\n<p class="note">{len(arts)} stories, newest first. Pick a topic to narrow the list.</p>\n{topic_bar(topics)}\n{by_month(arts)}\n</section>',
                                     active="stories", url="/stories/", desc="Every Plain Spoken News story, newest first, by topic and month."))
    for t, items in topics:
        n = len(items)
        write(f"topics/{slug(t)}/index.html", page(t, f'<section class="arch">\n<p class="label sans"><a href="/stories/">All stories</a></p>\n<h1 class="h2">{esc(t)}</h1>\n<p class="note">{n} {"story" if n == 1 else "stories"}, newest first.</p>\n{topic_bar(topics, t)}\n{by_month(items)}\n</section>',
                                                  active="stories", url=f"/topics/{slug(t)}/", desc=f"Plain Spoken News coverage of {t}, newest first."))

    # about
    about = (ROOT / "content/about.html").read_text()
    about = section_heads(re.sub(r"<h2>(.*?)</h2>", r'<h1 class="h2">\1</h1>', about, count=1))
    write("about/index.html", page("About", f'<section class="about">\n{about}</section>', active="about", url="/about/",
                                   desc="How Plain Spoken News reports: several outlets, left, right and in between, in plain words."))

    # privacy policy and terms of use: plain pages, same layout as About
    for key, title, desc in (("privacy", "Privacy policy", "What Plain Spoken News collects about visitors (very little) and why."),
                             ("terms", "Terms of use", "The plain-language terms for reading and sharing Plain Spoken News.")):
        text = (ROOT / f"content/{key}.html").read_text()
        text = section_heads(re.sub(r"<h2>(.*?)</h2>", r'<h1 class="h2">\1</h1>', text, count=1))
        write(f"{key}/index.html", page(title, f'<section class="about">\n{text}</section>', url=f"/{key}/", desc=desc))

    # search index: headline, summary, category, date and plain body text of every article
    def plain(t): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"\{\{(url|explainer):[a-z0-9-]+\}\}", "", t)))).strip()
    write("assets/search.json", json.dumps([{"u": a["path"], "h": a["headline"], "d": a["dek"], "c": a["category"],
        "t": f"{short_date(a['d'])}, {a['d'].year}", "b": plain(a["body"])} for a in arts] +
        [{"u": e["path"], "h": e["title"], "d": e["dek"], "c": SECTION, "t": f"Reviewed {short_date(e['d'])}", "b": plain(e["body"])} for e in exps],
        ensure_ascii=False))

    # sitemap, robots, feed
    urls = (["/", "/stories/"] + ([f"/{SECTION_SLUG}/"] if exps else []) + ["/about/", "/privacy/", "/terms/"] + [f"/topics/{slug(t)}/" for t, _ in topics]
            + [a["path"] for a in arts] + [e["path"] for e in exps])
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
          "".join(f"<url><loc>{SITE}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    items = "".join(
        f"<item><title>{esc(a['headline'])}</title><link>{SITE}{a['path']}</link><guid>{SITE}{a['path']}</guid>"
        f"<pubDate>{format_datetime(dt.datetime.combine(a['d'], dt.time.fromisoformat(a.get('time', '06:00')), TZ))}</pubDate><description>{esc(a['dek'])}</description></item>\n"
        for a in arts[:30])
    write("feed.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{NAME}</title><link>{SITE}/</link>'
          f"<description>{ABOUT_LINE}</description>\n{items}</channel></rss>\n")
    print(f"Built {len(arts)} articles, {len(exps)} explainers. Lead: {lead}. Newest: {arts[0]['id']}")

if __name__ == "__main__":
    main()
