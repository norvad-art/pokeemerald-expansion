#!/usr/bin/env python3
import json
import struct
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    from PIL import Image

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

def detect_scale_and_prepare(img: Image.Image) -> Image.Image:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    if w > 512 or h > 512:
        rgba = rgba.resize((w // 2, h // 2), Image.NEAREST)
    return rgba

def extract_room_regions(rgba: Image.Image):
    w, h = rgba.size
    px = rgba.load()
    x_start = int(w * 0.26)
    visited = set()
    boxes = []

    for y in range(h):
        for x in range(x_start, w):
            r, g, b, a = px[x, y]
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
                        if x_start <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                            nr, ng, nb, na = px[nx, ny]
                            if na > 0 and (nr > 12 or ng > 12 or nb > 12):
                                visited.add((nx, ny))
                                stack.append((nx, ny))
                bw = max_x - min_x + 1
                bh = max_y - min_y + 1
                if bw >= 64 and bh >= 64:
                    sx = (min_x // 16) * 16
                    sy = (min_y // 16) * 16
                    ex = ((max_x + 16) // 16) * 16
                    ey = ((max_y + 16) // 16) * 16
                    boxes.append((sx, sy, min(ex, w), min(ey, h)))
    return boxes

def build_tileset():
    if not SHEET_PATH.exists():
        raise FileNotFoundError(f"Missing {SHEET_PATH}. Please commit your fossil museum PNG there first!")

    TILESET_DIR.mkdir(parents=True, exist_ok=True)
    PALETTES_DIR.mkdir(parents=True, exist_ok=True)

    rgba = detect_scale_and_prepare(Image.open(SHEET_PATH))
    room_boxes = extract_room_regions(rgba)
    if not room_boxes:
        w, h = rgba.size
        room_boxes = [(0, 0, (w // 16) * 16, (h // 16) * 16)]

    # Use the largest room mockup (the main Tyrantrum + Aurorus gallery) for the test hall
    main_box = max(room_boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    hall_crop = rgba.crop(main_box)

    rgb_for_quant = Image.new("RGB", hall_crop.size, (0, 0, 0))
    rgb_for_quant.paste(hall_crop, mask=hall_crop.split()[3])
    quant = rgb_for_quant.quantize(colors=15, method=Image.Quantize.MEDIANCUT)
    raw_pal = quant.getpalette()[:15 * 3]

    pal_colors = [(0, 248, 0)]
    for i in range(15):
        pal_colors.append((raw_pal[i * 3], raw_pal[i * 3 + 1], raw_pal[i * 3 + 2]))

    for p_idx in range(16):
        write_jasc_pal(PALETTES_DIR / f"{p_idx:02d}.pal", pal_colors)

    q_px = quant.load()
    a_px = hall_crop.split()[3].load()
    hw, hh = hall_crop.size

    blank_tile = tuple([0] * 64)
    unique_tiles = [blank_tile]
    tile_lookup = {blank_tile: 0}

    def get_tile_id(tx, ty):
        pixels = []
        for py in range(8):
            for px_i in range(8):
                x = tx + px_i
                y = ty + py
                if x < hw and y < hh and a_px[x, y] > 128:
                    pixels.append(q_px[x, y] + 1)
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
    tile_rows = (num_tiles + 15) // 16
    tiles_img = Image.new("P", (128, max(1, tile_rows) * 8), 0)
    flat_pal = []
    for r, g, b in pal_colors:
        flat_pal.extend([r, g, b])
    flat_pal.extend([0] * (256 * 3 - len(flat_pal)))
    tiles_img.putpalette(flat_pal)

    t_out = tiles_img.load()
    for idx, t_data in enumerate(unique_tiles):
        bx = (idx % 16) * 8
        by = (idx // 16) * 8
        for i, val in enumerate(t_data):
            t_out[bx + (i % 8), by + (i // 8)] = val
    tiles_img.save(TILESET_DIR / "tiles.png")

    with open(TILESET_DIR / "metatiles.bin", "wb") as f:
        for mt in metatiles:
            f.write(struct.pack("<8H", *mt))
    with open(TILESET_DIR / "metatile_attributes.bin", "wb") as f:
        for attr in metatile_attrs:
            f.write(struct.pack("<H", attr))

    # Write self-contained C tileset definition and inject into headers.h at CI build time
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

    # 1. Register LAYOUT_FOSSIL_MUSEUM in data/layouts/layouts.json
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

    # 2. Register MAP_FOSSIL_MUSEUM in data/maps/map_groups.json
    groups_path = Path("data/maps/map_groups.json")
    groups_data = json.loads(groups_path.read_text())
    for grp_name, grp_list in groups_data.items():
        if isinstance(grp_list, list) and "SlateportCity_OceanicMuseum_1F" in grp_list:
            if "FossilMuseum" not in grp_list:
                grp_list.append("FossilMuseum")
            break
    groups_path.write_text(json.dumps(groups_data, indent=2) + "\n")

    # 3. Write data/maps/FossilMuseum/map.json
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

    # 4. Write data/maps/FossilMuseum/scripts.pory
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

    # 5. Update SafariZone_South Curator NPC script to warp directly to MAP_FOSSIL_MUSEUM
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
