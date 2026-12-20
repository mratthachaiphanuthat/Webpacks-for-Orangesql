---
name: orangesql-webpack
description: Build or convert a website into an OrangeSQL webpack (orangesql-webpack/1) - a GitHub repo with its own design, data and Python editor pack that OrangeSQL deploys from Projects.
---

# OrangeSQL webpack standard (orangesql-webpack/1)

OrangeSQL is a posting CMS: it stores posts and pages and shows them through a theme. It has no
template editor of its own. A **webpack** is a GitHub repository that carries a whole site design
**and the editor for that design**. OrangeSQL deploys it from *Projects* (paste the repo link, press
Deploy). Without its editor a webpack is a static site; with it, the site owner edits everything in a
browser and publishes again.

Use this skill when an AI tool creates a site template for OrangeSQL, or converts an existing site
(WordPress, HTML, another CMS) into one. `lujo-noir` in this repository is the reference pack.

## Rules that never change

1. **OrangeSQL runs no code from the repo.** It only reads `themes/`, `content/content.json` and
   `content/media/`. All Python in a pack runs on the editor's computer, never on the server.
2. **Content lives in `data/` as JSON.** Templates and pages are *built* from it. Never hand-edit
   the built files.
3. **The editor is described by `editor/schema.json`.** The pack's own `editor/editor.py` reads it
   today; OrangeSQL's future standard project editor will read the same schema, so keep it accurate.
4. **No raw HTML in data.** Text is escaped when rendered. Allowed marks: `*italic*`, `**bold**`,
   new line = line break. Links allow only `/`, `#`, `https://`, `http://`, `mailto:`, `tel:`.
5. **Escape braces** (`{` `}`) when writing data into Django templates, and wrap baked page bodies in
   `{% verbatim %}`, so content can never become template code.
6. **Self-host fonts** that allow it (SIL OFL, Apache) in `content/media/<pack-id>/fonts/` with their licence files.
   Do not ship commercial fonts or code from paid themes unless the owner holds the licence.
   Never load Google Fonts or other trackers from visitors' browsers (GDPR).
7. **Standard library only** for editor Python (Python 3.9+), so it runs anywhere with `python`.
8. **No comment features, no builder/plugin markup** (Elementor, Revslider and the like). Keep clean
   semantic HTML and one CSS file.

## Repository layout

```
webpack.json                    manifest (format, id, name, version, routes, editor commands)
SKILL.md                        this standard
README.md                       how the owner edits and deploys this pack
data/site.json                  site-wide settings: name, menu, contact, footer
data/pages/<page>.json          one file per page (home.json is required)
data/<collection>.json          lists such as projects: {"types": [...], "items": [...]}
editor/schema.json              editable fields (orangesql-editor/1)
editor/render.py                data -> HTML (one function per page type)
editor/build.py                 writes the OrangeSQL output below, and dist/preview/ with --preview
editor/editor.py                local web editor: forms from the schema, save, rebuild, preview, publish
editor/fetch_media.py           copies remote images into the pack's images/ folder
themes/default/templates/       BUILT: base.html, home.html, detail.html
content/content.json            BUILT: OrangeSQL pages (core.post fixture)
content/media/<pack-id>/        the pack's files, served at /media/<pack-id>/ (one copy only):
  css/style.css                   the design
  js/main.js                      small vanilla JS only (menu, slider, filters, lightbox)
  fonts/                          self-hosted fonts + fonts.css + licences
  images/                         images the pack owns (uploads land here; resize to <= 1800 px)
```

## What OrangeSQL gives the templates

- `base.html` is loaded as `core/base.html`. It must define `{% block title %}` and `{% block content %}`.
  `request` is available (use `request.path` for the active menu item).
- `home.html` (`/`) gets `posts` (published posts, newest first).
- `detail.html` (`/<slug>/`) gets `post` (`title`, `slug`, `body`, `kind`, `created`). Always output
  `{{ post.body_html }}`: it returns imported pages as their built HTML (`post.is_built` is true) and
  turns text typed in the admin into safe paragraphs with the images added by the uploader
  (`![alt](/media/…)` lines). Use `{% if post.is_built %}` to skip your page header for built pages.
  (OrangeSQL 0.2+.)
- Images uploaded in the admin are files under `/media/uploads/YYYY/MM/`; the image library indexes
  them and every image a deploy copies into `/media/`.
- Files in `content/media/` are served at `/media/`.
- Slugs are one segment: a collection item `foo` lives at `/foo/`, so reserve page slugs
  (`about`, `contact`, `portfolio`, `admin`, `media`, `static`, `deploy`, `account`).

## content/content.json

A list of `core.post` records. Use `kind: "page"`, `status: "published"`, a unique `slug`, and
`author: ["<username>"]` (falls back to the user who deploys). Records with the same slug are updated
on each deploy. Use high `pk` values (1000+) so they never collide with posts made in the admin.

## editor/schema.json (orangesql-editor/1)

```json
{"format": "orangesql-editor/1", "pack": "<id>", "build": "python editor/build.py --preview",
 "documents": [
   {"id": "home", "label": "Home page", "file": "data/pages/home.json", "fields": [ ... ]},
   {"id": "projects", "label": "Projects", "file": "data/projects.json",
    "collection": "items", "item_label": "title", "new_item": { ... }, "fields": [ ... ]}]}
```

Field: `{"key", "label", "type", "help"?}`. Types:

| type | value | notes |
|---|---|---|
| `text` | string | one line; marks allowed |
| `textarea` | string | multi-line; marks allowed |
| `url`, `email` | string | link checks applied at render |
| `slug` | string | lower-case letters, numbers, dashes |
| `number` | integer | |
| `boolean` | true/false | |
| `select` | string | `options: [...]` or `options_from: "<key in the same file>"` (list of `{slug,label}`) |
| `image` | string | `images/<file>` inside the pack, or a full https URL; editor offers upload |
| `pair` | [a, b] | `labels: ["Fact", "Value"]` |
| `group` | object | `fields: [...]` |
| `list` | array | `item: <field without key>`, optional `item_label` for groups |

Every key in a data file that a visitor can see must appear in the schema.

## Building a pack (AI tool checklist)

1. Collect the real content (pages, collections, contact details) into `data/` JSON. Keep wording
   from the source; drop demo filler, trackers, comments and builder markup.
2. Write `content/media/<pack-id>/css/style.css` and minimal `js/main.js`. Respect `prefers-reduced-motion`.
3. Write `editor/render.py`: one function per page type, everything escaped, using `asset()` for
   images and `url()` for links. A `layout(site, title, body, current, theme)` function produces both
   the Django `base.html` (`theme=True`) and static preview pages.
4. Write `editor/schema.json` covering every visible field.
5. Copy `editor/build.py`, `editor/editor.py` and `editor/fetch_media.py` from the reference pack and
   change only the pack id and page list.
6. Run `python editor/build.py --preview`, open `dist/preview/index.html` (serve the folder) and
   compare with the source design at desktop and phone widths.
7. Commit the built `themes/` and `content/` too (OrangeSQL deploys what is in the repo), but not `dist/`.
   Keep the repo download under 50 MB (OrangeSQL's deploy limit): resize photos, never keep two copies.
8. In OrangeSQL: *Projects > Add* the repo URL and branch, then *Deploy*. Optional: add the push
   webhook so every publish from the editor deploys automatically.
