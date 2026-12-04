#!/usr/bin/env python3
"""Render a Facebook post graphic (1080x1350 PNG) for Mike Johnson's council page.

Usage:  python3 tools/social/render.py spec.json out.png

spec.json:
{
  "kind": "upcoming" | "votes",
  "eyebrow": "Logan City Council",            # small line at top (optional)
  "title": "Coming up Tuesday",                # big headline
  "subtitle": "Dec. 1 · 5:30 p.m. · City Hall",
  "photo": "img/logan-valley-hero.jpg",        # repo-relative photo for the top band (optional)
  "items": [                                   # 2-5 items
     upcoming: {"tag": "Public hearing", "title": "...", "detail": "..."}
     votes:    {"vote": "Yes|No|Abstain|Discussion only|Comment", "title": "...", "detail": "Passed 5-0"}
  ],
  "footer": "Speak up at public hearings ..."   # one line in the bottom band (optional)
}
Needs Python Playwright with Chromium (or Google Chrome at /usr/bin/google-chrome).
"""
import base64, html, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
E = html.escape


def data_uri(path, mime):
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def font_face(family, weight, file):
    return f"@font-face{{font-family:'{family}';font-weight:{weight};src:url({data_uri(os.path.join(HERE, 'fonts', file), 'font/woff2')}) format('woff2')}}"


TAGS = {  # upcoming item tags -> color class
    "public hearing": "red", "action": "navy", "vote": "navy", "workshop": "blue",
    "discussion": "blue", "presentation": "gray", "report": "gray",
}
VOTES = {
    "yes": ("Voted yes", "yes"), "no": ("Voted no", "no"), "abstain": ("Abstained", "gray"),
    "discussion only": ("Discussion", "gray"), "comment": ("Comment", "gray"), "not present": ("Not present", "gray"),
}


