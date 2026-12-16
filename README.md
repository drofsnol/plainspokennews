# Plain Spoken News — plainspokennews.com

Static site served by GitHub Pages from `main`. **Don't edit the generated pages by hand.**

## How to add or update a story
1. Write `content/articles/<id>.html` (id = short lowercase words joined by hyphens). Start it with a meta block:
   ```
   <!--meta
   {"id": "fed-rate-decision", "headline": "...", "category": "Economy",
    "date": "2026-12-09", "time": "14:30", "dek": "One-sentence summary.",
    "byline": "Plain Spoken News · Dec. 9, 2026", "card": "cards/fed-rate-decision.png"}
   -->
   ```
   then the body: `<p>` paragraphs, `<h3>` section heads, tables in `<div class="tbl"><table>…</table></div>` followed by `<p class="note">…</p>`, and a `<h3>Sources</h3>` + `<ul class="src">` list. Copy an existing article's patterns. Link to another story with `{{url:<id>}}`.
   To update a story, edit its file, keep the same id and date, and change the byline to "Plain Spoken News · Updated <date>".
   **Plainly put check (every new story):** decide whether readers need background to follow it (how a process works, what a program is, why a place matters). If an explainer in `content/explainers/` fits, add `"background": ["<explainer id>"]` to the story's meta. If none fits but the topic will keep coming up, write a new explainer first (see below), then link it. If the story needs no background, leave the field out.
2. Card image (optional, needed for Facebook posts): `python3 tools/make_card.py card.json cards/<id>.png` where card.json is `{"label","date","headline","deck"}`.
   Old Reel format (no longer used by the daily task; daily vertical video for Facebook): `python3 tools/make_reel.py reel.json reels/<id>.mp4` where reel.json is `{"label","date","headline","facts":[3 short sentences]}`. Writes the MP4 (1080x1920, about 24 s, silent audio track) and a cover `reels/<id>.jpg`. It exits with a warning if text overflows; shorten and rerun. Once pushed, the video is at `https://plainspokennews.com/reels/<id>.mp4`. 
   Reel, voiced format (used by the daily task from Dec. 10, 2026): `python3 tools/make_bed.py /tmp/bed.wav 60`, then `python3 tools/make_reel_v2.py reel2.json reels/<id>.mp4 --engine kokoro --model <kokoro model.onnx> --voices <voices.npz> --voice af_heart|am_michael --speed 1.12|1.17 --music /tmp/bed.wav`. reel2.json is `{"label","date","beats":[...]}`; the beat kinds (hook, vote, statement, list, outro) and their fields are listed at the top of the script, and an example is in `tools/reel2-example.json`. Each beat has a `say` line that is read aloud and shown as captions (`caption` overrides the on-screen text, e.g. for the web address). Needs `pip install kokoro-onnx soundfile playwright` and the Kokoro-82M ONNX model from Hugging Face (onnx-community/Kokoro-82M-v1.0-ONNX: `onnx/model.onnx` plus `voices/af_heart.bin` and `voices/am_michael.bin`, packed into an .npz of float32 arrays shaped (510, 1, 256)). Aim for 40 to 55 seconds. Writes the MP4 and a cover `reels/<id>.jpg`. Reel files older than 14 days can be deleted.
   Instagram carousel (the Instagram version of each Facebook story post): `python3 tools/make_carousel.py carousel.json carousels/<id>/` where carousel.json is `{"label","date","headline","deck","slides":[{"title","text"}, …4 to 8]}`. Writes 01.png, 02.png, … (1080x1350): a cover, one slide per entry, and a "link in bio" slide. Exits with a warning if text overflows. Once pushed, slides are at `https://plainspokennews.com/carousels/<id>/01.png` and so on. Carousel folders older than 14 days can be deleted.
3. Front-page lead: `content/front.html` (its meta names the lead id). The "More stories" grid fills itself with the six newest other stories.
4. Build: `python3 tools/build.py`. It checks for missing fields and broken links and stops with `BUILD ERROR` if anything is wrong.
5. Commit everything (`git add -A`) and push to `main`.

Each article ends up at `/<yyyy>/<mm>/<id>/` with its own share preview (the card image). The build also writes `/stories/`, `/about/`, `/privacy/`, `/terms/`, `sitemap.xml`, `robots.txt` and `feed.xml`.

## Site icon
The icon in the browser tab (`favicon.svg`, `favicon.ico`, `apple-touch-icon.png` at the top of the site) is made by `python3 tools/make_icons.py` (needs `pip install fonttools pillow`). Only rerun it to change the design; the build adds the links to every page.

## Plainly put (background explainers)
Evergreen pieces at `/plainly-put/<id>/`, written to the style guide. Add `content/explainers/<id>.html` starting with a meta block:
```
<!--meta
{"id": "government-shutdowns", "title": "How a government shutdown works", "subject": "Congress",
 "dek": "One-sentence summary.", "reviewed": "2026-12-08"}
-->
```
then the body like an article: plain prose, `<h3>` sections, "The case each side makes" where there is a live policy dispute, and a Sources list. `subject` groups it on the index page. When you change an explainer or a story makes it out of date, update it and its `reviewed` date. Link to an explainer from text with `{{explainer:<id>}}`; a story shows explainers in a "Plainly put" box by listing them in its `background` meta. Each explainer page lists the stories that link to it.


## Privacy policy and Terms of use
`content/privacy.html` and `content/terms.html` (linked from every page's footer) describe what the site actually does: no analytics, no cookies, no third-party scripts, fonts served from `assets/fonts/`. **If you ever add something that collects data or loads from another company (analytics, a newsletter form, an embedded video or post, Google Fonts), update the Privacy policy and its date in the same change.**
