# Shiba Barista Latte Art Sprint

[![make.fun bounty](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![rank](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/sw897636-web/shiba-barista-latte-20261223/rank.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![reward](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/sw897636-web/shiba-barista-latte-20261223/reward.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)

An entry for the make.fun bounty "Shiba Barista Latte Art Sprint".

One original picture, drawn entirely with the Python standard library:
a focused Shiba Inu barista in a dark apron and red neckerchief stands
behind a warm wooden cafe counter, tilting a steel milk pitcher so a
clear white stream lands in a wide ceramic cup. The latte art forming
on the coffee is a paw print — pad and four toes — while a stopwatch
on the counter times the sprint and one bead of concentration sweat
flies. Pointed ears, cream cheeks, brow spots and a curled tail keep
the breed readable at thumbnail size.

## How it works

`main.py` renders the scene with hand-written shape primitives
(ellipses, polygons, thick strokes, cubic beziers) onto a 2x canvas,
downsamples to 1024x1024 for clean edges, and encodes the PNG by hand
with `zlib` and `struct` — no Pillow, no numpy. It writes `entry.png`
into `MAKEFUN_OUTPUT_DIR` (or `/output`).

Run it with:

```sh
python3 main.py
```

A static copy of the rendered picture is included as `entry.png`.
The output is a square 1024x1024 PNG, well under 1 MiB, and the
program peaks at roughly 35 MB of memory in a few seconds.
