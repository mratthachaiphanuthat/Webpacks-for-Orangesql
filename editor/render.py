"""Page rendering for the LUJO Noir webpack.

Everything visitors see is produced here from the JSON in data/. Two outputs use it:
  * build.py  -> the OrangeSQL theme and content (themes/, content/)
  * build.py --preview / editor.py -> a static preview in dist/preview/

Text is always HTML-escaped. Text fields support three small marks:
  *word*   -> <em>word</em>
  **word** -> <strong>word</strong>
  a new line -> <br>
No raw HTML is accepted from data files, so an editor user cannot inject scripts.
"""
import html
import re
from datetime import date

PACK_ID = "lujo-noir"
MEDIA = "/media/" + PACK_ID + "/"
SAFE_URL = re.compile(r"^(/|#|https?://|mailto:|tel:)", re.I)


def esc(value):
    # Braces become entities too, so data can never be read as a Django template tag.
    return html.escape(str(value or ""), quote=True).replace("{", "&#123;").replace("}", "&#125;")


def text(value):
    """Escape, then apply the *em* / **strong** / newline marks."""
    s = esc(value)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return s.replace("\n", "<br>")


def url(value):
    """Links: only site paths, anchors, http(s), mailto and tel are allowed."""
    v = str(value or "").strip()
    return esc(v) if SAFE_URL.match(v) else "#"


def asset(value):
    """Images and files: a full URL is used as is; a pack path such as
    images/hero.jpg becomes /media/lujo-noir/images/hero.jpg."""
    v = str(value or "").strip()
    if not v:
        return ""
    if re.match(r"^https?://", v, re.I) or v.startswith("/"):
        return esc(v)
    if ".." in v.split("/"):
        return ""
    return esc(MEDIA + v.lstrip("./"))


def btn(b):
    return '<a class="btn" href="{}">{} <span class="arr">→</span></a>'.format(url(b.get("url")), text(b.get("label")))


def project_url(p):
    return "/{}/".format(p["slug"])


def type_label(projects, slug):
    for t in projects["types"]:
        if t["slug"] == slug:
            return t["label"]
    return slug.title()


# ---------------------------------------------------------------- layout

