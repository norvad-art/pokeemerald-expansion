#!/usr/bin/env python3
import math
import re
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(".")
OUT_DIR = ROOT / "object_previews"

EVENT_OBJECTS_H = ROOT / "include/constants/event_objects.h"
POINTERS_H = ROOT / "src/data/object_events/object_event_graphics_info_pointers.h"
INFO_H = ROOT / "src/data/object_events/object_event_graphics_info.h"
PIC_TABLES_H = ROOT / "src/data/object_events/object_event_pic_tables.h"
GRAPHICS_H = ROOT / "src/data/object_events/object_event_graphics.h"
MOVEMENT_C = ROOT / "src/event_object_movement.c"
BERRY_TABLES_H = ROOT / "src/data/object_events/berry_tree_graphics_tables.h"
FIELD_EFFECT_PICS_H = ROOT / "src/data/field_effects/field_effect_object_pic_tables.h"


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//.*", "", text)
    return text


def load_jasc_pal(pal_path: Path):
    if not pal_path.exists():
        return [(i * 16, i * 16, i * 16, 255) for i in range(16)]
    lines = pal_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    colors = []
    for line in lines[3:]:
        parts = line.strip().split()
        if len(parts) == 3:
            colors.append((int(parts[0]), int(parts[1]), int(parts[2]), 255))
    while len(colors) < 16:
        colors.append((0, 0, 0, 255))
    return colors[:16]


def parse_gfx_enum():
    text = strip_comments(EVENT_OBJECTS_H.read_text(encoding="utf-8", errors="ignore"))
    m = re.search(r"enum\s*\{(.*?)NUM_OBJ_EVENT_GFX\s*,", text, flags=re.S)
    if not m:
        return []
    names = []
    for raw in m.group(1).splitlines():
        item = raw.split("=")[0].strip().rstrip(",")
        if item.startswith("OBJ_EVENT_GFX_"):
            names.append(item)
    return names


def parse_pointers():
    text = strip_comments(POINTERS_H.read_text(encoding="utf-8", errors="ignore"))
    mapping = {}
    for m in re.finditer(r"\[(OBJ_EVENT_GFX_[A-Z0-9_]+)\]\s*=\s*&([A-Za-z0-9_]+)", text):
        mapping[m.group(1)] = m.group(2)
    return mapping


def parse_graphics_info():
    text = strip_comments(INFO_H.read_text(encoding="utf-8", errors="ignore"))
    infos = {}
    pattern = re.compile(
        r"const\s+struct\s+ObjectEventGraphicsInfo\s+([A-Za-z0-9_]+)\s*=\s*\{(.*?)\};",
        flags=re.S,
    )
    for m in pattern.finditer(text):
        struct_name = m.group(1)
        body = m.group(2)
        pal_m = re.search(r"\.paletteTag\s*=\s*([A-Z0-9_]+)", body)
        w_m = re.search(r"\.width\s*=\s*(\d+)", body)
        h_m = re.search(r"\.height\s*=\s*(\d+)", body)
        img_m = re.search(r"\.images\s*=\s*([A-Za-z0-9_]+)", body)
        infos[struct_name] = {
            "paletteTag": pal_m.group(1) if pal_m else "OBJ_EVENT_PAL_TAG_NPC_1",
            "width": int(w_m.group(1)) if w_m else 16,
            "height": int(h_m.group(1)) if h_m else 32,
            "images": img_m.group(1) if img_m else None,
        }
    return infos


