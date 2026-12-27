import json
import re
import struct
from pathlib import Path
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
TILESETS_DIR = REPO_ROOT / "data" / "tilesets"
LAYOUTS_FILE = REPO_ROOT / "data" / "layouts" / "layouts.json"
OUTPUT_DIR = REPO_ROOT / "exported_frlg_tilesets"

# FRLG hardware constants in pokeemerald-expansion
NUM_TILES_IN_PRIMARY_FRLG = 640
NUM_PALS_IN_PRIMARY_FRLG = 7
TOTAL_PALS = 13
METATILES_PER_ROW = 16


def parse_jasc_pal(pal_path: Path):
    """Parse a 16-color JASC-PAL file into (R, G, B, A) tuples."""
    colors = [(0, 0, 0, 0)] * 16
    if not pal_path.exists():
        return colors
    lines = [
        line.strip()
        for line in pal_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        if line.strip()
    ]
    if len(lines) < 19 or not lines[0].startswith("JASC-PAL"):
        return colors
    for i in range(16):
        parts = lines[3 + i].split()
        if len(parts) >= 3:
            r, g, b = int(parts[0]), int(parts[1]), int(parts[2])
            colors[i] = (r, g, b, 0 if i == 0 else 255)
    return colors


def load_palettes(tileset_dir: Path):
    """Load 00.pal through 12.pal from a tileset's palettes directory."""
    pal_dir = tileset_dir / "palettes"
    return [parse_jasc_pal(pal_dir / f"{idx:02d}.pal") for idx in range(TOTAL_PALS)]


def load_8x8_tiles(tileset_dir: Path, ref_palette=None):
    """Load tiles.png preserving exact 4bpp palette indices (0-15)."""
    png_path = tileset_dir / "tiles.png"
    if not png_path.exists():
        return []
    img = Image.open(png_path)
    w, h = img.size

    if img.mode == "P":
        raw_pixels = list(img.getdata())
    elif img.mode in ("RGB", "RGBA") and ref_palette:
        rgb_to_idx = {(c[0], c[1], c[2]): idx for idx, c in enumerate(ref_palette)}
        rgb_img = img.convert("RGB")
        raw_pixels = [rgb_to_idx.get(px, 0) for px in rgb_img.getdata()]
    else:
        gray = img.convert("L")
        data = list(gray.getdata())
        max_val = max(data) if data else 0
        if max_val > 15:
            raw_pixels = [round(px / 17) & 0x0F for px in data]
        else:
            raw_pixels = [px & 0x0F for px in data]

    tiles = []
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            block = []
            for row in range(8):
                start = (ty + row) * w + tx
                block.extend(raw_pixels[start : start + 8])
            tiles.append(block)
    return tiles


def render_8x8_tile(tile_pixels, palette, xflip=False, yflip=False):
    """Render an 8x8 indexed tile into an RGBA Image."""
    out = Image.new("RGBA", (8, 8))
    out_data = []
    for y in range(8):
        sy = (7 - y) if yflip else y
        for x in range(8):
            sx = (7 - x) if xflip else x
            idx = tile_pixels[sy * 8 + sx] & 0x0F
            out_data.append(palette[idx])
    out.putdata(out_data)
    return out


def symbol_to_folder(symbol: str, is_secondary: bool) -> Path | None:
    """Resolve a gTileset_* symbol directly to its folder on disk."""
    sub = "secondary" if is_secondary else "primary"
    base = TILESETS_DIR / sub
    if not base.is_dir():
        return None

    raw = re.sub(r"^gTileset_", "", symbol)
    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", raw).lower()
    snake = re.sub(r"_+", "_", snake).strip("_")

    candidates = [snake]
    if snake.endswith("_frlg"):
        base_name = snake[:-5]
        candidates.extend([f"frlg_{base_name}", base_name])

    for name in candidates:
        folder = base / name
        if folder.is_dir() and (folder / "metatiles.bin").exists():
            return folder

    norm_target = snake.replace("_", "")
    for folder in base.iterdir():
        if folder.is_dir() and folder.name.replace("_", "") == norm_target:
            return folder

    for src_file in TILESETS_DIR.glob("*.[hi]*"):
        text = src_file.read_text(encoding="utf-8", errors="ignore")
        if symbol in text:
            idx = text.find(symbol)
            snippet = text[max(0, idx - 300) : idx + 600]
            m = re.search(rf"data/tilesets/{sub}/([^/\"']+)/", snippet)
            if m and (base / m.group(1)).is_dir():
                return base / m.group(1)

    return None


def get_all_frlg_pairs():
    """
    Collect all FRLG primary tilesets (e.g. gTileset_General_Frlg, gTileset_Building_Frlg)
    and every secondary tileset paired with them in layouts.json.
    Returns dict: { primary_symbol: set(secondary_symbols) }
    """
    pairs = {}
    if LAYOUTS_FILE.exists():
        data = json.loads(LAYOUTS_FILE.read_text(encoding="utf-8"))
        for layout in data.get("layouts", []):
            prim = layout.get("primary_tileset", "")
            sec = layout.get("secondary_tileset", "")
            if "frlg" in prim.lower():
                pairs.setdefault(prim, set())
                if sec and sec != "NULL":
                    pairs[prim].add(sec)

    # Also catch any standalone secondary folders containing "frlg" not yet listed
    sec_root = TILESETS_DIR / "secondary"
    if sec_root.is_dir():
        default_prim = "gTileset_Building_Frlg"
        pairs.setdefault(default_prim, set())
        for folder in sec_root.iterdir():
            if folder.is_dir() and "frlg" in folder.name.lower():
                # Convert folder name back to symbol guess if not already matched
                already_covered = any(
                    symbol_to_folder(s, True) == folder
                    for secs in pairs.values()
                    for s in secs
                )
                if not already_covered:
                    camel = "".join(part.capitalize() for part in folder.name.split("_"))
                    pairs[default_prim].add(f"gTileset_{camel}")

    return pairs


