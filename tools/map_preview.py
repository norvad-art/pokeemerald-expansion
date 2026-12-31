#!/usr/bin/env python3
import argparse
import json
import re
import struct
from pathlib import Path
from PIL import Image, ImageDraw

LAYOUTS_JSON = Path("data/layouts/layouts.json")

TILESET_DIR_OVERRIDES = {
    "gTileset_BuildingFrlg": "building_frlg",
    "gTileset_General_Frlg": "general_frlg",
    "gTileset_PokemonCenterFrlg": "pokemon_center_frlg",
    "gTileset_CableClub_Frlg": "cable_club_frlg",
    "gTileset_BikeShop_Frlg": "bike_shop_frlg",
    "gTileset_Lab_Frlg": "lab_frlg",
    "gTileset_Cave_Frlg": "cave_frlg",
    "gTileset_NavelRock_Frlg": "navel_rock_frlg",
    "gTileset_IslandHarbor_Frlg": "island_harbor_frlg",
    "gTileset_GenericBuilding1": "generic_building_1",
    "gTileset_GenericBuilding2": "generic_building_2",
    "gTileset_SeviiIslands123": "sevii_islands_123",
    "gTileset_SeviiIslands45": "sevii_islands_45",
    "gTileset_SeviiIslands67": "sevii_islands_67",
    "gTileset_SSAnne": "ss_anne",
    "gTileset_MtEmber": "mt_ember",
}

def tileset_symbol_to_dir(symbol, category):
    if not symbol or symbol == "0":
        return None
    if symbol in TILESET_DIR_OVERRIDES:
        folder = TILESET_DIR_OVERRIDES[symbol]
    else:
        name = symbol.removeprefix("gTileset_")
        folder = re.sub(r"(?<!^)(?=[A-Z0-9])", "_", name).lower()
        folder = folder.replace("__", "_")

    direct = Path("data/tilesets") / category / folder
    if direct.exists():
        return direct

    base = Path("data/tilesets") / category
    target_flat = folder.replace("_", "")
    if base.exists():
        for candidate in base.iterdir():
            if candidate.is_dir() and candidate.name.replace("_", "") == target_flat:
                return candidate
    return direct

def get_version_specs(layout_version):
    if layout_version == "frlg":
        return {
            "num_tiles_primary": 640,
            "num_metatiles_primary": 640,
            "pri_pal_end": 7,
            "sec_pal_end": 13,
            "default_stride": 24,
        }
    return {
        "num_tiles_primary": 512,
        "num_metatiles_primary": 512,
        "pri_pal_end": 6,
        "sec_pal_end": 13,
        "default_stride": 16,
    }

def detect_stride(meta_bytes, expected_count, default_stride):
    size = len(meta_bytes)
    if size == 0:
        return default_stride
    if size == expected_count * 24:
        return 24
    if size == expected_count * 16:
        return 16
    if size % 24 == 0 and size % 16 != 0:
        return 24
    if size % 16 == 0 and size % 24 != 0:
        return 16
    return default_stride

def load_jasc_pal(pal_path):
    if not pal_path or not pal_path.exists():
        return [(0, 0, 0, 255)] * 16
    lines = pal_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    colors = []
    for line in lines[3:]:
        parts = line.strip().split()
        if len(parts) == 3:
            colors.append((int(parts[0]), int(parts[1]), int(parts[2]), 255))
    while len(colors) < 16:
        colors.append((0, 0, 0, 255))
    return colors[:16]

def load_palettes(pri_dir, sec_dir, specs):
    pals = []
    for i in range(specs["pri_pal_end"]):
        pals.append(load_jasc_pal(pri_dir / "palettes" / f"{i:02d}.pal"))
    for i in range(specs["pri_pal_end"], specs["sec_pal_end"]):
        if sec_dir:
            pals.append(load_jasc_pal(sec_dir / "palettes" / f"{i:02d}.pal"))
        else:
            pals.append([(0, 0, 0, 255)] * 16)
    while len(pals) < 16:
        pals.append([(0, 0, 0, 255)] * 16)
    return pals

def load_tileset_image(png_path):
    img = Image.open(png_path)
    # Preserve raw index values for both paletted ('P') and 8-bit grayscale ('L') tilesets
    if img.mode not in ("P", "L"):
        img = img.convert("L")
    return img

