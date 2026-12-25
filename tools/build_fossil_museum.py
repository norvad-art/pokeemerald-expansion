#!/usr/bin/env python3
import json
import struct
import zlib
from pathlib import Path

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
        if color_type == 6:  # RGBA 8-bit
            for x in range(width):
                o = row_off + x * 4
                row.append((recon[o], recon[o+1], recon[o+2], recon[o+3]))
        elif color_type == 2:  # RGB 8-bit
            for x in range(width):
                o = row_off + x * 3
                row.append((recon[o], recon[o+1], recon[o+2], 255))
        elif color_type == 3:  # Indexed
            mask = (1 << bit_depth) - 1
            ppb = 8 // bit_depth
            for x in range(width):
                byte = recon[row_off + (x // ppb)]
                shift = 8 - bit_depth * ((x % ppb) + 1)
                idx = (byte >> shift) & mask
                r, g, b = plte[idx] if idx < len(plte) else (0, 0, 0)
                a = trns[idx] if idx < len(trns) else 255
                row.append((r, g, b, a))
        elif color_type == 4:  # Grayscale + Alpha
            for x in range(width):
                o = row_off + x * 2
                v = recon[o]
                row.append((v, v, v, recon[o+1]))
        else:  # Grayscale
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
        raw_rows.append(0)  # Filter type 0 (None)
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

def detect_scale_and_prepare(width, height, rgba):
    if width > 512 or height > 512:
        nw, nh = width // 2, height // 2
        scaled = [[rgba[y * 2][x * 2] for x in range(nw)] for y in range(nh)]
        return nw, nh, scaled
    return width, height, rgba

def extract_room_regions(width, height, rgba):
    x_start = int(width * 0.26)
    visited = set()
    boxes = []

    for y in range(height):
        row = rgba[y]
        for x in range(x_start, width):
            r, g, b, a = row[x]
            if a > 0 and (r > 12 or g > 12 or b > 12) and (x, y) not in visited:
                stack = [(x, y)]
                visited.add((x, y))
                min_x = max_x = x
                min_y = max_y = y
                while stack:
                    cx, cy = stack.pop()
                    if cx < min_x: min_x = cx
                    if cx > max_x: max_x = cx
                    if cy < min_y: min_y = cy
                    if cy > max_y: max_y = cy
                    for nx, ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
                        if x_start <= nx < width and 0 <= ny < height and (nx, ny) not in visited:
                            nr, ng, nb, na = rgba[ny][nx]
                            if na > 0 and (nr > 12 or ng > 12 or nb > 12):
                                visited.add((nx, ny))
                                stack.append((nx, ny))
                bw = max_x - min_x + 1
                bh = max_y - min_y + 1
                if bw >= 64 and bh >= 64:
                    sx = (min_x // 16) * 16
                    sy = (min_y // 16) * 16
                    ex = min(((max_x + 16) // 16) * 16, width)
                    ey = min(((max_y + 16) // 16) * 16, height)
                    boxes.append((sx, sy, ex, ey))
    return boxes

def median_cut_15(pixels_rgb):
    """Pure-Python median-cut color quantizer producing <= 15 representative RGB colors."""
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

def build_tileset():
    if not SHEET_PATH.exists():
        raise FileNotFoundError(f"Missing {SHEET_PATH}. Please commit your fossil museum PNG there first!")

    TILESET_DIR.mkdir(parents=True, exist_ok=True)
    PALETTES_DIR.mkdir(parents=True, exist_ok=True)

    w, h, rgba = read_png_rgba(SHEET_PATH)
    w, h, rgba = detect_scale_and_prepare(w, h, rgba)
    room_boxes = extract_room_regions(w, h, rgba)
    if not room_boxes:
        room_boxes = [(0, 0, (w // 16) * 16, (h // 16) * 16)]

    sx, sy, ex, ey = max(room_boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    hw = ex - sx
    hh = ey - sy
    hall_crop = [rgba[y][sx:ex] for y in range(sy, ey)]

    opaque_colors = []
    for row in hall_crop:
        for r, g, b, a in row:
            if a > 128:
                opaque_colors.append(((r >> 3) << 3, (g >> 3) << 3, (b >> 3) << 3))

    pal15 = median_cut_15(opaque_colors)
    pal_colors = [(0, 248, 0)] + pal15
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
                x = tx + px_i
                y = ty + py
                if x < hw and y < hh:
                    r, g, b, a = hall_crop[y][x]
                    pixels.append(nearest_pal_index(r, g, b) if a > 128 else 0)
                else:
                    pixels.append(0)
        t_tuple = tuple(pixels)
        if t_tuple not in tile_lookup:
            if len(unique_tiles) >= MAX_SECONDARY_TILES:
                return 0
            tile_lookup[t_tuple] = len(unique_tiles)
            unique_tiles.append(t_tuple)
        return tile_lookup[t_tuple]

    cols = hw // 16
    rows = hh // 16

    metatiles = [[0] * 8]
    metatile_attrs = [0x0000]
    metatile_lookup = {tuple([0] * 8): 0}
    hall_grid_secondary = []

    for my in range(rows):
        row_ids = []
        for mx in range(cols):
            tl = get_tile_id(mx * 16, my * 16)
            tr = get_tile_id(mx * 16 + 8, my * 16)
            bl = get_tile_id(mx * 16, my * 16 + 8)
            br = get_tile_id(mx * 16 + 8, my * 16 + 8)

            pal_bits = SECONDARY_PAL_START << 12
            entries = [
                pal_bits | (PRIMARY_TILE_OFFSET + tl),
                pal_bits | (PRIMARY_TILE_OFFSET + tr),
                pal_bits | (PRIMARY_TILE_OFFSET + bl),
                pal_bits | (PRIMARY_TILE_OFFSET + br),
                0, 0, 0, 0,
            ]
            m_tuple = tuple(entries)
            if m_tuple not in metatile_lookup:
                sec_idx = len(metatiles)
                metatile_lookup[m_tuple] = sec_idx
                metatiles.append(entries)
                layer_type = METATILE_LAYER_TYPE_COVERED if my < 2 else METATILE_LAYER_TYPE_NORMAL
                metatile_attrs.append((layer_type << 12) | 0x00)
            row_ids.append(metatile_lookup[m_tuple])
        hall_grid_secondary.append(row_ids)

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

    print(f"Compiled gTileset_FossilMuseum: {num_tiles} tiles, {len(metatiles)} metatiles.")
    return cols, rows, hall_grid_secondary

def build_map_and_layout(cols, rows, hall_grid_secondary):
    LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
    MAP_DIR.mkdir(parents=True, exist_ok=True)

    width = max(12, cols)
    height = rows + 1
    exit_x1 = width // 2 - 1
    exit_x2 = width // 2

    grid = []
    for y in range(height):
        for x in range(width):
            if y < rows and x < cols:
                sec_id = hall_grid_secondary[y][x]
                meta_id = PRIMARY_METATILE_OFFSET + sec_id
                coll = 0x0400 if y < 2 else 0x3000
                grid.append(coll | meta_id)
            else:
                if x in (exit_x1, exit_x2):
                    grid.append(0x3000 | 0x007)
                else:
                    grid.append(0x3000 | 0x001)

    (LAYOUT_DIR / "map.bin").write_bytes(struct.pack(f"<{width * height}H", *grid))
    (LAYOUT_DIR / "border.bin").write_bytes(struct.pack("<4H", 0x0000, 0x0000, 0x0000, 0x0000))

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
                "x": exit_x1 - 2,
                "y": height - 2,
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
                "y": height - 1,
                "elevation": 0,
                "dest_map": "MAP_SAFARI_ZONE_SOUTH",
                "dest_warp_id": "1"
            },
            {
                "x": exit_x2,
                "y": height - 1,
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

    # 5. Include FossilMuseum/scripts.inc in data/event_scripts.s so the linker sees its symbols
    ev_scripts_path = Path("data/event_scripts.s")
    ev_text = ev_scripts_path.read_text()
    inc_line = '.include "data/maps/FossilMuseum/scripts.inc"\n'
    if inc_line not in ev_text:
        ev_scripts_path.write_text(ev_text + "\n" + inc_line)

    # 6. Update SafariZone_South Curator NPC script to warp directly to MAP_FOSSIL_MUSEUM
    sz_scripts_path = Path("data/maps/SafariZone_South/scripts.pory")
    sz_text = sz_scripts_path.read_text()
    sz_text = sz_text.replace(
        "warp(MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_1F, 9, 7)",
        f"warp(MAP_FOSSIL_MUSEUM, {exit_x1}, {height - 2})"
    )
    sz_scripts_path.write_text(sz_text)

if __name__ == "__main__":
    cols, rows, hall_grid = build_tileset()
    build_map_and_layout(cols, rows, hall_grid)
    print("Built FossilMuseum map and wired SafariZone_South Curator warp.")