def page(spec):
    kind = spec.get("kind", "upcoming")
    photo = spec.get("photo") or "img/logan-valley-hero.jpg"
    photo_uri = data_uri(os.path.join(ROOT, photo), "image/jpeg") if os.path.exists(os.path.join(ROOT, photo)) else ""
    head_uri = data_uri(os.path.join(ROOT, "img/mike-johnson-headshot.jpg"), "image/jpeg")
    rows = []
    for it in spec["items"][:5]:
        if kind == "votes":
            label, cls = VOTES.get(str(it.get("vote", "")).lower(), (it.get("vote", ""), "gray"))
            badge = f'<span class="badge {cls}">{E(label)}</span>'
        else:
            tag = str(it.get("tag", ""))
            badge = f'<span class="pill {TAGS.get(tag.lower(), "gray")}">{E(tag)}</span>' if tag else ""
        detail = f'<p class="detail">{E(it["detail"])}</p>' if it.get("detail") else ""
        rows.append(f'<div class="row">{badge}<h2>{E(it["title"]).replace("-", "\u2011")}</h2>{detail}</div>')
    eyebrow = E(spec.get("eyebrow", "Logan City Council"))
    footer = E(spec.get("footer", ""))
    css = "".join([
        font_face("Fraunces", 500, "fraunces-latin-500-normal.woff2"),
        font_face("Fraunces", 600, "fraunces-latin-600-normal.woff2"),
        font_face("Fraunces", 700, "fraunces-latin-700-normal.woff2"),
        font_face("Source Sans 3", 400, "source-sans-3-latin-400-normal.woff2"),
        font_face("Source Sans 3", 600, "source-sans-3-latin-600-normal.woff2"),
        font_face("Source Sans 3", 700, "source-sans-3-latin-700-normal.woff2"),
    ])
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}
*{{box-sizing:border-box;margin:0}}
html,body{{width:1080px;height:1350px}}
body{{background:#F6F3EC;font-family:'Source Sans 3';color:#1B2533;position:relative;overflow:hidden}}
.top{{height:430px;position:relative;background:#0E2A4F url('{photo_uri}') center 40%/cover}}
.top::after{{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(14,42,79,.35) 0%,rgba(14,42,79,.88) 100%)}}
.top .in{{position:absolute;left:72px;right:72px;bottom:54px;z-index:1;color:#fff}}
.eyebrow{{font-weight:700;font-size:26px;letter-spacing:.16em;text-transform:uppercase;color:#F7B3BF;margin-bottom:14px}}
h1{{font-family:'Fraunces';font-weight:700;font-size:92px;line-height:1;letter-spacing:-.01em}}
.sub{{font-size:36px;font-weight:600;margin-top:16px;color:#E9EEF5}}
.stripe{{height:14px;background:linear-gradient(90deg,#C8102E 0 33%,#F6F3EC 33% 36%,#034687 36%)}}
.list{{position:absolute;top:474px;bottom:184px;left:72px;right:72px;display:flex;flex-direction:column;justify-content:center;gap:var(--gap,26px)}}
.row{{background:#fff;border-radius:22px;padding:var(--pad,24px) 30px;border:2px solid #E2DBCC}}
.row h2{{font-family:'Fraunces';font-weight:600;color:#0E2A4F;font-size:var(--h,40px);line-height:1.12;margin-top:10px}}
.detail{{font-size:var(--d,28px);color:#42505F;margin-top:6px;line-height:1.25}}
.pill,.badge{{display:inline-block;font-weight:700;font-size:22px;letter-spacing:.06em;text-transform:uppercase;border-radius:999px;padding:6px 18px}}
.pill.red{{background:#C8102E;color:#fff}} .pill.navy{{background:#0E2A4F;color:#fff}} .pill.blue{{background:#E6EDF6;color:#034687}} .pill.gray{{background:#ECE7DC;color:#42505F}}
.badge{{border:3px solid}} .badge.yes{{color:#1E6B3A;background:#E8F3EC}} .badge.no{{color:#B8002A;background:#FBEAEC}} .badge.gray{{color:#42505F;background:#F1F3F5;border-color:#9AA5B1}}
.foot{{position:absolute;left:0;right:0;bottom:0;height:150px;background:#0E2A4F;color:#fff;display:flex;align-items:center;gap:26px;padding:0 72px}}
.foot img{{width:96px;height:96px;border-radius:50%;object-fit:cover;object-position:50% 25%;border:4px solid #fff;flex:none}}
.foot .who{{font-family:'Fraunces';font-weight:600;font-size:36px;line-height:1.1}}
.foot .note{{font-size:24px;color:#C9D4E3;margin-top:6px;line-height:1.25}}
</style></head><body>
<div class="top"><div class="in"><div class="eyebrow">{eyebrow}</div><h1>{E(spec['title'])}</h1>{f'<div class="sub">{E(spec["subtitle"])}</div>' if spec.get('subtitle') else ''}</div></div>
<div class="stripe"></div>
<div class="list" id="list">{''.join(rows)}</div>
<div class="foot"><img src="{head_uri}" alt=""><div><div class="who">Mike Johnson · Logan City Council</div>{f'<div class="note">{footer}</div>' if footer else ''}</div></div>
<script>
// shrink text until the list fits
window.fit=function(){{var l=document.getElementById('list'),h=40,d=28,g=26,p=24,n=0;
function fits(){{var t=0,k=l.children;for(var i=0;i<k.length;i++)t+=k[i].offsetHeight;return t+g*(k.length-1)<=l.clientHeight}}
while(!fits()&&n<60){{h-=1;d-=0.6;g=Math.max(10,g-1.5);p=Math.max(14,p-1);n++;
l.style.setProperty('--h',h+'px');l.style.setProperty('--d',Math.max(20,d)+'px');l.style.setProperty('--gap',g+'px');l.style.setProperty('--pad',p+'px');}}
document.body.setAttribute('data-ready','1');}};
</script></body></html>"""


def render(spec, out):
    from playwright.sync_api import sync_playwright
    html_str = page(spec)
    with sync_playwright() as p:
        exe = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        pg.set_content(html_str)
        pg.evaluate("document.fonts.ready.then(() => window.fit())")
        pg.wait_for_selector("body[data-ready='1']")
        pg.wait_for_timeout(300)
        pg.screenshot(path=out, clip={"x": 0, "y": 0, "width": 1080, "height": 1350})
        b.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    render(json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2])
    print("wrote", sys.argv[2])
