#!/usr/bin/env python3
import json
import struct
import zlib
from pathlib import Path

MAP_JSON_PATH = Path("graphics/fossil_museum.json")
SHEET_PATH = Path("graphics/fossil_museum_sheet.png")
TILESET_DIR = Path("data/tilesets/secondary/fossil_museum")
PALETTES_DIR = TILESET_DIR / "palettes"
LAYOUT_DIR = Path("data/layouts/FossilMuseum")
MAP_DIR = Path("data/maps/FossilMuseum")

PRIMARY_TILE_OFFSET = 512       # Secondary tiles start at VRAM index 512
PRIMARY_METATILE_OFFSET = 512   # Secondary metatiles start at ID 0x200 (512)
MAX_SECONDARY_TILES = 512
SECONDARY_PAL_START = 6         # Palettes 6..12 available for secondary tilesets

METATILE_LAYER_TYPE_NORMAL = 0   # Bottom + Middle (player walks over)
METATILE_LAYER_TYPE_COVERED = 1  # Bottom + Top (Top draws over player)

TILED_FLIP_MASK = 0x1FFFFFFF

def read_png_rgba(path: Path):
    """Pure-Python PNG decoder supporting 8-bit RGB, RGBA, Grayscale, Gray+Alpha, and Indexed."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a valid PNG file")

    pos = 8
    width = height = bit_depth = color_type = 0
    plte = []
    trns = b""
    idat_chunks = []

    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos+4])[0]
        ctype = data[pos+4:pos+8]
        cdata = data[pos+8:pos+8+length]
        pos += 12 + length

        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", cdata)
            if interlace != 0 or bit_depth not in (1, 2, 4, 8):
                raise ValueError(f"Unsupported PNG format: bit_depth={bit_depth}, interlace={interlace}")
        elif ctype == b"PLTE":
            plte = [(cdata[i], cdata[i+1], cdata[i+2]) for i in range(0, len(cdata), 3)]
        elif ctype == b"tRNS":
            trns = cdata
        elif ctype == b"IDAT":
            idat_chunks.append(cdata)
        elif ctype == b"IEND":
            break

    raw = zlib.decompress(b"".join(idat_chunks))
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    bpp = max(1, (channels * bit_depth + 7) // 8)
    stride = (width * channels * bit_depth + 7) // 8

    recon = bytearray(height * stride)
    src = 0
    for y in range(height):
        ftype = raw[src]
        src += 1
        row_off = y * stride
        prev_off = (y - 1) * stride
        for x in range(stride):
            val = raw[src + x]
            a = recon[row_off + x - bpp] if x >= bpp else 0
            b = recon[prev_off + x] if y > 0 else 0
            c = recon[prev_off + x - bpp] if (y > 0 and x >= bpp) else 0
            if ftype == 1:
                val = (val + a) & 0xFF
            elif ftype == 2:
                val = (val + b) & 0xFF
            elif ftype == 3:
                val = (val + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                val = (val + pr) & 0xFF
            recon[row_off + x] = val
        src += stride

    rgba = []
    for y in range(height):
        row = []
        row_off = y * stride
        if color_type == 6:
            for x in range(width):
                o = row_off + x * 4
                row.append((recon[o], recon[o+1], recon[o+2], recon[o+3]))
        elif color_type == 2:
            for x in range(width):
                o = row_off + x * 3
                row.append((recon[o], recon[o+1], recon[o+2], 255))
        elif color_type == 3:
            mask = (1 << bit_depth) - 1
            ppb = 8 // bit_depth
            for x in range(width):
                byte = recon[row_off + (x // ppb)]
                shift = 8 - bit_depth * ((x % ppb) + 1)
                idx = (byte >> shift) & mask
                r, g, b = plte[idx] if idx < len(plte) else (0, 0, 0)
                a = trns[idx] if idx < len(trns) else 255
                row.append((r, g, b, a))
        elif color_type == 4:
            for x in range(width):
                o = row_off + x * 2
                v = recon[o]
                row.append((v, v, v, recon[o+1]))
        else:
            for x in range(width):
                v = recon[row_off + x]
                row.append((v, v, v, 255))
        rgba.append(row)
    return width, height, rgba

def write_png_indexed_4bpp(path: Path, width: int, height: int, indices_2d, pal_colors):
    """Pure-Python 4-bit indexed PNG writer compatible with gbagfx."""
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 4, 3, 0, 0, 0)
    plte_bytes = bytearray()
    for i in range(16):
        r, g, b = pal_colors[i] if i < len(pal_colors) else (0, 0, 0)
        plte_bytes.extend([r, g, b])

    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)
        row = indices_2d[y]
        for x in range(0, width, 2):
            hi = row[x] & 0x0F
            lo = (row[x + 1] & 0x0F) if (x + 1) < width else 0
            raw_rows.append((hi << 4) | lo)

    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"PLTE", bytes(plte_bytes))
        + chunk(b"IDAT", zlib.compress(bytes(raw_rows), 9))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png_bytes)

def write_jasc_pal(path: Path, colors_rgb):
    lines = ["JASC-PAL", "0100", "16"]
    for i in range(16):
        if i < len(colors_rgb):
            r, g, b = colors_rgb[i]
            r = (r >> 3) << 3
            g = (g >> 3) << 3
            b = (b >> 3) << 3
        else:
            r, g, b = (0, 0, 0)
        lines.append(f"{r} {g} {b}")
    path.write_text("\n".join(lines) + "\n")

def median_cut_15(pixels_rgb):
    if not pixels_rgb:
        return [(0, 0, 0)]
    buckets = [list(set(pixels_rgb))]
    while len(buckets) < 15:
        buckets.sort(key=len, reverse=True)
        largest = buckets[0]
        if len(largest) <= 1:
            break
        rs = [c[0] for c in largest]
        gs = [c[1] for c in largest]
        bs = [c[2] for c in largest]
        ranges = (max(rs) - min(rs), max(gs) - min(gs), max(bs) - min(bs))
        ch = ranges.index(max(ranges))
        largest.sort(key=lambda c: c[ch])
        mid = len(largest) // 2
        buckets = [largest[:mid], largest[mid:]] + buckets[1:]

    palette = []
    for b in buckets:
        n = len(b)
        palette.append((
            sum(c[0] for c in b) // n,
            sum(c[1] for c in b) // n,
            sum(c[2] for c in b) // n,
        ))
    return palette

def get_tiled_16x16_patch(sheet_rgba, sheet_w, sheet_h, sheet_cols, firstgid, raw_gid):
    gid = raw_gid & TILED_FLIP_MASK
    if gid < firstgid:
        return None
    idx = gid - firstgid
    sx = (idx % sheet_cols) * 16
    sy = (idx // sheet_cols) * 16
    patch = []
    for py in range(16):
        row = []
        for px in range(16):
            if 0 <= sy + py < sheet_h and 0 <= sx + px < sheet_w:
                row.append(sheet_rgba[sy + py][sx + px])
            else:
                row.append((0, 0, 0, 0))
        patch.append(row)
    return patch

def build_from_tiled():
    if not MAP_JSON_PATH.exists():
        raise FileNotFoundError(f"Missing {MAP_JSON_PATH}. Please commit your Tiled JSON map there first!")
    if not SHEET_PATH.exists():
        raise FileNotFoundError(f"Missing {SHEET_PATH}. Please commit your tileset PNG there first!")

    TILESET_DIR.mkdir(parents=True, exist_ok=True)
    PALETTES_DIR.mkdir(parents=True, exist_ok=True)

    tiled = json.loads(MAP_JSON_PATH.read_text())
    cols = tiled["width"]
    rows = tiled["height"]
    ts_info = tiled["tilesets"][0]
    firstgid = ts_info.get("firstgid", 1)

    sheet_w, sheet_h, sheet_rgba = read_png_rgba(SHEET_PATH)
    sheet_cols = ts_info.get("columns", sheet_w // 16)

    layers_by_name = {}
    for layer in tiled["layers"]:
        if layer.get("type") == "tilelayer":
            layers_by_name[layer["name"].lower()] = layer["data"]

    bottom_data = layers_by_name.get("bottom", [0] * (cols * rows))
    top_data = layers_by_name.get("top", [0] * (cols * rows))
    tree_data = layers_by_name.get("tree", [0] * (cols * rows))
    coll_data = layers_by_name.get("collision", [0] * (cols * rows))

    # Composite Bottom -> Top -> tree into a full pixel canvas (cols*16 x rows*16)
    hw = cols * 16
    hh = rows * 16
    canvas = [[(0, 0, 0, 0) for _ in range(hw)] for _ in range(hh)]
    has_overlay = [[False for _ in range(cols)] for _ in range(rows)]

    for layer_idx, layer_arr in enumerate((bottom_data, top_data, tree_data)):
        for my in range(rows):
            for mx in range(cols):
                gid = layer_arr[my * cols + mx]
                patch = get_tiled_16x16_patch(sheet_rgba, sheet_w, sheet_h, sheet_cols, firstgid, gid)
                if patch is None:
                    continue
                if layer_idx >= 1 and my >= 2:
                    has_overlay[my][mx] = True
                for py in range(16):
                    for px in range(16):
                        r, g, b, a = patch[py][px]
                        if a > 128:
                            canvas[my * 16 + py][mx * 16 + px] = (r, g, b, 255)

    # Quantize all used colors into a 15-color GBA palette (+ index 0 transparent)
    opaque_colors = []
    for row in canvas:
        for r, g, b, a in row:
            if a > 128:
                opaque_colors.append(((r >> 3) << 3, (g >> 3) << 3, (b >> 3) << 3))

    pal15 = median_cut_15(opaque_colors)
    pal_colors = [(0, 0, 0)] + pal15
    for p_idx in range(16):
        write_jasc_pal(PALETTES_DIR / f"{p_idx:02d}.pal", pal_colors)

    color_cache = {}
    def nearest_pal_index(r, g, b):
        key = ((r >> 3) << 3, (g >> 3) << 3, (b >> 3) << 3)
        if key not in color_cache:
            best_i = 1
            best_d = 10**9
            for idx, (pr, pg, pb) in enumerate(pal15, start=1):
                d = (key[0] - pr) ** 2 + (key[1] - pg) ** 2 + (key[2] - pb) ** 2
                if d < best_d:
                    best_d = d
                    best_i = idx
            color_cache[key] = best_i
        return color_cache[key]

    blank_tile = tuple([0] * 64)
    unique_tiles = [blank_tile]
    tile_lookup = {blank_tile: 0}

    def get_tile_id(tx, ty):
        pixels = []
        for py in range(8):
            for px_i in range(8):
                r, g, b, a = canvas[ty + py][tx + px_i]
                pixels.append(nearest_pal_index(r, g, b) if a > 128 else 0)
        t_tuple = tuple(pixels)
        if t_tuple not in tile_lookup:
            if len(unique_tiles) >= MAX_SECONDARY_TILES:
                return 0
            tile_lookup[t_tuple] = len(unique_tiles)
            unique_tiles.append(t_tuple)
        return tile_lookup[t_tuple]

    metatiles = [[0] * 8]
    metatile_attrs = [0x0000]
    metatile_lookup = {tuple([0] * 8): 0}
    hall_grid_secondary = []
    coll_grid = []

    for my in range(rows):
        row_ids = []
        coll_row = []
        for mx in range(cols):
            tl = get_tile_id(mx * 16, my * 16)
            tr = get_tile_id(mx * 16 + 8, my * 16)
            bl = get_tile_id(mx * 16, my * 16 + 8)
            br = get_tile_id(mx * 16 + 8, my * 16 + 8)

            pal_bits = SECONDARY_PAL_START << 12
            is_covered = (my < 2) or (has_overlay[my][mx] and (coll_data[my * cols + mx] & TILED_FLIP_MASK) == 0)

            if is_covered:
                # Bottom layer = transparent (0), Top layer = overhead artwork (draws over player)
                entries = [
                    0, 0, 0, 0,
                    pal_bits | (PRIMARY_TILE_OFFSET + tl),
                    pal_bits | (PRIMARY_TILE_OFFSET + tr),
                    pal_bits | (PRIMARY_TILE_OFFSET + bl),
                    pal_bits | (PRIMARY_TILE_OFFSET + br),
                ]
                layer_type = METATILE_LAYER_TYPE_COVERED
            else:
                entries = [
                    pal_bits | (PRIMARY_TILE_OFFSET + tl),
                    pal_bits | (PRIMARY_TILE_OFFSET + tr),
                    pal_bits | (PRIMARY_TILE_OFFSET + bl),
                    pal_bits | (PRIMARY_TILE_OFFSET + br),
                    0, 0, 0, 0,
                ]
                layer_type = METATILE_LAYER_TYPE_NORMAL

            m_tuple = tuple(entries)
            if m_tuple not in metatile_lookup:
                sec_idx = len(metatiles)
                metatile_lookup[m_tuple] = sec_idx
                metatiles.append(entries)
                metatile_attrs.append((layer_type << 12) | 0x00)
            row_ids.append(metatile_lookup[m_tuple])
            is_blocked = (coll_data[my * cols + mx] & TILED_FLIP_MASK) != 0
            coll_row.append(0x0400 if is_blocked else 0x3000)
        hall_grid_secondary.append(row_ids)
        coll_grid.append(coll_row)

    num_tiles = len(unique_tiles)
    tile_rows = max(1, (num_tiles + 15) // 16)
    tiles_2d = [[0] * 128 for _ in range(tile_rows * 8)]
    for idx, t_data in enumerate(unique_tiles):
        bx = (idx % 16) * 8
        by = (idx // 16) * 8
        for i, val in enumerate(t_data):
            tiles_2d[by + (i // 8)][bx + (i % 8)] = val
    write_png_indexed_4bpp(TILESET_DIR / "tiles.png", 128, tile_rows * 8, tiles_2d, pal_colors)

    with open(TILESET_DIR / "metatiles.bin", "wb") as f:
        for mt in metatiles:
            f.write(struct.pack("<8H", *mt))
    with open(TILESET_DIR / "metatile_attributes.bin", "wb") as f:
        for attr in metatile_attrs:
            f.write(struct.pack("<H", attr))

    pal_lines = "\n".join(
        f'    INCGFX_U16("data/tilesets/secondary/fossil_museum/palettes/{i:02d}.pal", ".gbapal"),'
        for i in range(16)
    )
    c_snippet = (
        '\nconst u32 gTilesetTiles_FossilMuseum[] = INCGFX_U32("data/tilesets/secondary/fossil_museum/tiles.png", ".4bpp.fastSmol");\n\n'
        'const u16 gTilesetPalettes_FossilMuseum[][16] =\n{\n'
        f'{pal_lines}\n'
        '};\n\n'
        'const u16 gMetatiles_FossilMuseum[] = INCBIN_U16("data/tilesets/secondary/fossil_museum/metatiles.bin");\n'
        'const u16 gMetatileAttributes_FossilMuseum[] = INCBIN_U16("data/tilesets/secondary/fossil_museum/metatile_attributes.bin");\n\n'
        'const struct Tileset gTileset_FossilMuseum =\n{\n'
        '    .isCompressed = TRUE,\n'
        '    .isSecondary = TRUE,\n'
        '    .tiles = gTilesetTiles_FossilMuseum,\n'
        '    .palettes = gTilesetPalettes_FossilMuseum,\n'
        '    .metatiles = gMetatiles_FossilMuseum,\n'
        '    .metatileAttributes = gMetatileAttributes_FossilMuseum,\n'
        '    .callback = NULL,\n'
        '};\n'
    )
    headers_path = Path("src/data/tilesets/headers.h")
    headers_text = headers_path.read_text()
    if "gTileset_FossilMuseum" not in headers_text:
        headers_path.write_text(headers_text + c_snippet)

    print(f"Compiled gTileset_FossilMuseum from Tiled JSON: {num_tiles} tiles, {len(metatiles)} metatiles.")

     # Build map.bin & border.bin at exact Tiled dimensions (16x12)
    LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
    MAP_DIR.mkdir(parents=True, exist_ok=True)

    width = cols
    height = rows
    exit_x1 = width // 2 - 1
    exit_x2 = width // 2
    exit_y = height - 1

    grid = []
    for y in range(height):
        for x in range(width):
            if y == exit_y and x in (exit_x1, exit_x2):
                # Walkable exit warp tiles at bottom center (7, 11) and (8, 11)
                grid.append(0x3000 | (PRIMARY_METATILE_OFFSET + hall_grid_secondary[y][x]))
            else:
                meta_id = PRIMARY_METATILE_OFFSET + hall_grid_secondary[y][x]
                grid.append(coll_grid[y][x] | meta_id)

    (LAYOUT_DIR / "map.bin").write_bytes(struct.pack(f"<{width * height}H", *grid))
    # Fill 2x2 outer border with your top-left wall metatile so outer void is solid black/wall instead of pink
    border_meta = PRIMARY_METATILE_OFFSET + hall_grid_secondary[0][0]
    (LAYOUT_DIR / "border.bin").write_bytes(struct.pack("<4H", border_meta, border_meta, border_meta, border_meta))

    layouts_path = Path("data/layouts/layouts.json")
    layouts_data = json.loads(layouts_path.read_text())
    layouts_data["layouts"] = [l for l in layouts_data["layouts"] if l["id"] != "LAYOUT_FOSSIL_MUSEUM"]
    layouts_data["layouts"].append({
        "id": "LAYOUT_FOSSIL_MUSEUM",
        "name": "FossilMuseum_Layout",
        "width": width,
        "height": height,
        "primary_tileset": "gTileset_Building",
        "secondary_tileset": "gTileset_FossilMuseum",
        "border_filepath": "data/layouts/FossilMuseum/border.bin",
        "blockdata_filepath": "data/layouts/FossilMuseum/map.bin",
        "layout_version": "emerald"
    })
    layouts_path.write_text(json.dumps(layouts_data, indent=2) + "\n")

    groups_path = Path("data/maps/map_groups.json")
    groups_data = json.loads(groups_path.read_text())
    for grp_name, grp_list in groups_data.items():
        if isinstance(grp_list, list) and "SlateportCity_OceanicMuseum_1F" in grp_list:
            if "FossilMuseum" not in grp_list:
                grp_list.append("FossilMuseum")
            break
    groups_path.write_text(json.dumps(groups_data, indent=2) + "\n")

    map_json = {
        "id": "MAP_FOSSIL_MUSEUM",
        "name": "FossilMuseum",
        "layout": "LAYOUT_FOSSIL_MUSEUM",
        "music": "MUS_OCEANIC_MUSEUM",
        "region": "REGION_HOENN",
        "region_map_section": "MAPSEC_SAFARI_ZONE",
        "requires_flash": False,
        "weather": "WEATHER_NONE",
        "map_type": "MAP_TYPE_INDOOR",
        "allow_cycling": False,
        "allow_escaping": False,
        "allow_running": True,
        "show_map_name": False,
        "battle_scene": "MAP_BATTLE_SCENE_NORMAL",
        "connections": None,
        "object_events": [
            {
                "graphics_id": "OBJ_EVENT_GFX_SCIENTIST_1",
                "x": exit_x1 - 1,
                "y": exit_y - 1,
                "elevation": 3,
                "movement_type": "MOVEMENT_TYPE_FACE_RIGHT",
                "movement_range_x": 0,
                "movement_range_y": 0,
                "trainer_type": "TRAINER_TYPE_NONE",
                "trainer_sight_or_berry_tree_id": "0",
                "script": "FossilMuseum_EventScript_Curator",
                "flag": "0"
            }
        ],
        "warp_events": [
            {
                "x": exit_x1,
                "y": exit_y,
                "elevation": 0,
                "dest_map": "MAP_SAFARI_ZONE_SOUTH",
                "dest_warp_id": "1"
            },
            {
                "x": exit_x2,
                "y": exit_y,
                "elevation": 0,
                "dest_map": "MAP_SAFARI_ZONE_SOUTH",
                "dest_warp_id": "1"
            }
        ],
        "coord_events": [],
        "bg_events": []
    }
    (MAP_DIR / "map.json").write_text(json.dumps(map_json, indent=2) + "\n")

    (MAP_DIR / "scripts.pory").write_text(
        'mapscripts FossilMuseum_MapScripts {}\n\n'
        'script FossilMuseum_EventScript_Curator {\n'
        '    lock\n'
        '    faceplayer\n'
        '    msgbox("Welcome to the GRAND FOSSIL HALL!\\nAdmire the ancient skeletons!", MSGBOX_DEFAULT)\n'
        '    release\n'
        '    end\n'
        '}\n'
    )

    ev_scripts_path = Path("data/event_scripts.s")
    ev_text = ev_scripts_path.read_text()
    inc_line = '.include "data/maps/FossilMuseum/scripts.inc"\n'
    if inc_line not in ev_text:
        ev_scripts_path.write_text(ev_text + "\n" + inc_line)

    sz_scripts_path = Path("data/maps/SafariZone_South/scripts.pory")
    sz_text = sz_scripts_path.read_text()
    sz_text = sz_text.replace(
        "warp(MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_1F, 9, 7)",
        f"warp(MAP_FOSSIL_MUSEUM, {exit_x1}, {exit_y - 1})"
    )
    sz_scripts_path.write_text(sz_text)

if __name__ == "__main__":
    build_from_tiled()
    print("Built FossilMuseum from graphics/fossil_museum.json successfully.")
