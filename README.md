# Shiba Barista Latte Art Sprint

[![make.fun bounty](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![rank](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/maelaozera/shiba-barista-latte-art-ef81c17f/rank.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![reward](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/maelaozera/shiba-barista-latte-art-ef81c17f/reward.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)

A focused Shiba Inu barista, bandana on and tongue out in concentration,
pours steamed milk from a stainless pitcher into a big ceramic cup,
finishing a rosetta-and-heart latte art pattern in a warm little cafe.

## Run

```sh
python3 -P -s main.py            # writes /output/entry.png
python3 -P -s main.py out.png    # writes to the given path instead
```

The program uses only the Python 3 standard library: no packages, no
external assets, and no network access.

## How it draws

`main.py` carries a small scanline rasterizer (ellipses, polygons, thick
curves, rotated shapes) and paints the whole scene procedurally on a
2048x2048 canvas, then box-downscales it to a 1024x1024 PNG for clean
anti-aliased edges. The PNG is encoded by hand with `zlib` and `struct`.
Every shape, from the curled tail and paw name tag to the milk stream and
the rosetta leaves, is drawn from code in this repository.
