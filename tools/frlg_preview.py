#!/usr/bin/env python3
import argparse
import json
import re
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw

LAYOUTS_JSON = Path("data/layouts/layouts.json")
TILESET_HEADERS_H = Path("src/data/tilesets/headers.h")
TILESET_GRAPHICS_H = Path("src/data/tilesets/graphics.h")

# FRLG hardware constants
NUM_TILES_IN_PRIMARY = 640
NUM_METATILES_IN_PRIMARY = 640
PRIMARY_PAL_COUNT = 7   # 00.pal - 06.pal
TOTAL_BG_PALS = 13      # 07.pal - 12.pal from secondary


def build_tileset_dir_map():
    """Scans src/data/tilesets/ to map gTileset_* symbols to their actual folder paths."""
    gfx_to_dir = {}
    tilesets_src = Path("src/data/tilesets")

    # 1. Map every gTilesetTiles_* symbol to its directory from INCBIN paths
    if tilesets_src.exists():
        for h_file in tilesets_src.rglob("*.h"):
            text = h_file.read_text(encoding="utf-8", errors="ignore")
            for sym, path_str in re.findall(
                r"(gTilesetTiles_\w+)\s*\[\s*\]\s*=\s*INCBIN_\w+\(\s*\"([^\"]+)\"", text
            ):
                gfx_to_dir[sym] = Path(path_str).parent

    # 2. Map every gTileset_* struct to its gTilesetTiles_* symbol
    sym_to_dir = {}
    if tilesets_src.exists():
        for h_file in tilesets_src.rglob("*.h"):
            text = h_file.read_text(encoding="utf-8", errors="ignore")
            for sym, body in re.findall(
                r"const\s+struct\s+Tileset\s+(gTileset_\w+)\s*=\s*\{([^}]+)\};", text
            ):
                m = re.search(r"\.tiles\s*=\s*(gTilesetTiles_\w+)", body)
                if m and m.group(1) in gfx_to_dir:
                    sym_to_dir[sym] = gfx_to_dir[m.group(1)]

    return sym_to_dir


def resolve_tileset_dir(symbol, is_secondary, sym_to_dir):
    if symbol in sym_to_dir and sym_to_dir[symbol].exists():
        return sym_to_dir[symbol]

    sub = "secondary" if is_secondary else "primary"
    base_dir = Path(f"data/tilesets/{sub}")
    raw = symbol.replace("gTileset_", "")

    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", raw).lower().replace("__", "_")
    candidates = [
        base_dir / raw.lower(),
        base_dir / snake,
        base_dir / f"{snake}_frlg",
        base_dir / f"{raw.lower()}_frlg",
    ]
    for c in candidates:
        if c.exists():
            return c

    # Last-resort recursive scan inside data/tilesets for a matching folder name
    norm_target = re.sub(r"[^a-z0-9]", "", raw.lower())
    if Path("data/tilesets").exists():
        for folder in Path("data/tilesets").rglob("*"):
            if folder.is_dir() and (folder / "metatiles.bin").exists():
                norm_folder = re.sub(r"[^a-z0-9]", "", folder.name.lower())
                if norm_folder in (norm_target, f"{norm_target}frlg"):
                    return folder

    available = [p.name for p in base_dir.iterdir() if p.is_dir()] if base_dir.exists() else []
    raise FileNotFoundError(
        f"Could not find tileset directory for '{symbol}'. Available in {base_dir}: {available}"
    )


def snap_gba_color(c):
    """Snaps 8-bit RGB channel to 15-bit GBA BGR555 precision."""
    return (c & 0xF8) | (c >> 5)


def load_jasc_pal(pal_path):
    if not pal_path.exists():
        return [(0, 0, 0, 255)] * 16

    lines = pal_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    colors = []
    for line in lines[3:]:
        parts = line.strip().split()
        if len(parts) == 3:
            r = snap_gba_color(int(parts[0]))
            g = snap_gba_color(int(parts[1]))
            b = snap_gba_color(int(parts[2]))
            colors.append((r, g, b, 255))

    while len(colors) < 16:
        colors.append((0, 0, 0, 255))
    return colors[:16]