def slice_8x8_tiles(img):
    w, h = img.size
    tiles = []
    # In 8-bit grayscale PNGs saved from 4bpp, pixel values may be 0..15 or scaled 0..255
    extrema = img.getextrema()
    shift = 4 if (img.mode == "L" and extrema[1] > 15) else 0
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            crop = img.crop((tx, ty, tx + 8, ty + 8))
            raw = list(crop.getdata())
            if shift:
                raw = [(v >> shift) & 0x0F for v in raw]
            tiles.append(raw)
    return tiles
def render_8x8(tile_idx, pal_idx, xflip, yflip, pri_tiles, sec_tiles, pals, num_pri_tiles, transparent=False):
    if tile_idx < num_pri_tiles:
        pixels = pri_tiles[tile_idx] if tile_idx < len(pri_tiles) else [0] * 64
    else:
        s_idx = tile_idx - num_pri_tiles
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

def render_metatile(meta_id, pri_meta, sec_meta, pri_stride, sec_stride, pri_tiles, sec_tiles, pals, specs):
    num_pri_meta = specs["num_metatiles_primary"]
    num_pri_tiles = specs["num_tiles_primary"]

    if meta_id < num_pri_meta:
        stride = pri_stride
        raw = pri_meta[meta_id * stride : (meta_id + 1) * stride]
    else:
        stride = sec_stride
        s_id = meta_id - num_pri_meta
        raw = sec_meta[s_id * stride : (s_id + 1) * stride]

    if len(raw) < stride:
        return Image.new("RGBA", (16, 16), (255, 0, 255, 255))

    num_layers = stride // 8  # 2 layers (16 bytes) or 3 layers (24 bytes)
    entries = struct.unpack(f"<{num_layers * 4}H", raw)
    canvas = Image.new("RGBA", (16, 16))
    offsets = [(0, 0), (8, 0), (0, 8), (8, 8)]
    for layer in range(num_layers):
        for q in range(4):
            val = entries[layer * 4 + q]
            t_idx = val & 0x03FF
            xflip = bool((val >> 10) & 1)
            yflip = bool((val >> 11) & 1)
            p_idx = (val >> 12) & 0x0F
            tile_img = render_8x8(
                t_idx, p_idx, xflip, yflip,
                pri_tiles, sec_tiles, pals, num_pri_tiles,
                transparent=(layer > 0),
            )
            canvas.alpha_composite(tile_img, offsets[q])
    return canvas

def build_metatile_cache(pri_dir, sec_dir, specs):
    pals = load_palettes(pri_dir, sec_dir, specs)
    pri_img = load_tileset_image(pri_dir / "tiles.png")
    pri_tiles = slice_8x8_tiles(pri_img)
    pri_meta = (pri_dir / "metatiles.bin").read_bytes()

    if sec_dir and sec_dir.exists():
        sec_img = load_tileset_image(sec_dir / "tiles.png")
        sec_tiles = slice_8x8_tiles(sec_img)
        sec_meta = (sec_dir / "metatiles.bin").read_bytes()
    else:
        sec_tiles = []
        sec_meta = b""

    num_pri_meta = specs["num_metatiles_primary"]
    pri_stride = detect_stride(pri_meta, num_pri_meta, specs["default_stride"])
    sec_stride = detect_stride(sec_meta, 1024 - num_pri_meta, specs["default_stride"])
    print(f"Strides: primary={pri_stride}B ({pri_stride // 8} layers), secondary={sec_stride}B ({sec_stride // 8} layers)")

    total_pri = len(pri_meta) // pri_stride
    total_sec = len(sec_meta) // sec_stride

    cache = {}
    for m in range(total_pri):
        cache[m] = render_metatile(m, pri_meta, sec_meta, pri_stride, sec_stride, pri_tiles, sec_tiles, pals, specs)
    for m in range(total_sec):
        cache[num_pri_meta + m] = render_metatile(
            num_pri_meta + m, pri_meta, sec_meta, pri_stride, sec_stride, pri_tiles, sec_tiles, pals, specs
        )
    return cache