def layout(site, title, body, current="/", theme=False):
    """Whole page. With theme=True the result is an OrangeSQL template: the
    page body becomes {% block content %} and the active menu item is decided
    by Django from request.path."""
    items = []
    for n in site["nav"]:
        u = url(n["url"])
        if theme:
            cls = '{% if request.path == "' + u + '" %} class="current-menu-item"{% endif %}'
        else:
            cls = ' class="current-menu-item"' if u == current else ""
        items.append('<li{}><a href="{}">{}</a></li>'.format(cls, u, text(n["label"])))
    c = site["contact"]
    f = site["footer"]
    year = "{% now \"Y\" %}" if theme else str(date.today().year)
    copyright_ = text(f["copyright"]).replace("&#123;year&#125;", year)
    title_html = ("{% block title %}" + esc(title) + "{% endblock %}") if theme else esc(title)
    content = "{% block content %}{% endblock %}" if theme else body
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="OrangeSQL webpack lujo-noir · OrangeSQL created by Mr. Atthachai Phanuthat">
<title>{title}</title>
<link rel="stylesheet" href="{media}fonts/fonts.css">
<link rel="stylesheet" href="{media}css/style.css">
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header" id="top">
<div class="wrap">
<a aria-label="{name} home" class="brand" href="/">{word}<small>{small}</small></a>
<button aria-controls="site-nav" aria-expanded="false" aria-label="Menu" class="nav-toggle"><span></span><span></span><span></span></button>
<nav aria-label="Primary" class="nav" id="site-nav"><ul class="menu">{items}</ul></nav>
</div>
</header>
<main id="main">{content}</main>
<footer class="site-footer">
<div class="wrap">
<div class="footer-top">
<div>
<p class="footer-big">{headline}</p>
{button}
</div>
<div><h4>Studio</h4><ul><li>{studio}</li></ul></div>
<div><h4>Contact</h4><ul><li><a href="mailto:{email}">{email}</a></li><li><a href="tel:{tel}">{phone}</a></li></ul></div>
<div><h4>Explore</h4><ul><li><a href="/portfolio/">Portfolio</a></li><li><a href="/about/">About</a></li>{linkedin}</ul></div>
</div>
<div class="footer-bottom"><span>{copyright}</span><span>{note}</span></div>
</div>
</footer>
<script src="{media}js/main.js" defer></script>
</body>
</html>
""".format(
        title=title_html, media=MEDIA, name=esc(site["name"]), word=esc(site["brand"]["word"]),
        small=esc(site["brand"]["small"]), items="".join(items), content=content,
        headline=text(f["headline"]), button=btn(f["button"]), studio=text(c["studio"]),
        email=esc(c["email"]), tel=esc(re.sub(r"[^0-9+]", "", c["phone"])), phone=esc(c["phone"]),
        linkedin=('<li><a href="{}" rel="noopener" target="_blank">LinkedIn</a></li>'.format(url(c["linkedin"])) if c.get("linkedin") else ""),
        copyright=copyright_, note=text(f["note"]),
    )


# ---------------------------------------------------------------- pieces

def card(p, projects):
    loc = '<p class="muted" style="margin:6px 0 0;font-size:14px">{}</p>'.format(text(p["location"])) if p.get("location") else ""
    return ('<a class="card reveal" data-type="{t}" href="{u}"><div class="card__media"><img alt="{a}" decoding="async" loading="lazy" src="{img}"></div>'
            '<div class="card__body"><h3 class="card__title">{title}</h3><span class="card__meta">{tl}</span></div>{loc}</a>').format(
        t=esc(p["type"]), u=project_url(p), a=esc(p["title"]), img=asset(p["cover"]), title=text(p["title"]),
        tl=esc(type_label(projects, p["type"])), loc=loc)


def section_head(eyebrow, title, extra=""):
    return '<div class="section-head"><div><span class="eyebrow">{}</span><h2>{}</h2></div>{}</div>'.format(text(eyebrow), text(title), extra)


def paras(items, cls="muted"):
    return "".join('<p class="{}">{}</p>'.format(cls, text(p)) for p in items)


# ---------------------------------------------------------------- pages

def home(site, page, projects):
    h, s, w, d, cl = page["hero"], page["studio"], page["work"], page["dream"], page["clients"]
    slides = "".join('<div class="hero__slide{}" style="background-image:url(\'{}\')"></div>'.format(" is-active" if i == 0 else "", asset(x)) for i, x in enumerate(h["slides"]))
    featured = [p for p in projects["items"] if p.get("featured")][: int(w.get("count") or 6)]
    marquee = "".join("<span>{}<i>✦</i></span>".format(text(m)) for m in page["marquee"])
    link_label = w["link_label"].replace("{count}", str(len(projects["items"])))  # replaced before escaping
    return """<section aria-label="Introduction" class="hero">