def detect_metatile_stride(target_dir: Path, raw_bytes: bytes) -> int:
    """Detect whether metatiles.bin uses 2 layers (16 bytes) or 3 layers (24 bytes)."""
    attr_bin = target_dir / "metatile_attributes.bin"
    if attr_bin.exists():
        attr_size = attr_bin.stat().st_size
        for bytes_per_attr in (4, 2):
            if attr_size > 0 and attr_size % bytes_per_attr == 0:
                count = attr_size // bytes_per_attr
                if count * 16 == len(raw_bytes):
                    return 16
                if count * 24 == len(raw_bytes):
                    return 24
    return 16


def render_tileset_sheet(primary_dir: Path, secondary_dir: Path | None, out_path: Path):
    prim_pals = load_palettes(primary_dir)
    prim_tiles = load_8x8_tiles(primary_dir, prim_pals[0])

    if secondary_dir:
        sec_pals = load_palettes(secondary_dir)
        sec_tiles = load_8x8_tiles(secondary_dir, sec_pals[NUM_PALS_IN_PRIMARY_FRLG])
        combined_pals = (
            prim_pals[:NUM_PALS_IN_PRIMARY_FRLG] + sec_pals[NUM_PALS_IN_PRIMARY_FRLG:]
        )
        padded_prim = prim_tiles + [[0] * 64] * max(
            0, NUM_TILES_IN_PRIMARY_FRLG - len(prim_tiles)
        )
        combined_tiles = padded_prim[:NUM_TILES_IN_PRIMARY_FRLG] + sec_tiles
        target_dir = secondary_dir
    else:
        combined_pals = prim_pals
        combined_tiles = prim_tiles
        target_dir = primary_dir

    metatiles_bin = target_dir / "metatiles.bin"
    if not metatiles_bin.exists():
        print(f"Skipping {target_dir.name}: no metatiles.bin found")
        return

    raw = metatiles_bin.read_bytes()
    stride = detect_metatile_stride(target_dir, raw)
    num_layers = stride // 8
    num_metatiles = len(raw) // stride
    if num_metatiles == 0:
        return

    rows = (num_metatiles + METATILES_PER_ROW - 1) // METATILES_PER_ROW
    sheet = Image.new("RGBA", (METATILES_PER_ROW * 16, rows * 16), (0, 0, 0, 0))
    quad_offsets = [(0, 0), (8, 0), (0, 8), (8, 8)]

    for m_idx in range(num_metatiles):
        entries = struct.unpack_from(f"<{num_layers * 4}H", raw, m_idx * stride)
        meta_img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))

        for layer in range(num_layers):
            for q in range(4):
                val = entries[layer * 4 + q]
                tile_id = val & 0x03FF
                xflip = bool((val >> 10) & 1)
                yflip = bool((val >> 11) & 1)
                pal_id = (val >> 12) & 0x0F

                if tile_id < len(combined_tiles) and pal_id < len(combined_pals):
                    t_img = render_8x8_tile(
                        combined_tiles[tile_id], combined_pals[pal_id], xflip, yflip
                    )
                    meta_img.alpha_composite(t_img, dest=quad_offsets[q])

        gx = (m_idx % METATILES_PER_ROW) * 16
        gy = (m_idx // METATILES_PER_ROW) * 16
        sheet.paste(meta_img, (gx, gy))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    print(f"Exported: {out_path.name} ({num_metatiles} metatiles, {num_layers} layers)")


def main():
    pairs = get_all_frlg_pairs()
    if not pairs:
        raise RuntimeError("No FRLG primary tilesets found in layouts.json.")

    exported_count = 0
    for prim_sym, sec_syms in sorted(pairs.items()):
        prim_dir = symbol_to_folder(prim_sym, is_secondary=False)
        if not prim_dir or not prim_dir.is_dir():
            print(f"Warning: Primary folder not found for {prim_sym}")
            continue

        # 1. Export the FRLG primary tileset (e.g. primary_general_frlg.png, primary_building_frlg.png)
        render_tileset_sheet(
            prim_dir, None, OUTPUT_DIR / f"primary_{prim_dir.name}.png"
        )
        exported_count += 1

        # 2. Export every FRLG secondary paired with this primary
        for sec_sym in sorted(sec_syms):
            sec_dir = symbol_to_folder(sec_sym, is_secondary=True)
            if sec_dir and sec_dir.is_dir():
                render_tileset_sheet(
                    prim_dir,
                    sec_dir,
                    OUTPUT_DIR / f"secondary_{prim_dir.name}__{sec_dir.name}.png",
                )
                exported_count += 1
            else:
                print(f"Warning: Secondary folder not found for {sec_sym}")

    print(f"Done! Total FRLG tileset sheets exported: {exported_count}")


if __name__ == "__main__":
    main()
