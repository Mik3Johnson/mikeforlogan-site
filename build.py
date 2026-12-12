#!/usr/bin/env python3
"""Builds mikeforlogan.com into dist/. Standard library only.

Edit content in (or in the Pages CMS editor):
  src/site.json        campaign name, contact info, links, "Paid for by" line
  src/record.json      accomplishments ("My record")
  src/priorities.json  priorities
  src/faq.json         common questions (also used for Google and AI search)
  src/votes.json       recent council votes (only "published" ones show; MFL_DRAFTS=1 shows drafts)
  src/about.md         About page text
  src/updates/*.md     council updates / news posts (one file each)
  img/                 photos
"""
import html, json, os, re, shutil
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
DIST = os.path.join(ROOT, "dist")
J = lambda n: json.load(open(os.path.join(SRC, n), encoding="utf-8"))
SITE, RECORD, PRIORITIES, FAQ = J("site.json"), J("record.json"), J("priorities.json"), J("faq.json")
VOTES = J("votes.json") if os.path.exists(os.path.join(SRC, "votes.json")) else {"intro": "", "items": []}
SHOW_DRAFTS = os.environ.get("MFL_DRAFTS") == "1"
VOTE_ALL = sorted([v for v in VOTES["items"] if v.get("published") or SHOW_DRAFTS], key=lambda v: v["date"], reverse=True)
VOTE_ITEMS = VOTE_ALL[:int(VOTES.get("show") or 10)]
PHOTOS = J("photos.json") if os.path.exists(os.path.join(SRC, "photos.json")) else {"items": []}
BASE = SITE["url"].rstrip("/")
# Campaign mode: turn on in Pages CMS (Campaign info) when Mike files to run.
CM = bool(SITE.get("campaign_mode"))
STATUS = SITE["status_line"] if CM else SITE.get("status_line_off", SITE["status_line"])
DESC = SITE["description"] if CM else SITE.get("description_off", SITE["description"])
FAQ_ITEMS = [dict(q, a=q["a"] if CM else (q.get("a_off") or q["a"])) for q in FAQ["items"] if CM or not q.get("campaign_only")]
GI_LABEL = "Get Involved" if CM else "Stay in Touch"
TODAY = date.today().isoformat()
YEAR = date.today().year


def esc(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- tiny markdown + front matter
def inline_md(t):
    t = esc(t).replace("&#x27;", "'").replace("&quot;", '"')
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', r'<a href="\2">\1</a>', t)
    return t


def markdown(md):
    out, blocks = [], re.split(r"\n\s*\n", md.strip().replace("\r\n", "\n"))
    for b in blocks:
        b = b.strip()
        m = re.match(r"(#{2,3}) (.*)", b)
        if m:
            out.append(f"<h{len(m.group(1))}>{inline_md(m.group(2))}</h{len(m.group(1))}>"); continue
        m = re.match(r'!\[([^\]]*)\]\(([^)\s]+)\)$', b)
        if m:
            out.append(f'<figure>{img(m.group(2), m.group(1))}</figure>'); continue
        lines = b.split("\n")
        if all(re.match(r"\s*([-*]|\d+\.) ", l) for l in lines):
            tag = "ol" if lines[0].strip()[0].isdigit() else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline_md(re.sub(r'^\s*([-*]|\d+\.) ', '', l))}</li>" for l in lines) + f"</{tag}>"); continue
        if b.startswith(">"):
            out.append("<blockquote>" + inline_md(" ".join(l.lstrip("> ") for l in lines)) + "</blockquote>"); continue
        out.append(f"<p>{inline_md(' '.join(lines))}</p>")
    return "\n".join(out)


def front_matter(text):
    text = text.replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        return {}, text
    meta, lines, i = {}, m.group(1).splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if ":" not in line or line.startswith((" ", "\t")):
            i += 1; continue
        k, v = [x.strip() for x in line.split(":", 1)]
        if v[:1] in (">", "|"):
            block = []; i += 1
            while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                block.append(lines[i].strip()); i += 1
            meta[k] = " ".join(x for x in block if x); continue
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        meta[k] = v; i += 1
    return meta, m.group(2)


def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


# ---------------------------------------------------------------- images
def img(src, alt, cls="", eager=False):
    """Real <img> if the file exists, otherwise a labeled placeholder (so the site builds before photos arrive)."""
    path = os.path.join(ROOT, src.lstrip("/"))
    if not os.path.exists(path):
        return f'<div class="ph {cls}" role="img" aria-label="{esc(alt)}">Photo coming: {esc(alt)}</div>'
    dims = ""
    try:
        from struct import unpack
        with open(path, "rb") as f:
            data = f.read(65536)
        if data[:4] == b"RIFF" and data[12:16] == b"VP8X":
            w, h = 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little"); dims = f' width="{w}" height="{h}"'
        elif data[:2] == b"\xff\xd8":
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF: break
                mk, ln = data[i + 1], unpack(">H", data[i + 2:i + 4])[0]
                if mk in (0xC0, 0xC1, 0xC2):
                    h, w = unpack(">HH", data[i + 5:i + 9]); dims = f' width="{w}" height="{h}"'; break
                i += 2 + ln
    except Exception:
        pass
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    c = f' class="{cls}"' if cls else ""
    return f'<img src="{src}" alt="{esc(alt)}"{dims}{c} {load} decoding="async">'