<div class="hero__media" data-slider>{slides}</div>
<div class="hero__content wrap">
<span class="eyebrow">{h_eyebrow}</span>
<h1>{h_title}</h1>
<div class="hero__meta"><p>{h_text}</p>{h_btn}</div>
</div>
<span class="scroll-cue">Scroll</span>
</section>
<section class="section"><div class="wrap split">
<div class="reveal"><p class="definition">{d_word}</p><p class="definition-sub">{d_sub}</p></div>
<div class="reveal"><span class="eyebrow">{s_eyebrow}</span><p class="lead" style="margin-top:24px">{s_lead}</p>{s_paras}<a class="link-line" href="{s_url}">{s_label}</a></div>
</div></section>
<div aria-hidden="true" class="marquee"><div class="marquee__track">{marquee}{marquee}</div></div>
<section class="section"><div class="wrap">
{w_head}
<div class="grid grid--feature">{cards}</div>
</div></section>
<section class="section section--alt"><div class="wrap split">
<div class="figure-stack reveal">{d_imgs}</div>
<div class="reveal"><span class="eyebrow">{dr_eyebrow}</span><h2 style="margin-top:20px">{dr_title}</h2>{dr_paras}{dr_btn}</div>
</div></section>
<section class="section"><div class="wrap">
{c_head}
<div class="clients reveal">{logos}</div>
</div></section>""".format(
        slides=slides, h_eyebrow=text(h["eyebrow"]), h_title=text(h["title"]), h_text=text(h["text"]), h_btn=btn(h["button"]),
        d_word=text(page["definition"]["word"]), d_sub=text(page["definition"]["sub"]),
        s_eyebrow=text(s["eyebrow"]), s_lead=text(s["lead"]), s_paras=paras(s["paragraphs"]), s_url=url(s["link"]["url"]), s_label=text(s["link"]["label"]),
        marquee=marquee,
        w_head=section_head(w["eyebrow"], w["title"], '<a class="link-line" href="/portfolio/">{}</a>'.format(text(link_label))),
        cards="".join(card(p, projects) for p in featured),
        d_imgs="".join('<img alt="" loading="lazy" src="{}">'.format(asset(i)) for i in d["images"]),
        dr_eyebrow=text(d["eyebrow"]), dr_title=text(d["title"]), dr_paras=paras(d["paragraphs"]), dr_btn=btn(d["button"]),
        c_head=section_head(cl["eyebrow"], cl["title"]),
        logos="".join('<div><img alt="{}" loading="lazy" src="{}"></div>'.format(esc(l["name"]), asset(l["image"])) for l in cl["logos"]),
    )


def page_hero(hero, image=None, extra=""):
    if image:
        return '<section class="page-hero page-hero--image" style="background-image:url(\'{}\')"><div class="wrap"><span class="eyebrow">{}</span><h1>{}</h1>{}</div></section>'.format(asset(image), text(hero["eyebrow"]), text(hero["title"]), extra)
    return '<section class="page-hero"><div class="wrap"><span class="eyebrow">{}</span><h1>{}</h1>{}</div></section>'.format(text(hero["eyebrow"]), text(hero["title"]), extra)


def about(site, page, home_page):
    pil = "".join('<div class="pillar reveal"><span class="num">{:02d}</span><h3>{}</h3><ul>{}</ul></div>'.format(
        i + 1, text(p["title"]), "".join("<li>{}</li>".format(text(x)) for x in p["items"])) for i, p in enumerate(page["philosophy"]["pillars"]))
    members = "".join(
        '<article class="member reveal">{img}<h3>{name}</h3><span class="role">{role}</span><p class="quote">{quote}</p><p class="muted">{bio}</p>{mail}</article>'.format(
            img=('<img alt="{}" loading="lazy" src="{}">'.format(esc(m["name"]), asset(m["image"])) if m.get("image") else ""),
            name=text(m["name"]), role=text(m["role"]), quote=text(m["quote"]), bio=text(m["bio"]),
            mail=('<a class="link-line" href="mailto:{}">Email {}</a>'.format(esc(m["email"]), esc(m["name"].split()[0])) if m.get("email") else ""))
        for m in page["team"]["members"])
    t, ph, cta = page["team"], page["philosophy"], page["cta"]
    d = home_page["definition"]
    return """{hero}
<section class="section" id="about-us"><div class="wrap split split--top">
<div class="reveal"><p class="definition">{d_word}</p><p class="definition-sub">{d_sub}</p></div>
<div class="reveal"><p class="lead">{lead}</p>{paras}</div>
</div></section>
<section class="section section--alt" id="philosophy"><div class="wrap">{ph_head}<div class="pillars">{pillars}</div></div></section>
<section class="section" id="team"><div class="wrap">{t_head}<div class="team">{members}</div></div></section>
<section class="section section--alt cta"><div class="wrap"><span class="eyebrow">{c_eyebrow}</span><h2>{c_title}</h2>{c_btn}</div></section>""".format(
        hero=page_hero(page["hero"], page["hero"].get("image")), d_word=text(d["word"]), d_sub=text(d["sub"]),
        lead=text(page["intro"]["lead"]), paras=paras(page["intro"]["paragraphs"]),
        ph_head=section_head(ph["eyebrow"], ph["title"]), pillars=pil,
        t_head=section_head(t["eyebrow"], t["title"], '<p class="muted" style="max-width:52ch;margin:0">{}</p>'.format(text(t["text"]))),
        members=members, c_eyebrow=text(cta["eyebrow"]), c_title=text(cta["title"]), c_btn=btn(cta["button"]))


def contact(site, page):
    c = site["contact"]
    lst = ('<ul class="contact-list"><li><small>Email</small><a href="mailto:{e}">{e}</a></li>'
           '<li><small>Phone</small><a href="tel:{tel}">{p}</a></li><li><small>Studio</small><span>{s}</span></li>{li}</ul>').format(
        e=esc(c["email"]), tel=esc(re.sub(r"[^0-9+]", "", c["phone"])), p=esc(c["phone"]), s=text(c["studio"]),
        li=('<li><small>Follow</small><a href="{}" rel="noopener" target="_blank">LinkedIn</a></li>'.format(url(c["linkedin"])) if c.get("linkedin") else ""))
    f = page["form"]
    if f.get("enabled") and f.get("action"):
        opts = "".join("<option>{}</option>".format(esc(o)) for o in f["project_types"])
        right = """<form action="{a}" class="form" method="post">