def load_palettes(pri_dir, sec_dir):
    pals = []
    for i in range(PRIMARY_PAL_COUNT):
        pals.append(load_jasc_pal(pri_dir / "palettes" / f"{i:02d}.pal"))
    for i in range(PRIMARY_PAL_COUNT, TOTAL_BG_PALS):
        if sec_dir:
            pals.append(load_jasc_pal(sec_dir / "palettes" / f"{i:02d}.pal"))
        else:
            pals.append([(0, 0, 0, 255)] * 16)
    while len(pals) < 16:
        pals.append([(0, 0, 0, 255)] * 16)
    return pals


def slice_8x8_tiles(png_path):
    if not png_path or not png_path.exists():
        return []

    img = Image.open(png_path)
    if img.mode not in ("P", "L"):
        raise ValueError(
            f"{png_path} is mode '{img.mode}', expected indexed ('P') or 8-bit grayscale ('L'). "
            "Converting an RGB image would scramble 4bpp palette indices."
        )

    w, h = img.size
    tiles = []
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            crop = img.crop((tx, ty, tx + 8, ty + 8))
            tiles.append(list(crop.getdata()))
    return tiles


def render_8x8(tile_idx, pal_idx, xflip, yflip, pri_tiles, sec_tiles, pals, is_top_layer):
    if tile_idx < NUM_TILES_IN_PRIMARY:
        pixels = pri_tiles[tile_idx] if tile_idx < len(pri_tiles) else [0] * 64
    else:
        s_idx = tile_idx - NUM_TILES_IN_PRIMARY
        pixels = sec_tiles[s_idx] if s_idx < len(sec_tiles) else [0] * 64

    pal = pals[pal_idx % 16]
    backdrop = pals[0][0]  # Global BG backdrop color (palette 0, index 0)
    out = Image.new("RGBA", (8, 8))
    out_px = []

    for py in range(8):
        sy = 7 - py if yflip else py
        for px in range(8):
            sx = 7 - px if xflip else px
            c = pixels[sy * 8 + sx] & 0x0F
            if c == 0:
                out_px.append((0, 0, 0, 0) if is_top_layer else backdrop)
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
            tile_img = render_8x8(
                t_idx, p_idx, xflip, yflip, pri_tiles, sec_tiles, pals, is_top_layer=(layer == 1)
            )
            canvas.alpha_composite(tile_img, offsets[q])

    return canvas


