# Demo video

- `capture.py`: runs the JS-PE tools (assembler, host library on the simulated board, scenarios, use-case test, new-protocol template) and records their output and the pads to `data/*.json`. The command is in its header. It writes nothing into JS-PE. Job `proto` needs a throw-away clone of JS-PE and `fst2vcd` (GTKWave).
- `kit.py`, `scenes.py`: drawing helpers and the scenes; each scene is a function of its time. All log lines and waveforms come from `data/`.
- `data/layout_plain.png`: the layout map of JS-PE (`scripts/layout_map.py`) without its small labels.
- `render.py`: `python render.py stills` writes `stills/`; `python render.py check` fails if any text of any scene is smaller than 20 px. Needs `skia-python` and the Inter and DejaVu Sans Mono fonts.
- `stills.html`: the stills on one page, not linked from the gallery.
- The other files here belong to the project history and diagram videos, see the main [README](../README.md).
