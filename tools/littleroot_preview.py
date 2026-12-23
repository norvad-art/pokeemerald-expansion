#!/usr/bin/env python3
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patch_littleroot import patch_littleroot

MAP_WIDTH = 20
MAP_HEIGHT = 20
NUM_TILES_IN_PRIMARY = 512
NUM_METATILES_IN_PRIMARY = 512

PRIMARY_DIR = Path("data/tilesets/primary/general")
SECONDARY_DIR = Path("data/tilesets/secondary/petalburg")

def load_jasc_pal(pal_path):
    lines = pal_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    colors = []
    for line in lines[3:]:
        parts = line.strip().split()
        if len(parts) == 3:
            colors.append((int(parts[0]), int(parts[1]), int(parts[2]), 255))
    while len(colors) < 16:
        colors.append((0, 0, 0, 255))
    return colors[:16]

def load_palettes():
    pals = []
    for i in range(6):
        pals.append(load_jasc_pal(PRIMARY_DIR / "palettes" / f"{i:02d}.pal"))
    for i in range(6, 13):
        pals.append(load_jasc_pal(SECONDARY_DIR / "palettes" / f"{i:02d}.pal"))
    while len(pals) < 16:
        pals.append([(0, 0, 0, 255)] * 16)
    return pals

def load_tileset_image(png_path):
    img = Image.open(png_path)
    if img.mode != "P":
        img = img.convert("P")
    return img

def slice_8x8_tiles(img):
    w, h = img.size
    tiles = []
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            crop = img.crop((tx, ty, tx + 8, ty + 8))
            tiles.append(list(crop.getdata()))
    return tiles

def render_8x8(tile_idx, pal_idx, xflip, yflip, pri_tiles, sec_tiles, pals, transparent=False):
    if tile_idx < NUM_TILES_IN_PRIMARY:
        pixels = pri_tiles[tile_idx] if tile_idx < len(pri_tiles) else [0] * 64
    else:
        s_idx = tile_idx - NUM_TILES_IN_PRIMARY
        pixels = sec_tiles[s_idx] if s_idx < len(sec_tiles) else [0] * 64

    pal = pals[pal_idx % 16]
    out = Image.new("RGBA", (8, 8))
    out_px = []
    for py in range(8):
        sy = 7 - py if yflip else py
        for px in range(8):
            sx = 7 - px if xflip else px
            c = pixels[sy * 8 + sx] & 0x0F
            if transparent and c == 0:
                out_px.append((0, 0, 0, 0))
            else:
                out_px.append(pal[c])
    out.putdata(out_px)
    return out

def render_metatile(meta_id, pri_meta, sec_meta, pri_tiles, sec_tiles, pals):
    if meta_id < NUM_METATILES_IN_PRIMARY:
        raw = pri_meta[meta_id * 16 : (meta_id + 1) * 16]
    else:
        s_id = meta_id - NUM_METATILES_IN_PRIMARY
        raw = sec_meta[s_id * 16 : (s_id + 1) * 16]

    if len(raw) < 16:
        return Image.new("RGBA", (16, 16), (255, 0, 255, 255))

    entries = struct.unpack("<8H", raw)
    canvas = Image.new("RGBA", (16, 16))
    offsets = [(0, 0), (8, 0), (0, 8), (8, 8)]
    for layer in range(2):
        for q in range(4):
            val = entries[layer * 4 + q]
            t_idx = val & 0x03FF
            xflip = bool((val >> 10) & 1)
            yflip = bool((val >> 11) & 1)
            p_idx = (val >> 12) & 0x0F
            tile_img = render_8x8(t_idx, p_idx, xflip, yflip, pri_tiles, sec_tiles, pals, transparent=(layer == 1))
            canvas.alpha_composite(tile_img, offsets[q])
    return canvas

def build_metatile_cache():
    pals = load_palettes()
    pri_tiles = slice_8x8_tiles(load_tileset_image(PRIMARY_DIR / "tiles.png"))
    sec_tiles = slice_8x8_tiles(load_tileset_image(SECONDARY_DIR / "tiles.png"))
    pri_meta = (PRIMARY_DIR / "metatiles.bin").read_bytes()
    sec_meta = (SECONDARY_DIR / "metatiles.bin").read_bytes()

    total_pri = len(pri_meta) // 16
    total_sec = len(sec_meta) // 16
    cache = {}
    for m in range(total_pri):
        cache[m] = render_metatile(m, pri_meta, sec_meta, pri_tiles, sec_tiles, pals)
    for m in range(total_sec):
        cache[NUM_METATILES_IN_PRIMARY + m] = render_metatile(NUM_METATILES_IN_PRIMARY + m, pri_meta, sec_meta, pri_tiles, sec_tiles, pals)
    return cache

def render_map_png(map_bin_path, out_png_path, cache, draw_grid=True):
    data = Path(map_bin_path).read_bytes()
    print(f"{map_bin_path}: {len(data)} bytes")
    grid = list(struct.unpack(f"<{MAP_WIDTH * MAP_HEIGHT}H", data))
    patch_littleroot(grid, x0=13, y0=12, sign_pos=(16, 16))

    img = Image.new("RGBA", (MAP_WIDTH * 16, MAP_HEIGHT * 16))
    for y in range(MAP_HEIGHT):
        for x in range(MAP_WIDTH):
            meta_id = grid[y * MAP_WIDTH + x] & 0x03FF
            tile_img = cache.get(meta_id)
            if tile_img:
                img.paste(tile_img, (x * 16, y * 16))

    if draw_grid:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for x in range(0, MAP_WIDTH + 1):
            alpha = 140 if x % 5 == 0 else 45
            draw.line([(x * 16, 0), (x * 16, MAP_HEIGHT * 16)], fill=(255, 255, 255, alpha), width=1)
        for y in range(0, MAP_HEIGHT + 1):
            alpha = 140 if y % 5 == 0 else 45
            draw.line([(0, y * 16), (MAP_WIDTH * 16, y * 16)], fill=(255, 255, 255, alpha), width=1)
        for x in range(0, MAP_WIDTH, 5):
            draw.text((x * 16 + 2, 1), str(x), fill=(255, 255, 0, 230))
        for y in range(5, MAP_HEIGHT, 5):
            draw.text((2, y * 16 + 1), str(y), fill=(255, 255, 0, 230))
        img = Image.alpha_composite(img, overlay)

    img.save(out_png_path)
    print(f"Saved {out_png_path}")

def render_tileset_reference(out_png_path, cache):
    cols = 16
    max_id = max(cache.keys())
    rows = (max_id // cols) + 1
    cell_w, cell_h = 44, 30
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (28, 28, 34, 255))
    draw = ImageDraw.Draw(sheet)
    for meta_id, tile_img in sorted(cache.items()):
        r = meta_id // cols
        c = meta_id % cols
        px = c * cell_w + 14
        py = r * cell_h + 11
        sheet.paste(tile_img, (px, py))
        draw.text((c * cell_w + 3, r * cell_h + 1), f"{meta_id:03X}", fill=(220, 220, 220, 255))
    sheet.save(out_png_path)
    print(f"Saved {out_png_path}")

if __name__ == "__main__":
    out_dir = Path("map_previews")
    out_dir.mkdir(exist_ok=True)
    cache = build_metatile_cache()

    bin_path = "data/layouts/LittlerootTown/map.bin"
    if Path(bin_path).exists():
        render_map_png(bin_path, out_dir / "preview_LittlerootTown.png", cache, draw_grid=True)

    render_tileset_reference(out_dir / "preview_tileset_reference.png", cache)