# ---------------------------------------------------------------- structured data
def person():
    return {
        "@type": "Person", "@id": BASE + "/#mike", "name": "Mike Johnson",
        "url": BASE + "/", "image": BASE + SITE["image"], "email": SITE["council_email"],
        "jobTitle": "Member, Logan Municipal Council",
        "description": DESC,
        "memberOf": {"@type": "GovernmentOrganization", "name": "Logan Municipal Council",
                     "url": "https://www.loganutah.gov/government/city_council/index.php",
                     "parentOrganization": {"@type": "GovernmentOrganization", "name": "City of Logan, Utah"}},
        "hasOccupation": [
            {"@type": "Occupation", "name": "City Council Member", "occupationLocation": {"@type": "City", "name": "Logan, Utah"}},
            {"@type": "Occupation", "name": "Small business owner (photographer and videographer)"}],
        "worksFor": {"@type": "LocalBusiness", "name": "Mike Johnson Photo + Video", "url": "https://www.mikejohnsonphoto.com"},
        "alumniOf": {"@type": "CollegeOrUniversity", "name": "Utah State University"},
        "homeLocation": {"@type": "City", "name": "Logan, Utah"},
        "knowsAbout": [p["title"] for p in PRIORITIES["items"]],
        "sameAs": SITE["same_as"],
    }


def org():
    return {"@type": "Organization", "@id": BASE + "/#campaign", "name": SITE["name"], "url": BASE + "/",
            "email": SITE["email"], "telephone": SITE["phone_e164"], "logo": BASE + "/favicon.svg",
            "founder": {"@id": BASE + "/#mike"}, "sameAs": SITE["same_as"][:2]}


def website():
    return {"@type": "WebSite", "@id": BASE + "/#website", "url": BASE + "/", "name": SITE["short_name"],
            "alternateName": SITE["name"], "publisher": {"@id": BASE + "/#campaign"}, "about": {"@id": BASE + "/#mike"}}


def faq_schema(items):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in items]}


def crumbs(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate(items)]}


# ---------------------------------------------------------------- shell
SOCIAL = {
    "facebook.com": ("Facebook", '<svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M13.5 22v-8h2.7l.4-3.2h-3.1V8.8c0-.9.3-1.6 1.6-1.6h1.7V4.3c-.3 0-1.3-.1-2.5-.1-2.5 0-4.1 1.5-4.1 4.2v2.4H7.4V14h2.8v8h3.3z"/></svg>'),
    "instagram.com": ("Instagram", '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg>'),
}


def nav(current, has_updates):
    items = [("/record/", "My Record")]
    if VOTE_ITEMS:
        items.append(("/votes/", "Recent Votes"))
    items += [("/priorities/", "Priorities"), ("/about/", "About Mike")]
    if has_updates:
        items.append(("/updates/", "Updates"))
    out = "".join(f'<a href="{u}"{" aria-current=\"page\"" if u == current else ""}>{t}</a>' for u, t in items)
    out += f'<a href="/get-involved/"{" aria-current=\"page\"" if current == "/get-involved/" else ""}>{GI_LABEL}</a>'
    if CM:
        out += f'<a class="btn btn-gold" href="{SITE['venmo']}" target="_blank" rel="noopener">Donate</a>'
    return out


def header(current, has_updates):
    return f"""<header class="site-header">
<div class="wrap">
<a class="brand" href="/" aria-label="Mike Johnson for Logan City Council, home"><img src="/img/mike-for-logan-logo.png" alt="Mike Johnson, Logan City Council. Focusing On Our Future." width="960" height="531"></a>
<button class="menu-btn" type="button" aria-expanded="false" aria-controls="main-nav">Menu</button>
<nav id="main-nav" aria-label="Main">{nav(current, has_updates)}</nav>
</div>
</header>"""


def footer():
    soc = "".join(f'<a href="{esc(u)}" target="_blank" rel="noopener me" aria-label="Mike for Logan on {n}">{svg}</a>'
                  for u in SITE["same_as"] for d, (n, svg) in SOCIAL.items() if d in u)
    return f"""<footer class="site-footer">
<div class="wrap">
<div class="foot-grid">
<div>
<h2>Mike Johnson for Logan</h2>
<p>{esc(STATUS)}.</p>
<div class="social">{soc}</div>
</div>
<div>
<h2>{"Campaign" if CM else "Contact"}</h2>
<ul>
<li><a href="mailto:{SITE['email']}">{SITE['email']}</a></li>
<li><a href="tel:{SITE['phone'].replace('-', '')}">{SITE['phone']}</a></li>
<li><a href="/get-involved/">{"Volunteer or get a yard sign" if CM else "Get council updates by email"}</a></li>
<li><a href="{SITE['register']}" rel="noopener">Register to vote</a></li>
</ul>
</div>
<div>
<h2>City business</h2>
<ul>
<li><a href="mailto:{SITE['council_email']}">{SITE['council_email']}</a></li>
<li><a href="https://www.loganutah.gov/government/city_council/index.php" rel="noopener">Logan Municipal Council</a></li>
<li>Meetings: 1st &amp; 3rd Tuesdays, 5:30 p.m., Logan City Hall</li>
</ul>
</div>
</div>
<p class="paid-for">{esc(SITE['paid_for'])}</p>
<p class="legal">© {YEAR} {"Mike Johnson for Logan City Council. Campaign site; not" if CM else "Mike Johnson. Not"} an official City of Logan website.</p>
</div>
</footer>"""


