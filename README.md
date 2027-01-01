# Cleo: the project website

The website of [Cleo](https://github.com/NotCleo/JS-PE), a programmable protocol emulator chip: https://notcleo.github.io/cleo/

The start page is a map of the project. Each node of the map opens one page with everything on its subject: the documents of JS-PE that belong to it, made from their Markdown at build time, or the gallery of diagrams and waveforms.

## Build

- `./site.sh` builds the site from JS-PE's main into `_site/` and checks it. View it: `python3 -m http.server -d _site`, then open http://localhost:8000.
- `./site.sh submission-v2` builds it from a tag. To publish that build: `gh workflow run site.yaml -f ref=submission-v2`. To stay on the tag, write its name into `site/REF`; otherwise the next push publishes main again.
- Needs git and Python 3.12 or newer. The script clones JS-PE into `JS-PE/` (ignored by git) and only fetches there.
- `.github/workflows/site.yaml` builds and checks every pull request (the site is the run's artifact `github-pages`) and publishes main. The Pages source of the repository must be "GitHub Actions" (Settings, Pages).
- A change in JS-PE does not start a build here: run the workflow by hand.

## The site's files, in `site/`

- `nav.toml`: the nodes, their places and arrows on the map, and which documents of JS-PE are on which page, in reading order. A document is named nowhere else. One section of a document can stand on another page: `file.md#section`. A new document of JS-PE that is not listed goes to the end of Overview, with a warning.
- `build.py`: fetches JS-PE, writes one page per node, copies the pictures they use, makes the search index (Pagefind). An `#anchor` keeps its name; when two documents of a page have the same one, the later gets the name of its document in front. Links to a document go to its place here, links to other files go to GitHub at the same commit or tag.
- The page `sim/` is made by JS-PE's [web/sim/build.sh](https://github.com/NotCleo/JS-PE/blob/main/web/sim/README.md), with Docker; `build.py` only puts it into the frame of this site. A JS-PE tag without `web/sim/` has no simulator.
- `md.py`: Markdown to HTML with GitHub's anchors. `gallery.py`: the drawings and waveforms of `gallery/`; the step lists of JS-PE's `diagrams/README.md` stand below their pictures. `graph.py`: the map.
- `check.py`: every link, anchor and picture of `_site/`, that there is no page besides those of the map, and every old address.
- `assets/`: styles, scripts, fonts (IBM Plex, with its licence). Nothing is loaded from other sites, except the CI badges of JS-PE's README, which come from GitHub.

## Old addresses

- Until January 2027 the site was `https://notcleo.github.io/cleo-gallery/`. The repository [cleo-gallery](https://github.com/NotCleo/cleo-gallery) now only sends each of its addresses, with the `#anchor`, to the same path under `/cleo/`.
- In December 2026 every document had a page of its own, such as `docs/architecture.html`. These addresses, with their `#anchors`, lead to the same text on the page of its node. The numbers that the documents have since January 2027 are not in them.

- The gallery was the start page until December 2026. It is now `gallery/`. `https://notcleo.github.io/cleo/#<id>` still works: the start page sends every `#id` on to `gallery/#id`. Without JavaScript it cannot do that; it then says to open `gallery/` and add the `#id` there. All files of this repository are served at their old addresses.

## The gallery's files

- `index.html`: texts of the gallery: the sections with their fixed ids, intros and links to the docs of JS-PE. `site/gallery.py` puts them, the pictures of `manifest.json` and the waveforms of `waves/waves.json` and `waves/signals.json` into `gallery/`. The file also still works as a page of its own.
- `anchors.txt`: every id that can be linked to, `https://notcleo.github.io/cleo/#<id>`. Ids are not renamed: an old one stays as a second id of the same place.
- `video/cleo_history.mp4`, `video/cleo_history.gif`, `video/history_poster.jpg`: Gource video of JS-PE's commit history (2x speed, 1920x1080) and its 480 px preview GIF; made by hand, not by `build.sh`; embedded at the top of the page.
- `video/cleo_diagrams.mp4`: highlights (the `highlights` list in `gallery.json`), 10 s each, 1920x1080; embedded on the page.
- `build.sh [SRC]`: copies the PNGs and their list from JS-PE's `diagrams/` (default `../JS-PE/diagrams`; the repository holds only SVGs, so first run `python3 diagrams/gen/run.py && python3 diagrams/gen/package.py` there for `_registry.json` and `build/png/`) and rewrites `img/`, `manifest.json` and the video. Needs python3 and ffmpeg with libx264 (`FFMPEG=<path>` to choose one).
- The numbered folders and the list of all drawings are described in JS-PE's [diagrams/README.md](https://github.com/NotCleo/JS-PE/blob/main/diagrams/README.md).
- `gallery.json`: which diagram goes into which section, `doc_names` (JS-PE docs that got a new name, with the section; `build.sh` stops when a file or section that `gallery.json` or `index.html` links to does not exist, except files in `planned`), excluded diagrams, video highlights, and per diagram its section, description and source links in JS-PE. A diagram without an entry gets its first step as description.
- `waves/`: the Waveforms section. `gen.py` reads the ISS recordings of a JS-PE checkout (made there by `scripts/power_scn.py record` and `scripts/cycles.py record`); `decode.py` finds one transaction per mode and decodes it from the pads (checked against the bytes the host saw, and CRC or parity); `draw.py` draws each panel as SVG from its own VCD, in Surfer's look; `waves/img/` and `waves.json` are what the page reads. `gen.py <entry or scenario id>` redraws only those files. `pads.py`: pad names per program and the entries. `signals.py` (run it after `gen.py`, and after a change of the sections or the diagrams) writes the signal tables, with pins and directions from the assembled programs, to `signals.json`, and `anchors.txt`. Needs only JS-PE's `.venv`. `waves/fonts/`: Ubuntu Light and Hack with their licences. `build.sh` does not touch it.

## Licence

Apache-2.0, see [LICENSE](LICENSE). The drawings and texts come from [JS-PE](https://github.com/NotCleo/JS-PE), which has the same licence. The fonts keep their own licences, next to the files in `site/assets/fonts/` and `waves/fonts/`.