def parse_pic_tables():
    sources = [PIC_TABLES_H]
    if BERRY_TABLES_H.exists():
        sources.append(BERRY_TABLES_H)
    if FIELD_EFFECT_PICS_H.exists():
        sources.append(FIELD_EFFECT_PICS_H)

    tables = {}
    for src in sources:
        text = strip_comments(src.read_text(encoding="utf-8", errors="ignore"))
        pattern = re.compile(
            r"const\s+struct\s+SpriteFrameImage\s+([A-Za-z0-9_]+)\[\]\s*=\s*\{(.*?)\};",
            flags=re.S,
        )
        for m in pattern.finditer(text):
            table_name = m.group(1)
            body = m.group(2)
            # Match overworld_frame(pic, w, h, frameIdx)
            of_m = re.search(
                r"overworld_frame\s*\(\s*([A-Za-z0-9_]+)\s*,\s*\d+\s*,\s*\d+\s*,\s*(\d+)\s*\)",
                body,
            )
            if of_m:
                tables[table_name] = (of_m.group(1), int(of_m.group(2)))
                continue
            # Match overworld_ascending_frames(pic, w, h) or obj_frame_tiles(pic)
            any_m = re.search(
                r"(?:overworld_ascending_frames|obj_frame_tiles)\s*\(\s*([A-Za-z0-9_]+)",
                body,
            )
            if any_m:
                tables[table_name] = (any_m.group(1), 0)
    return tables


def parse_assets_and_palettes():
    gfx_text = strip_comments(GRAPHICS_H.read_text(encoding="utf-8", errors="ignore"))
    mov_text = strip_comments(MOVEMENT_C.read_text(encoding="utf-8", errors="ignore"))

    pic_paths = {}
    pal_paths = {}

    for m in re.finditer(
        r"const\s+u(?:8|16|32)\s+([A-Za-z0-9_]+)\[\]\s*=\s*INC(?:GFX|BIN)_U(?:8|16|32)\s*\(\s*\"([^\"]+)\"",
        gfx_text,
    ):
        sym, path_str = m.group(1), m.group(2)
        if path_str.endswith(".png"):
            pic_paths[sym] = ROOT / path_str
        elif path_str.endswith(".4bpp"):
            png_candidate = ROOT / path_str.replace(".4bpp", ".png")
            if png_candidate.exists():
                pic_paths[sym] = png_candidate
        elif path_str.endswith(".pal"):
            pal_paths[sym] = ROOT / path_str

    tag_to_pal_sym = {}
    pal_table_m = re.search(
        r"sObjectEventSpritePalettes\[\]\s*=\s*\{(.*?)\};", mov_text, flags=re.S
    )
    if pal_table_m:
        for m in re.finditer(
            r"\{\s*([A-Za-z0-9_]+)\s*,\s*(OBJ_EVENT_PAL_TAG_[A-Z0-9_]+)\s*\}",
            pal_table_m.group(1),
        ):
            tag_to_pal_sym[m.group(2)] = m.group(1)

    tag_to_colors = {}
    for tag, sym in tag_to_pal_sym.items():
        p = pal_paths.get(sym)
        if p and p.exists():
            tag_to_colors[tag] = load_jasc_pal(p)

    return pic_paths, tag_to_colors

# --- APPEND THIS TO THE BOTTOM OF tools/render_object_previews.py ---