def build_metatile_cache(pri_dir, sec_dir):
    pals = load_palettes(pri_dir, sec_dir)
    pri_tiles = slice_8x8_tiles(pri_dir / "tiles.png")
    sec_tiles = slice_8x8_tiles(sec_dir / "tiles.png") if sec_dir else []
    pri_meta = (pri_dir / "metatiles.bin").read_bytes()
    sec_meta = (sec_dir / "metatiles.bin").read_bytes() if sec_dir else b""

    cache = {}
    for m in range(len(pri_meta) // 16):
        cache[m] = render_metatile(m, pri_meta, sec_meta, pri_tiles, sec_tiles, pals)
    for m in range(len(sec_meta) // 16):
        cache[NUM_METATILES_IN_PRIMARY + m] = render_metatile(
            NUM_METATILES_IN_PRIMARY + m, pri_meta, sec_meta, pri_tiles, sec_tiles, pals
        )
    return cache


def render_map_png(layout, out_png_path, cache, draw_grid=True, show_hex_ids=False, upscale_2x=False):
    width = layout["width"]
    height = layout["height"]
    map_bin_path = Path(layout["blockdata_filepath"])

    data = map_bin_path.read_bytes()
    expected_bytes = width * height * 2
    if len(data) < expected_bytes:
        raise ValueError(f"{map_bin_path} is {len(data)} bytes, expected at least {expected_bytes}")

    grid = struct.unpack(f"<{width * height}H", data[:expected_bytes])

    img = Image.new("RGBA", (width * 16, height * 16))
    for y in range(height):
        for x in range(width):
            meta_id = grid[y * width + x] & 0x03FF
            tile_img = cache.get(meta_id)
            if tile_img:
                img.paste(tile_img, (x * 16, y * 16))

    scale = 2 if upscale_2x else 1
    if upscale_2x:
        img = img.resize((width * 16 * scale, height * 16 * scale), resample=Image.NEAREST)

    cell_px = 16 * scale

    if draw_grid or show_hex_ids:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        if draw_grid:
            for x in range(0, width + 1):
                alpha = 150 if x % 5 == 0 else 55
                draw.line([(x * cell_px, 0), (x * cell_px, height * cell_px)], fill=(255, 255, 255, alpha), width=1)
            for y in range(0, height + 1):
                alpha = 150 if y % 5 == 0 else 55
                draw.line([(0, y * cell_px), (width * cell_px, y * cell_px)], fill=(255, 255, 255, alpha), width=1)

        if show_hex_ids:
            for y in range(height):
                for x in range(width):
                    meta_id = grid[y * width + x] & 0x03FF
                    label = f"{meta_id:03X}"
                    tx = x * cell_px + (4 if upscale_2x else 1)
                    ty = y * cell_px + (10 if upscale_2x else 3)
                    # Draw 1px dark outline so hex text stays readable over light and dark tiles
                    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        draw.text((tx + ox, ty + oy), label, fill=(0, 0, 0, 220))
                    draw.text((tx, ty), label, fill=(255, 255, 255, 245))

        if draw_grid:
            for x in range(0, width, 5):
                tx = x * cell_px + 2
                draw.text((tx + 1, 2), str(x), fill=(0, 0, 0, 220))
                draw.text((tx, 1), str(x), fill=(255, 255, 0, 245))
            for y in range(5, height, 5):
                ty = y * cell_px + 1
                draw.text((3, ty + 1), str(y), fill=(0, 0, 0, 220))
                draw.text((2, ty), str(y), fill=(255, 255, 0, 245))

        img = Image.alpha_composite(img, overlay)

    img.save(out_png_path)
    print(f"Saved {out_png_path} ({width}x{height}, scale={scale}x)")


def render_tileset_reference(out_png_path, cache):
    if not cache:
        return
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


def main():
    parser = argparse.ArgumentParser(description="Render FRLG map previews from layouts.json")
    parser.add_argument(
        "layout_ids",
        nargs="+",
        help="One or more layout IDs (space- or comma-separated)",
    )
    parser.add_argument("--no-grid", action="store_true", help="Disable coordinate grid overlay")
    parser.add_argument("--no-tileset-ref", action="store_true", help="Disable tileset reference PNGs")
    parser.add_argument("--show-hex-ids", action="store_true", help="Overlay metatile hex IDs on each grid cell")
    parser.add_argument("--upscale-2x", action="store_true", help="Upscale map preview to 2x (nearest neighbor)")
    parser.add_argument("--out-dir", default="map_previews", help="Output directory for PNGs")
    args = parser.parse_args()

    targets = [t.strip() for item in args.layout_ids for t in item.split(",") if t.strip()]

    layouts_data = json.loads(LAYOUTS_JSON.read_text(encoding="utf-8"))["layouts"]
    layouts_by_id = {entry["id"]: entry for entry in layouts_data}
    sym_to_dir = build_tileset_dir_map()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_pool = {}
    rendered_count = 0

    for layout_id in targets:
        if layout_id not in layouts_by_id:
            print(f"Error: '{layout_id}' not found in {LAYOUTS_JSON}")
            continue

        layout = layouts_by_id[layout_id]
        if layout.get("layout_version", "emerald").lower() != "frlg":
            print(f"Warning: '{layout_id}' has layout_version='{layout.get('layout_version')}', expected 'frlg'")

        pri_sym = layout["primary_tileset"]
        sec_sym = layout["secondary_tileset"]

        pri_dir = resolve_tileset_dir(pri_sym, False, sym_to_dir)
        sec_dir = None if sec_sym in ("0", "", None) else resolve_tileset_dir(sec_sym, True, sym_to_dir)

        cache_key = (pri_dir, sec_dir)
        if cache_key not in cache_pool:
            cache_pool[cache_key] = build_metatile_cache(pri_dir, sec_dir)
            if not args.no_tileset_ref:
                sec_tag = f"_{sec_dir.name}" if sec_dir else ""
                ref_path = out_dir / f"preview_tileset_{pri_dir.name}{sec_tag}.png"
                render_tileset_reference(ref_path, cache_pool[cache_key])

        folder_name = Path(layout["blockdata_filepath"]).parent.name
        out_path = out_dir / f"preview_{folder_name}.png"
        render_map_png(
            layout,
            out_path,
            cache_pool[cache_key],
            draw_grid=not args.no_grid,
            show_hex_ids=args.show_hex_ids,
            upscale_2x=args.upscale_2x,
        )
        rendered_count += 1

    if rendered_count == 0:
        print("No maps were rendered. Check the layout IDs passed to the workflow.")
        sys.exit(1)


if __name__ == "__main__":
    main()
