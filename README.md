# Webpacks for OrangeSQL

A **webpack** is a complete site design for OrangeSQL that brings its own editor. OrangeSQL handles
posting; a webpack adds the look, the pages and a Python editor for them. The format is described in
[SKILL.md](SKILL.md) so AI tools that create templates produce packs OrangeSQL understands.

This repository holds **LUJO Noir**, extracted from lujocollective.com/prod: home with hero slider,
studio intro, selected work, dream space and clients; About (philosophy and team); Contact;
Portfolio with sector filters; and 13 project pages with facts, gallery and lightbox.

## Edit the site

Needs Python 3.9 or newer, nothing to install.

```
git clone https://github.com/mratthachaiphanuthat/Webpacks-for-Orangesql.git
cd Webpacks-for-Orangesql
python editor/editor.py
```

Your browser opens the editor at http://127.0.0.1:8800. Change text, swap or upload images, add,
reorder or delete projects, then **Save and rebuild** and check **Preview**. **Publish** commits and
pushes to GitHub.

Text marks: `*italic*`, `**bold**`; a new line in a box becomes a line break.

## Put it on an OrangeSQL site

1. OrangeSQL admin > **Projects** > Add: paste this repo's link, branch `main`.
2. Press **Deploy**. Pages appear at `/`, `/about/`, `/contact/`, `/portfolio/` and `/<project>/`.
3. Optional: turn on auto deploy and add the webhook shown on the project page in GitHub, so every
   Publish from the editor goes live by itself.

## Images

The project photos are still linked from lujocollective.com. To make the pack independent of that
site, run `python editor/fetch_media.py` on a computer that can download them (or copy the files from
the old site's `wp-content/uploads` folder into `assets/images/` with the same year/month folders),
then rebuild and publish. Team photos are not public on the old site; upload them in the editor
(About page > Team).

## Files

| Path | What it is |
|---|---|
| `data/` | All content, as JSON. The editor writes here. |
| `assets/` | CSS, JS, self-hosted fonts (SIL OFL) and pack images |
| `editor/` | The editor pack: schema, renderer, build, local editor, media fetcher |
| `themes/`, `content/` | Built output that OrangeSQL deploys. Do not edit by hand. |
| `webpack.json` | Manifest |

The contact form stays off until OrangeSQL has a form handler; visitors get an email button instead.
Turn it on in the editor (Contact page > Contact form) once a handler URL exists.

OrangeSQL is created by Mr. Atthachai Phanuthat.