def render_sprite_frame(png_path: Path, width: int, height: int, frame_idx: int, pal_colors):
    if not png_path or not png_path.exists():
        return None
    im = Image.open(png_path)
    if im.mode == "P":
        # Apply JASC palette colors, making index 0 transparent
        flat_pal = []
        for r, g, b, _ in pal_colors:
            flat_pal.extend([r, g, b])
        while len(flat_pal) < 256 * 3:
            flat_pal.extend([0, 0, 0])
        im.putpalette(flat_pal)
        rgba = im.convert("RGBA")
        px = rgba.load()
        idx_px = im.load()
        for y in range(im.height):
            for x in range(im.width):
                if idx_px[x, y] == 0:
                    px[x, y] = (0, 0, 0, 0)
    else:
        rgba = im.convert("RGBA")
        # Treat top-left pixel as transparent background if no alpha
        bg = rgba.getpixel((0, 0))
        if bg[3] == 255:
            px = rgba.load()
            for y in range(rgba.height):
                for x in range(rgba.width):
                    if px[x, y][:3] == bg[:3]:
                        px[x, y] = (0, 0, 0, 0)

    cols = max(1, rgba.width // width)
    fx = (frame_idx % cols) * width
    fy = (frame_idx // cols) * height
    if fx + width > rgba.width or fy + height > rgba.height:
        fx, fy = 0, 0
    return rgba.crop((fx, fy, fx + width, fy + height))

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gfx_names = parse_gfx_enum()
    pointers = parse_pointers()
    infos = parse_graphics_info()
    pic_tables = parse_pic_tables()
    pic_paths, tag_to_colors = parse_assets_and_palettes()

    default_pal = tag_to_colors.get(
        "OBJ_EVENT_PAL_TAG_NPC_1",
        [(i * 16, i * 16, i * 16, 255) for i in range(16)],
    )

    items = []
    for gfx_name in gfx_names:
        struct_name = pointers.get(gfx_name)
        info = infos.get(struct_name) if struct_name else None
        if not info:
            items.append((gfx_name, 16, 32, None))
            continue
        w, h = info["width"], info["height"]
        pal = tag_to_colors.get(info["paletteTag"], default_pal)
        pic_entry = pic_tables.get(info["images"])
        sprite_img = None
        if pic_entry:
            pic_sym, frame_idx = pic_entry
            png_path = pic_paths.get(pic_sym)
            sprite_img = render_sprite_frame(png_path, w, h, frame_idx, pal)
        items.append((gfx_name, w, h, sprite_img))

    per_page = 90
    cols = 5
    cell_w = 270
    cell_h = 84
    scale = 2
    total_pages = max(1, math.ceil(len(items) / per_page))

    for page in range(total_pages):
        chunk = items[page * per_page : (page + 1) * per_page]
        rows = math.ceil(len(chunk) / cols)
        sheet = Image.new("RGBA", (cols * cell_w + 20, rows * cell_h + 44), (24, 26, 32, 255))
        draw = ImageDraw.Draw(sheet)
        draw.text(
            (12, 12),
            f"Overworld Object Graphics — Page {page + 1}/{total_pages} ({len(items)} total)",
            fill=(235, 240, 255, 255),
        )

        for idx, (gfx_name, w, h, sprite_img) in enumerate(chunk):
            r = idx // cols
            c = idx % cols
            x0 = 10 + c * cell_w
            y0 = 36 + r * cell_h
            draw.rectangle([x0, y0, x0 + cell_w - 8, y0 + cell_h - 6], fill=(34, 38, 46, 255), outline=(62, 68, 82, 255))

            # Checkerboard preview box
            box_x, box_y = x0 + 6, y0 + 6
            box_size = 66
            draw.rectangle([box_x, box_y, box_x + box_size, box_y + box_size], fill=(52, 58, 70, 255))

            if sprite_img is not None:
                sw, sh = sprite_img.size
                s = scale if (sw * scale <= box_size and sh * scale <= box_size) else 1
                resized = sprite_img.resize((sw * s, sh * s), Image.NEAREST)
                px = box_x + (box_size - resized.width) // 2
                py = box_y + (box_size - resized.height) // 2
                sheet.paste(resized, (px, py), resized)
            else:
                draw.text((box_x + 12, box_y + 26), "N/A", fill=(160, 160, 175, 255))

            short_name = gfx_name.replace("OBJ_EVENT_GFX_", "")
            draw.text((x0 + 78, y0 + 14), short_name[:26], fill=(245, 245, 250, 255))
            if len(short_name) > 26:
                draw.text((x0 + 78, y0 + 28), short_name[26:52], fill=(245, 245, 250, 255))
            draw.text((x0 + 78, y0 + 48), f"{w}x{h}", fill=(150, 205, 255, 255))

        out_file = OUT_DIR / f"objects_page_{page + 1}.png"
        sheet.save(out_file)
        print(f"Wrote {out_file}")

if __name__ == "__main__":
    main()