<div aria-hidden="true" class="hp"><label>Website <input autocomplete="off" name="website" tabindex="-1" type="text"></label></div>
<div><label for="f-name">Name</label><input autocomplete="name" id="f-name" name="name" required></div>
<div><label for="f-email">Email</label><input autocomplete="email" id="f-email" name="email" required type="email"></div>
<div class="full"><label for="f-type">Project type</label><select id="f-type" name="project_type">{o}</select></div>
<div class="full"><label for="f-msg">Tell us about your project</label><textarea id="f-msg" name="message" required></textarea></div>
<div class="full"><button class="btn" type="submit">Send message <span class="arr">→</span></button></div>
</form>""".format(a=url(f["action"]), o=opts)
    else:
        right = '<p class="lead">Tell us about the space you imagine.</p><p class="muted">Write to the studio and we will reply within two working days.</p><a class="btn" href="mailto:{}">Email the studio <span class="arr">→</span></a>'.format(esc(c["email"]))
    return '{}<section class="section"><div class="wrap contact-grid"><div class="reveal">{}</div><div class="reveal">{}</div></div></section>'.format(page_hero(page["hero"]), lst, right)


def portfolio(site, page, projects):
    filters = '<button class="is-active" data-filter="*">All</button>' + "".join(
        '<button data-filter="{}">{}</button>'.format(esc(t["slug"]), esc(t["label"])) for t in projects["types"])
    extra = '<div class="section-head" style="margin:50px 0 0"><p class="muted" style="max-width:52ch;margin:0">{}</p><div aria-label="Filter projects" class="filters" role="group">{}</div></div>'.format(text(page["hero"]["text"]), filters)
    return '{}<section class="section" style="padding-top:clamp(50px,6vw,80px)"><div class="wrap"><div class="grid" data-grid>{}</div></div></section>'.format(
        page_hero(page["hero"], extra=extra), "".join(card(p, projects) for p in projects["items"]))


def project(site, p, projects):
    items = projects["items"]
    i = items.index(p)
    prev, nxt = items[i - 1], items[(i + 1) % len(items)]
    tl = type_label(projects, p["type"])
    meta = []
    if p.get("property") and p["property"] != p["title"]:
        meta.append(("Property", p["property"]))
    if p.get("location"):
        meta.append(("Location", p["location"]))
    meta += [("Sector", tl), ("Scope", p.get("scope") or "Interior design")]
    out = [page_hero({"eyebrow": tl, "title": p["title"]}, p["cover"]),
           '<div class="wrap"><dl class="project-meta">{}</dl></div>'.format(" ".join("<div><dt>{}</dt><dd>{}</dd></div>".format(esc(k), text(v)) for k, v in meta))]
    if p.get("description") or p.get("details"):
        left = '<div class="reveal"><span class="eyebrow">The project</span><div class="entry" style="margin-top:28px">{}</div></div>'.format(paras(p.get("description") or [], "")) if p.get("description") else "<div></div>"
        right = '<div class="reveal"><span class="eyebrow">Facts</span><ul class="details" style="margin-top:28px">{}</ul></div>'.format(
            "".join("<li><span>{}</span><span>{}</span></li>".format(text(k), text(v)) for k, v in p["details"])) if p.get("details") else ""
        out.append('<section class="section" style="padding-bottom:clamp(50px,7vw,90px)"><div class="wrap split split--top">{}{}</div></section>'.format(left, right))
        pad = "padding-top:0"
    else:
        pad = "padding-top:clamp(60px,8vw,100px)"
    if p.get("gallery"):
        out.append('<section class="section" style="{}"><div class="wrap"><div class="gallery" data-lightbox>{}</div></div></section>'.format(
            pad, "".join('<a href="{0}"><img src="{0}" alt="{1} — image {2}" loading="lazy" decoding="async"></a>'.format(asset(g), esc(p["title"]), n + 1) for n, g in enumerate(p["gallery"]))))
    out.append('<nav aria-label="More projects" class="project-nav"><a href="{}"><small>← Previous</small><strong>{}</strong></a><a href="{}"><small>Next →</small><strong>{}</strong></a></nav>'.format(
        project_url(prev), text(prev["title"]), project_url(nxt), text(nxt["title"])))
    return "\n".join(out)
