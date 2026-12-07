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
2. Card image (optional, needed for Facebook posts): `python3 tools/make_card.py card.json cards/<id>.png` where card.json is `{"label","date","headline","deck"}`.
   Reel (daily vertical video for Facebook): `python3 tools/make_reel.py reel.json reels/<id>.mp4` where reel.json is `{"label","date","headline","facts":[3 short sentences]}`. Writes the MP4 (1080x1920, about 24 s, silent audio track) and a cover `reels/<id>.jpg`. It exits with a warning if text overflows; shorten and rerun. Once pushed, the video is at `https://plainspokennews.com/reels/<id>.mp4`. Reel files older than 14 days can be deleted.
   Instagram carousel (the Instagram version of each Facebook story post): `python3 tools/make_carousel.py carousel.json carousels/<id>/` where carousel.json is `{"label","date","headline","deck","slides":[{"title","text"}, …4 to 8]}`. Writes 01.png, 02.png, … (1080x1350): a cover, one slide per entry, and a "link in bio" slide. Exits with a warning if text overflows. Once pushed, slides are at `https://plainspokennews.com/carousels/<id>/01.png` and so on. Carousel folders older than 14 days can be deleted.
3. Front-page lead: `content/front.html` (its meta names the lead id). The "More stories" grid fills itself with the six newest other stories.
4. Build: `python3 tools/build.py`. It checks for missing fields and broken links and stops with `BUILD ERROR` if anything is wrong.
5. Commit everything (`git add -A`) and push to `main`.

Each article ends up at `/<yyyy>/<mm>/<id>/` with its own share preview (the card image). The build also writes `/stories/`, `/about/`, `sitemap.xml`, `robots.txt` and `feed.xml`.