def render_map_png(map_bin_path, width, height, out_png_path, cache, draw_grid=True, show_hex_ids=False, scale=1):
    data = Path(map_bin_path).read_bytes()
    expected_bytes = width * height * 2
    print(f"{map_bin_path}: {len(data)} bytes ({width}x{height}) | scale={scale}x | hex_ids={show_hex_ids}")
    if len(data) < expected_bytes:
        raise ValueError(f"{map_bin_path}: expected {expected_bytes} bytes, got {len(data)}")

    grid = struct.unpack(f"<{width * height}H", data[:expected_bytes])

    img = Image.new("RGBA", (width * 16, height * 16))
    for y in range(height):
        for x in range(width):
            meta_id = grid[y * width + x] & 0x03FF
            tile_img = cache.get(meta_id)
            if tile_img:
                img.paste(tile_img, (x * 16, y * 16))

    tile_px = 16 * scale
    if scale > 1:
        img = img.resize((width * tile_px, height * tile_px), Image.Resampling.NEAREST)

    if draw_grid or show_hex_ids:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        if draw_grid:
            for x in range(0, width + 1):
                alpha = 150 if x % 5 == 0 else 55
                draw.line([(x * tile_px, 0), (x * tile_px, height * tile_px)], fill=(255, 255, 255, alpha), width=1)
            for y in range(0, height + 1):
                alpha = 150 if y % 5 == 0 else 55
                draw.line([(0, y * tile_px), (width * tile_px, y * tile_px)], fill=(255, 255, 255, alpha), width=1)
            for x in range(0, width, 5):
                draw.text((x * tile_px + 2, 1), str(x), fill=(255, 255, 0, 235), stroke_width=1, stroke_fill=(0, 0, 0, 220))
            for y in range(5, height, 5):
                draw.text((2, y * tile_px + 1), str(y), fill=(255, 255, 0, 235), stroke_width=1, stroke_fill=(0, 0, 0, 220))

        if show_hex_ids:
            tx_off = 3 if scale > 1 else 1
            ty_off = (tile_px - 12) if scale > 1 else 3
            for y in range(height):
                for x in range(width):
                    meta_id = grid[y * width + x] & 0x03FF
                    draw.text(
                        (x * tile_px + tx_off, y * tile_px + ty_off),
                        f"{meta_id:03X}",
                        fill=(255, 255, 255, 235),
                        stroke_width=1,
                        stroke_fill=(0, 0, 0, 230),
                    )

        img = Image.alpha_composite(img, overlay)

    img.save(out_png_path)
    print(f"Saved {out_png_path}")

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

def find_layout(layouts_data, identifier):
    target = identifier.strip().lower()
    for entry in layouts_data["layouts"]:
        candidates = {
            entry["id"].lower(),
            entry["name"].lower(),
            entry["name"].removesuffix("_Layout").lower(),
            Path(entry["blockdata_filepath"]).parent.name.lower(),
        }
        if target in candidates:
            return entry
    raise KeyError(f"Layout '{identifier}' not found in {LAYOUTS_JSON}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render Emerald/FRLG map layout previews from layouts.json.")
    parser.add_argument("layout", nargs="?", default="LittlerootTown", help="Layout ID, name, or folder")
    parser.add_argument("--no-grid", action="store_true", help="Disable coordinate grid overlay")
    parser.add_argument("--no-ref", action="store_true", help="Skip generating the tileset reference sheet")
    parser.add_argument("--hex-ids", action="store_true", help="Overlay 3-digit hex metatile IDs on every tile")
    parser.add_argument("--scale", type=int, choices=[1, 2], default=1, help="Upscale factor (1 or 2)")
    args = parser.parse_args()

    layouts_data = json.loads(LAYOUTS_JSON.read_text(encoding="utf-8"))
    layout = find_layout(layouts_data, args.layout)

    version = layout.get("layout_version", "emerald")
    pri_dir = tileset_symbol_to_dir(layout["primary_tileset"], "primary")
    sec_dir = tileset_symbol_to_dir(layout["secondary_tileset"], "secondary")
    specs = get_version_specs(version)

    print(f"Layout: {layout['id']} ({version}) | Primary: {pri_dir} | Secondary: {sec_dir}")

    out_dir = Path("map_previews")
    out_dir.mkdir(exist_ok=True)

    cache = build_metatile_cache(pri_dir, sec_dir, specs)
    folder_name = Path(layout["blockdata_filepath"]).parent.name

    bin_path = Path(layout["blockdata_filepath"])
    if bin_path.exists():
        render_map_png(
            bin_path,
            layout["width"],
            layout["height"],
            out_dir / f"preview_{folder_name}.png",
            cache,
            draw_grid=not args.no_grid,
            show_hex_ids=args.hex_ids,
            scale=args.scale,
        )
    else:
        raise FileNotFoundError(f"Blockdata file not found: {bin_path}")

    if not args.no_ref:
        render_tileset_reference(out_dir / f"preview_{folder_name}_tileset_ref.png", cache)
