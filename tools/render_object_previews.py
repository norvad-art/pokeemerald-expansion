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