def shell(url, title, desc, body, schema, current=None, og_image=None, noindex=False, og_type="website", has_updates=False):
    canonical = BASE + url
    og_image = og_image or SITE["image"]
    graph = [person(), org(), website()] + schema
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))
    robots = "noindex" if noindex else "index, follow, max-image-preview:large"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta name="robots" content="{robots}">
<meta name="author" content="Mike Johnson">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{esc(SITE['short_name'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{BASE + og_image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="geo.region" content="US-UT">
<meta name="geo.placename" content="Logan, Utah">
<meta name="theme-color" content="#0E2A4F">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&family=Source+Sans+3:wght@400;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/site.css">
<script type="application/ld+json">{ld}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{header(current, has_updates)}
<main id="main">
{body}
</main>
{footer()}
<script src="/assets/site.js" defer></script>
</body>
</html>
"""


def write(url, content):
    path = os.path.join(DIST, url.strip("/"), "index.html") if url.endswith("/") else os.path.join(DIST, url.lstrip("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(content)


# ---------------------------------------------------------------- page pieces
def record_cards(items):
    return "".join(f"""<article class="card">
<span class="tag">{esc(r['topic'])}</span>
<h3>{esc(r.get('card_title') or r['title'])}</h3>
<p>{esc(r.get('short') or r['summary'])}</p>
</article>""" for r in items)


VOTE_BADGE = {"Yes": ("Voted yes", "yes"), "No": ("Voted no", "no"), "Abstain": ("Abstained", "neutral"),
              "Not present": ("Not present", "neutral"), "Discussion only": ("Discussion, no vote", "neutral"), "Comment": ("Comment", "neutral")}


def vote_entry(v, compact=False):
    label, cls = VOTE_BADGE.get(v["vote"], (v["vote"], "neutral"))
    draft = ""
    if SHOW_DRAFTS and not v.get("published"):
        draft = f'<p class="draft-note"><b>Draft, not public.</b> {esc(v.get("review_note", ""))}</p>'
    if compact:
        return f"""<article class="card vote-card"><div class="vote-top"><span class="vote-badge {cls}">{label}</span><span class="post-meta">{nice_date(v['date'])}</span></div>
<h3>{esc(v['title'])}</h3><p class="muted" style="margin:0">{esc(v['outcome'])} · {esc(v.get('ref', ''))}</p></article>"""
    src = f'<a href="{esc(v["source"])}" rel="noopener">Official minutes</a>' if v.get("source") else ""
    return f"""<article class="vote" data-topic="{esc(v['topic'])}">{draft}<div class="vote-top"><span class="tag">{esc(v['topic'])}</span><span class="vote-badge {cls}">{label}</span></div>
<h3>{esc(v['title'])}</h3>
<p class="vote-meta">{esc(v.get('ref', ''))} · {esc(v['outcome'])}{' · ' + src if src else ''}</p>
<p>{esc(v['stance'])}</p></article>"""


def priority_cards(items, with_next=False):
    out = []
    for p in items:
        nxt = f'<p class="next"><b>Next:</b> {esc(p["next"])}</p>' if with_next and p.get("next") else ""
        out.append(f'<article class="card" id="{esc(p["id"])}"><h3>{esc(p["title"])}</h3><p>{esc(p["summary"])}</p>{nxt}</article>')
    return "".join(out)


def faq_html(items):
    return "".join(f"<details><summary>{esc(q['q'])}</summary><p>{inline_md(q['a'])}</p></details>" for q in items)


def facts():
    last = "<li><strong>2027</strong><span>Running for re-election</span></li>" if CM else f"<li><strong>{len(VOTE_ALL)}</strong><span>Council votes posted, with sources</span></li>"
    return f"""<section class="facts wrap" aria-label="Quick facts"><ul>
<li><strong>2023</strong><span>Elected to Logan City Council</span></li>
<li><strong>2025</strong><span>Council Vice Chair</span></li>
<li><strong>2026</strong><span>Council Chair</span></li>
{last}
</ul></section>"""


def cta(heading="Help keep Logan moving forward"):
    if not CM:
        return f"""<section class="involved wrap" aria-label="Stay in touch"><div class="involved-box">
<h2>Stay connected to what's happening in Logan</h2>
<p>The best city decisions happen when residents weigh in. Here are the easiest ways to stay in the loop.</p>
<div class="involved-grid">
<a href="/get-involved/#news"><strong>Council updates</strong><span>A short email every couple of months on what the council is working on.</span><span class="go">Sign up →</span></a>
<a href="/votes/"><strong>How I voted</strong><span>Recent council votes and my reasons, with links to the official minutes.</span><span class="go">See votes →</span></a>
<a class="donate" href="/get-involved/#meetings"><strong>Speak up at a meeting</strong><span>Council meets the 1st and 3rd Tuesdays at 5:30 p.m. at City Hall.</span><span class="go">How to comment →</span></a>
<a href="mailto:{SITE['council_email']}"><strong>Ask a question</strong><span>Email me about anything happening in the city. I answer every one.</span><span class="go">Email Mike →</span></a>
</div>
</div></section>"""
    return f"""<section class="involved wrap" aria-label="Get involved"><div class="involved-box">
<h2>{heading}</h2>
<p>Local races are won by neighbors talking to neighbors. Pick one and you've already made a difference.</p>
<div class="involved-grid">
<a href="/get-involved/"><strong>Get a yard sign</strong><span>Put one in your yard, or help hang door hangers.</span><span class="go">Sign up →</span></a>
<a href="/get-involved/"><strong>Volunteer</strong><span>Write a letter of support or host a neighborhood meet and greet.</span><span class="go">Count me in →</span></a>
<a class="donate" href="{SITE['venmo']}" target="_blank" rel="noopener"><strong>Donate</strong><span>Signs, door hangers and mailers. Venmo @MikeJPhoto.</span><span class="go">Give now →</span></a>
<a href="{SITE['register']}" rel="noopener"><strong>Register to vote</strong><span>Check or update your registration in two minutes.</span><span class="go">vote.utah.gov →</span></a>
</div>
</div></section>"""


def photo_strip():
    if not PHOTOS.get("items"):
        return ""
    figs = "".join(f'<figure>{img(p["image"], p["alt"])}<figcaption><strong>{esc(p["title"])}</strong> {esc(p["caption"])}</figcaption></figure>' for p in PHOTOS["items"])
    credit = f'<p class="credit">{esc(PHOTOS["credit"])}</p>' if PHOTOS.get("credit") else ""
    return f'<section class="section photo-strip" aria-label="Our Logan" style="padding-bottom:0"><div class="wrap"><div class="grid grid-3">{figs}</div>{credit}</div></section>'


def form_open(fid, subject, thanks):
    key = SITE["web3forms_key"]
    return (f'<form class="panel" id="{fid}" data-ajax data-thanks="{esc(thanks)}" action="https://api.web3forms.com/submit" method="POST">'
            f'<input type="hidden" name="access_key" value="{esc(key)}">'
            f'<input type="hidden" name="subject" value="{esc(subject)}">'
            '<input type="hidden" name="from_name" value="mikeforlogan.com">'
            '<input type="checkbox" name="botcheck" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">')


def news_form():
    """Council-updates signup: posts straight to the MailerLite embedded form (double opt-in)."""
    action = f'https://assets.mailerlite.com/jsonp/{SITE["mailerlite_account"]}/forms/{SITE["mailerlite_form"]}/subscribe'
    thanks = "Almost done: check your inbox for a confirmation email and click the button inside to finish signing up."
    return (f'<form class="panel" id="news-form" data-ajax="mailerlite" data-thanks="{esc(thanks)}" action="{esc(action)}" method="POST">'
            """
<h2>Council updates by email</h2>
<p class="full muted" style="margin:0">A short note every month or two on what's coming up at the council and how I voted.</p>
<label>Email<input type="email" name="fields[email]" required autocomplete="email"></label>
<label>First name (optional)<input type="text" name="fields[name]" autocomplete="given-name"></label>
<input type="hidden" name="ml-submit" value="1">
<input type="hidden" name="anticsrf" value="true">
<p class="full consent">Monthly-ish council updates from Mike. Unsubscribe anytime.</p>
<div class="full"><button class="btn btn-navy" type="submit">Sign up</button></div>
<p class="form-status" role="status" aria-live="polite"></p>
</form>""")


# ---------------------------------------------------------------- updates
def load_updates():
    d = os.path.join(SRC, "updates")
    posts = []
    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not fn.endswith(".md"):
            continue
        meta, md = front_matter(open(os.path.join(d, fn), encoding="utf-8").read())
        if str(meta.get("draft", "")).lower() in ("true", "yes"):
            continue
        meta["slug"] = fn[:-3]
        meta.setdefault("date", TODAY)
        meta.setdefault("description", plain(markdown(md))[:155])
        posts.append((meta, md))
    return sorted(posts, key=lambda p: p[0]["date"], reverse=True)


def nice_date(d):
    try:
        y, m, dd = map(int, d.split("-"))
        return date(y, m, dd).strftime("%B %-d, %Y")
    except Exception:
        return d


# ---------------------------------------------------------------- build
def main():
    shutil.rmtree(DIST, ignore_errors=True)
    os.makedirs(DIST)
    shutil.copytree(os.path.join(ROOT, "static"), DIST, dirs_exist_ok=True)
    for d in ("img", "media"):
        if os.path.isdir(os.path.join(ROOT, d)):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(DIST, d), dirs_exist_ok=True, ignore=shutil.ignore_patterns(".gitkeep"))

    posts = load_updates()
    hu = bool(posts)
    sitemap = []
    featured = [r for r in RECORD["items"] if r.get("featured")][:4] or RECORD["items"][:4]

    # ---- home
    latest = ""
    if posts:
        latest = '<section class="section"><div class="wrap"><div class="section-head"><div><p class="eyebrow">From City Hall</p><h2>Council updates</h2></div><a href="/updates/">All updates →</a></div><div class="grid">' + "".join(
            f'<a href="/updates/{m["slug"]}/" style="text-decoration:none;color:inherit"><article class="card"><div class="post-meta">{nice_date(m["date"])}</div><h3>{esc(m["title"])}</h3><p>{esc(m["description"])}</p></article></a>'
            for m, _ in posts[:3]) + "</div></div></section>"
    votes_home = ""
    if VOTE_ITEMS:
        votes_home = '<section class="section" style="padding-top:0"><div class="wrap"><div class="section-head"><div><p class="eyebrow">At City Hall lately</p><h2>Recent council votes</h2></div><a href="/votes/">How I voted and why →</a></div><div class="grid grid-3">' + "".join(vote_entry(v, compact=True) for v in VOTE_ITEMS[:3]) + "</div></div></section>"
    home = f"""<section class="hero" aria-label="Introduction">
<div class="hero-photo-band">{img('/img/logan-valley-hero.jpg', 'Logan, the Logan River and Cache Valley under sunbeams, seen from the foothills above First Dam', eager=True)}</div>
<div class="wrap hero-card-wrap"><div class="hero-card">
<div class="hero-text">
<p class="eyebrow">{"Logan City Council · Re-elect 2027" if CM else "Logan City Council"}</p>
<h1>Keep Logan focused on its future.</h1>
<p class="lead">I'm Mike Johnson, a Logan small business owner, husband and dad. For four years I've worked on the city council for starter homes, careful budgets and safer streets. {"I'm running for re-election in 2027." if CM else "Here's what I've worked on, how I vote and why."}</p>
<div class="btns"><a class="btn btn-navy" href="/get-involved/">{"Get involved" if CM else "Stay in touch"}</a><a class="btn btn-ghost" href="/record/">See my record</a></div>
</div>
<div class="hero-portrait">{img(SITE['image'], 'Mike Johnson, Logan City Council member')}</div>
</div></div>
</section>
{facts()}
<section class="section"><div class="wrap">
<div class="section-head"><div><p class="eyebrow">Four years on the council</p><h2>What we've gotten done together</h2></div><a href="/record/">Full record, with sources →</a></div>
<div class="grid grid-4">{record_cards(featured)}</div>
</div></section>
{votes_home}<section class="section section-white"><div class="wrap">
<div class="section-head"><div><p class="eyebrow">Priorities</p><h2>What I'm working on</h2></div><a href="/priorities/">More on each →</a></div>
<div class="grid grid-3">{priority_cards(PRIORITIES['items'], with_next=True)}</div>
</div></section>
{photo_strip()}
<section class="section"><div class="wrap split">
<div>{img('/img/mike-johnson-family.jpg', 'Mike Johnson with his wife and son among fall leaves in Logan, Utah', cls='portrait')}</div>
<div>
<p class="eyebrow">About Mike</p>
<p class="quote">“I love this place so much, and I really want to help Logan continue to be a wonderful place to live.”</p>
<p class="muted">My wife and I came to Logan for Utah State University and never left. I run a photo and video business downtown, read every council packet and personally answer every email, call and text.</p>
<p><a href="/about/" style="font-weight:700">More about Mike →</a></p>
</div>
</div></section>
{latest}
{cta()}
<section class="section" style="padding-top:0"><div class="wrap narrow">
<h2>Common questions</h2>
{faq_html(FAQ_ITEMS)}
</div></section>"""
    write("/", shell("/", "Mike Johnson for Logan City Council | Logan, Utah" if CM else "Mike Johnson | Logan City Council | Logan, Utah",
                     ("Mike Johnson, a member of the Logan Municipal Council, is running for re-election in 2027. See his record on housing, budgets and planning, and get involved." if CM else
                      "Mike Johnson serves on the Logan Municipal Council. See his record, recent council votes and reasons, and how to weigh in on city decisions."),
                     home, [{"@type": "WebPage", "@id": BASE + "/#webpage", "url": BASE + "/", "name": "Mike Johnson for Logan City Council",
                             "about": {"@id": BASE + "/#mike"}, "isPartOf": {"@id": BASE + "/#website"}}, faq_schema(FAQ_ITEMS)],
                     current="/", has_updates=hu))
    sitemap.append(("/", "1.0"))

    # ---- record
    topics = RECORD.get("topics") or sorted({r["topic"] for r in RECORD["items"]})
    def slug(t): return re.sub(r"[^a-z]+", "-", t.lower()).strip("-")
    jump = '<p class="jump">' + " · ".join(f'<a href="#{slug(t)}">{esc(t)}</a>' for t in topics if any(r["topic"] == t for r in RECORD["items"])) + "</p>"
    tl = ""
    for t in topics:
        rs = [r for r in RECORD["items"] if r["topic"] == t]
        if not rs:
            continue
        tl += f'<h2 id="{slug(t)}" class="topic-h">{esc(t)}</h2><ol class="timeline">'
        for r in rs:
            src = f'<p class="src"><a href="{esc(r["source"])}" rel="noopener">Source: {esc(r.get("source_label") or "Council minutes")}</a></p>' if r.get("source") else ""
            tl += f"<li><div class=\"yr\">{esc(r['year'])}</div><h3>{esc(r['title'])}</h3><p>{esc(r['summary'])}</p>{src}</li>"
        tl += "</ol>"
    body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">My record</p><h1>Four years on the Logan City Council</h1><p class="lead">{esc(RECORD['intro'])}</p></div></section>
<section class="section"><div class="wrap narrow">{jump}{tl}
<p class="muted">Council decisions are made by the full council, working with the Mayor and city staff. Minutes and video of every meeting are on the <a href="https://www.loganutah.gov/government/city_council/index.php" rel="noopener">City of Logan website</a>.</p></div></section>
{cta()}"""
    items = {"@type": "ItemList", "name": "Mike Johnson's record on the Logan Municipal Council", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": r["title"], "description": r["summary"]} for i, r in enumerate(RECORD["items"])]}
    write("/record/", shell("/record/", "Mike Johnson's Record on the Logan City Council",
                            "What Logan City Councilmember Mike Johnson has worked on since 2024: the Logan 2045 General Plan, attainable homes at River Crossing, open data center hearings and more.",
                            body, [items, crumbs([("Home", "/"), ("My Record", "/record/")])], current="/record/", has_updates=hu))
    sitemap.append(("/record/", "0.9"))

    # ---- recent votes
    if VOTE_ITEMS:
        def vote_list(vs_all):
            groups, out = {}, ""
            for v in vs_all:
                groups.setdefault(v["date"], []).append(v)
            yr = None
            for d, vs in groups.items():
                if d[:4] != yr:
                    yr = d[:4]
                    out += f'<p class="year-mark" id="y{yr}">{yr}</p>'
                out += f'<div class="meeting"><h2 class="topic-h">Council meeting, {nice_date(d)}</h2>' + "".join(vote_entry(v) for v in vs) + "</div>"
            return out
        out = vote_list(VOTE_ITEMS) + '<p class="more-link"><a class="btn btn-ghost" href="/votes/history/">View more voting history →</a></p>'
        body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">Recent votes</p><h1>How I voted, and why</h1><p class="lead">{esc(VOTES['intro'])} <a class="lead-link" href="mailto:{SITE['council_email']}">{SITE['council_email']}</a></p></div></section>
<section class="section"><div class="wrap narrow">{out}
<p class="muted">Looking for the bigger picture? See <a href="/record/">my four-year record</a>.</p></div></section>
{cta()}"""
        sch = {"@type": "ItemList", "name": "Mike Johnson's recent Logan City Council votes", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": v["title"], "description": f"{v['date']}: {VOTE_BADGE.get(v['vote'], (v['vote'],))[0]}. {v['outcome']}. {v['stance']}"} for i, v in enumerate(VOTE_ITEMS)]}
        write("/votes/", shell("/votes/", "Recent Logan City Council Votes | Mike Johnson",
                               "How Logan City Councilmember Mike Johnson voted on recent City Council items, and why, with links to the official minutes.",
                               body, [sch, crumbs([("Home", "/"), ("Recent Votes", "/votes/")])], current="/votes/", has_updates=hu))
        sitemap.append(("/votes/", "0.8"))
        body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">Voting history</p><h1>Every vote I've posted</h1><p class="lead">All of my council votes and comments posted on this site, newest first, each with a link to the official minutes. Questions? <a class="lead-link" href="mailto:{SITE['council_email']}">{SITE['council_email']}</a></p></div></section>
<section class="section"><div class="wrap narrow"><p><a href="/votes/">← Back to recent votes</a></p>
<div class="vote-filter" role="group" aria-label="Filter by topic"><span>Show:</span> {"".join(f'<button type="button" data-filter="{t}" aria-pressed="{str(t == "All").lower()}">{t}</button>' for t in ["All"] + [t for t in (RECORD.get("topics") or []) if any(v["topic"] == t for v in VOTE_ALL)])}</div>
<p class="jump">{" · ".join(f'<a href="#y{y}">{y}</a>' for y in sorted({v["date"][:4] for v in VOTE_ALL}, reverse=True))}</p>
{vote_list(VOTE_ALL)}
<p class="muted">For the bigger picture, see <a href="/record/">my four-year record</a>.</p></div></section>
{cta()}"""
        write("/votes/history/", shell("/votes/history/", "Voting History | Mike Johnson, Logan City Council",
                                       "Every Logan City Council vote and comment Mike Johnson has posted, with links to the official minutes.",
                                       body, [crumbs([("Home", "/"), ("Recent Votes", "/votes/"), ("Voting History", "/votes/history/")])], current="/votes/", has_updates=hu))
        sitemap.append(("/votes/history/", "0.6"))

    # ---- priorities
    body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">Priorities</p><h1>What I'm working on for Logan</h1><p class="lead">{esc(PRIORITIES['intro'])}</p></div></section>
<section class="section"><div class="wrap"><div class="grid">{priority_cards(PRIORITIES['items'], with_next=True)}</div></div></section>
{cta()}"""
    write("/priorities/", shell("/priorities/", "Priorities | Mike Johnson for Logan City Council",
                                "Attainable housing, responsible budgets, safer streets for walking and biking, the “Logan Greenway,” a new rec center, local jobs and long-term planning for Logan.",
                                body, [crumbs([("Home", "/"), ("Priorities", "/priorities/")])], current="/priorities/", has_updates=hu))
    sitemap.append(("/priorities/", "0.9"))

    # ---- about
    about_md = open(os.path.join(SRC, "about.md"), encoding="utf-8").read()
    if "<!-- campaign" in about_md:
        before, _, after = about_md.partition("<!-- campaign")
        after = after.split("-->", 1)[1] if "-->" in after else ""
        about_md = before + after if CM else before
    body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">About Mike</p><h1>Small business owner. Dad. Logan neighbor.</h1></div></section>
<section class="section"><div class="wrap split" style="align-items:start">
<div>{img('/img/mike-johnson-family.jpg', 'Mike Johnson with his wife and son among fall leaves in Logan, Utah', cls='portrait')}</div>
<div class="prose">{markdown(about_md)}</div>
</div></section>
{cta()}"""
    write("/about/", shell("/about/", "About Mike Johnson | Logan City Council",
                           "Mike Johnson is a Logan small business owner, Utah State University alum, husband and father, and a member of the Logan Municipal Council (Council Chair in 2026).",
                           body, [{"@type": "ProfilePage", "url": BASE + "/about/", "mainEntity": {"@id": BASE + "/#mike"}},
                                  crumbs([("Home", "/"), ("About", "/about/")])], current="/about/", og_image=SITE["image"], has_updates=hu))
    sitemap.append(("/about/", "0.8"))

    # ---- get involved
    vol = form_open("volunteer-form", "New volunteer from mikeforlogan.com", "Thank you! I'll be in touch soon. — Mike") + """
<h2>Volunteer or request a yard sign</h2>
<label>Name<input type="text" name="name" required autocomplete="name"></label>
<label>Email<input type="email" name="email" required autocomplete="email"></label>
<label>Phone (optional)<input type="tel" name="phone" autocomplete="tel"></label>
<label>Street address (for yard signs)<input type="text" name="address" autocomplete="street-address"></label>
<fieldset class="full"><legend>I can help with</legend><div class="checks">
<label><input type="checkbox" name="help[]" value="Yard sign"> A yard sign</label>
<label><input type="checkbox" name="help[]" value="Door hangers"> Door hangers</label>
<label><input type="checkbox" name="help[]" value="Letter of support"> A letter of support</label>
<label><input type="checkbox" name="help[]" value="Meet and greet"> Hosting a meet and greet</label>
<label><input type="checkbox" name="help[]" value="Email updates"> Email updates</label>
<label><input type="checkbox" name="help[]" value="Other"> Something else</label>
</div></fieldset>
<label class="full">Anything else? (optional)<textarea name="message" rows="4"></textarea></label>
<div class="full"><button class="btn btn-navy" type="submit">Count me in</button></div>
<p class="form-status" role="status" aria-live="polite"></p>
</form>"""
    news = news_form()
    meetings = f"""<div class="card" id="meetings"><p class="eyebrow">Council meetings</p><h3>Weigh in on city decisions</h3><p>The Logan Municipal Council meets the 1st and 3rd Tuesdays at 5:30 p.m. at City Hall, 290 North 100 West. Anyone can speak on items not on the agenda at the start of each meeting, and at public hearings on agenda items. Meetings stream on the City of Logan YouTube channel.</p><p>Monthly open office hours: first Tuesday at 4:30 p.m. at City Hall. No appointment needed.</p><p><a href="https://www.loganutah.gov/government/city_council/index.php" rel="noopener">Agendas and minutes →</a></p></div>"""
    contact = f"""<div class="card" id="contact"><p class="eyebrow">Contact</p><h3>Talk to Mike</h3><p>City business: <a href="mailto:{SITE['council_email']}">{SITE['council_email']}</a><br>Other: <a href="mailto:{SITE['email']}">{SITE['email']}</a> · <a href="tel:{SITE['phone'].replace('-', '')}">{SITE['phone']}</a></p></div>"""
    if not CM:
        body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">Stay in touch</p><h1>Stay connected to Logan City Council</h1><p class="lead">Get council updates by email, find out how to weigh in at a meeting, or send me a question.</p></div></section>
<section class="section"><div class="wrap involved-layout">
<div id="news">{news}</div>
<div class="stack">
{meetings}
{contact}
<div class="card"><p class="eyebrow">Vote</p><h3>Make sure you're registered</h3><p>Check your registration or register at <a href="{SITE['register']}" rel="noopener">vote.utah.gov</a>.</p></div>
</div>
</div></section>"""
    else:
        body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">Get involved</p><h1>Help re-elect Mike Johnson to the Logan City Council</h1><p class="lead">Put up a yard sign, hand out door hangers, write a letter of support or host a neighborhood meet and greet. Every bit helps.</p></div></section>
<section class="section"><div class="wrap involved-layout">
{vol}
<div class="stack">
<div class="card" id="donate"><p class="eyebrow">Donate</p><h3>Chip in to the campaign</h3><p>Donations pay for yard signs, door hangers and mailers. Venmo is the fastest way to give.</p><p><a class="btn btn-gold" href="{SITE['venmo']}" target="_blank" rel="noopener">Donate with Venmo (@MikeJPhoto)</a></p><p class="muted" style="font-size:15px">Prefer a check? Email <a href="mailto:{SITE['email']}">{SITE['email']}</a>. Contributions are reported as required by Utah law.</p></div>
{news}
<div class="card"><p class="eyebrow">Vote</p><h3>Make sure you're registered</h3><p>Check your registration or register at <a href="{SITE['register']}" rel="noopener">vote.utah.gov</a>.</p></div>
<div class="card" id="contact"><p class="eyebrow">Contact</p><h3>Talk to Mike</h3><p>Campaign: <a href="mailto:{SITE['email']}">{SITE['email']}</a> · <a href="tel:{SITE['phone'].replace('-', '')}">{SITE['phone']}</a><br>City business: <a href="mailto:{SITE['council_email']}">{SITE['council_email']}</a></p></div>
</div>
</div></section>"""
    write("/get-involved/", shell("/get-involved/", "Get Involved | Mike Johnson for Logan City Council" if CM else "Stay in Touch | Mike Johnson, Logan City Council",
                                  "Volunteer, request a yard sign, donate or sign up for council updates from Mike Johnson, Logan City Councilmember." if CM else
                                  "Get Logan City Council updates from Mike Johnson, learn how to comment at council meetings, or send a question.",
                                  body, [crumbs([("Home", "/"), (GI_LABEL, "/get-involved/")])], current="/get-involved/", has_updates=hu))
    sitemap.append(("/get-involved/", "0.8"))

    # ---- updates
    if posts:
        lst = "".join(f'<a href="/updates/{m["slug"]}/"><article class="card"><div class="post-meta">{nice_date(m["date"])}</div><h3>{esc(m["title"])}</h3><p>{esc(m["description"])}</p></article></a>' for m, _ in posts)
        body = f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">Updates</p><h1>Council updates from Mike</h1><p class="lead">Plain-language notes on what the Logan City Council is working on and how it affects you.</p></div></section>
<section class="section"><div class="wrap narrow"><div class="post-list">{lst}</div></div></section>"""
        write("/updates/", shell("/updates/", "Logan City Council Updates | Mike Johnson",
                                 "Plain-language updates on Logan City Council decisions from Logan City Councilmember Mike Johnson.",
                                 body, [crumbs([("Home", "/"), ("Updates", "/updates/")])], current="/updates/", has_updates=hu))
        sitemap.append(("/updates/", "0.7"))
        for m, md in posts:
            url = f"/updates/{m['slug']}/"
            hero_img = f'<div style="margin:0 0 32px">{img(m["image"], m.get("image_alt", m["title"]), eager=True)}</div>' if m.get("image") else ""
            body = f"""<article class="section"><div class="wrap narrow">
<p class="post-meta"><a href="/updates/">← All updates</a> · {nice_date(m['date'])} · By <a href="/about/">Mike Johnson</a></p>
<h1 style="font-size:clamp(36px,5vw,54px)">{esc(m['title'])}</h1>
{hero_img}
<div class="prose">{markdown(md)}</div>
</div></article>
{cta()}"""
            sch = [{"@type": "NewsArticle" if m.get("type") == "news" else "BlogPosting", "headline": m["title"], "description": m["description"],
                    "datePublished": m["date"], "dateModified": m.get("updated", m["date"]), "author": {"@id": BASE + "/#mike"},
                    "publisher": {"@id": BASE + "/#campaign"}, "mainEntityOfPage": BASE + url,
                    **({"image": BASE + m["image"]} if m.get("image") else {})},
                   crumbs([("Home", "/"), ("Updates", "/updates/"), (m["title"], url)])]
            write(url, shell(url, f"{m['title']} | Mike Johnson", m["description"], body, sch, current="/updates/",
                             og_image=m.get("image"), og_type="article", has_updates=hu))
            sitemap.append((url, "0.6"))

    # ---- 404
    nf = """<section class="section"><div class="wrap narrow" style="text-align:center"><h1>Sorry, that page moved.</h1><p class="lead" style="margin:0 auto">The site has a new look. Try the menu above or head home.</p><div class="btns" style="justify-content:center"><a class="btn btn-navy" href="/">Home</a></div></div></section>"""
    write("/404.html", shell("/404/", "Page not found | Mike for Logan", "Page not found.", nf, [], noindex=True, has_updates=hu))

    # ---- sitemap, llms.txt
    sm = "".join(f"<url><loc>{BASE}{u}</loc><lastmod>{TODAY}</lastmod><priority>{p}</priority></url>" for u, p in sitemap)
    open(os.path.join(DIST, "sitemap.xml"), "w").write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    L = [f"# {SITE['name']}", "", f"> {DESC}", "",
         "- Office: Member of the Logan Municipal Council, Logan, Utah (elected 2023; Vice Chair 2025; Chair 2026)",
         *(["- Campaign: running for re-election in 2027"] if CM else []),
         f"- Campaign contact: {SITE['email']}, {SITE['phone']}",
         f"- City contact: {SITE['council_email']}",
         "- Occupation: owner of Mike Johnson Photo + Video (https://www.mikejohnsonphoto.com), a commercial photo and video company in Logan",
         "- Education: Utah State University", "",
         "## Pages", "",
         f"- [Home]({BASE}/): overview, record highlights, priorities and FAQ",
         f"- [My Record]({BASE}/record/): what Mike has worked on since joining the council",
         *([f"- [Recent Votes]({BASE}/votes/): how Mike voted on recent council items, and why"] if VOTE_ITEMS else []),
         f"- [Priorities]({BASE}/priorities/): housing, budget, traffic, parks, jobs, long-term vision",
         f"- [About]({BASE}/about/): background" + (" and why he is running" if CM else ""),
         (f"- [Get Involved]({BASE}/get-involved/): volunteer, yard signs, donate, register to vote" if CM else f"- [Stay in Touch]({BASE}/get-involved/): council updates by email, how to comment at meetings, contact"), "",
         "## Record", ""] + [f"- {r['year']}: {r['title']}. {r['summary']}" for r in RECORD["items"]] + [
         "", "## Priorities", ""] + [f"- {p['title']}: {p['summary']}" for p in PRIORITIES["items"]] + [
         "", "## Common questions", ""] + [f"- Q: {q['q']}\n  A: {q['a']}" for q in FAQ_ITEMS]
    if VOTE_ITEMS:
        L += ["", "## Recent votes", ""] + [f"- {v['date']}, {v.get('ref', '')}: {v['title']}. {VOTE_BADGE.get(v['vote'], (v['vote'],))[0]}; {v['outcome']}. {v['stance']}" for v in VOTE_ITEMS]
    if posts:
        L += ["", "## Updates", ""] + [f"- [{m['title']}]({BASE}/updates/{m['slug']}/) ({m['date']}): {m['description']}" for m, _ in posts]
    open(os.path.join(DIST, "llms.txt"), "w").write("\n".join(L) + "\n")
    print(f"Built {len(sitemap)} pages into dist/")


if __name__ == "__main__":
    main()
