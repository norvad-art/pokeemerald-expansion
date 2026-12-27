import json
import re
import struct
from pathlib import Path
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
TILESETS_DIR = REPO_ROOT / "data" / "tilesets"
HEADERS_FILE = TILESETS_DIR / "headers.inc"
GRAPHICS_FILE = TILESETS_DIR / "graphics.h"
LAYOUTS_FILE = REPO_ROOT / "data" / "layouts" / "layouts.json"
OUTPUT_DIR = REPO_ROOT / "exported_frlg_indoor_tilesets"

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


def load_8x8_tiles(tileset_dir: Path):
    """Load tiles.png preserving exact 4bpp palette indices (0-15)."""
    png_path = tileset_dir / "tiles.png"
    if not png_path.exists():
        return []
    img = Image.open(png_path)
    w, h = img.size

    if img.mode == "P":
        raw_pixels = list(img.getdata())
    else:
        # Grayscale PNGs in decomp store indices as 0..15 or 0..255 (steps of 17)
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


def map_symbols_to_folders():
    """
    Map gTileset_* symbols -> actual folder paths using headers.inc and graphics.h.
    Returns dict: { "gTileset_Name": Path("data/tilesets/...") }
    """
    gfx_var_to_folder = {}
    if GRAPHICS_FILE.exists():
        gfx_text = GRAPHICS_FILE.read_text(encoding="utf-8", errors="ignore")
        # Match: const u32 gTilesetTiles_PokemonMansion[] = INCBIN_U32("data/tilesets/secondary/pokemon_mansion/tiles.4bpp...
        for m in re.finditer(
            r"(gTilesetTiles_\w+)\s*\[\]\s*=\s*INCBIN_\w+\(\"(data/tilesets/(?:primary|secondary)/[^/\"]+)/tiles\.",
            gfx_text,
        ):
            gfx_var_to_folder[m.group(1)] = REPO_ROOT / m.group(2)

    symbol_to_folder = {}
    if HEADERS_FILE.exists():
        hdr_text = HEADERS_FILE.read_text(encoding="utf-8", errors="ignore")
        # Split by label definitions (handles optional leading whitespace)
        entries = re.finditer(
            r"(gTileset_\w+)::\s*(.*?)(?=\ngTileset_|\Z)", hdr_text, re.DOTALL
        )
        for m in entries:
            symbol = m.group(1)
            body = m.group(2)
            tiles_m = re.search(r"\.tiles\s*=\s*(gTilesetTiles_\w+)", body)
            if tiles_m and tiles_m.group(1) in gfx_var_to_folder:
                symbol_to_folder[symbol] = gfx_var_to_folder[tiles_m.group(1)]

    return symbol_to_folder


def get_frlg_indoor_pairs():
    """
    Use data/layouts/layouts.json to find every secondary tileset paired with
    gTileset_Building_Frlg (guaranteed FRLG + indoor).
    """
    primary_symbol = "gTileset_Building_Frlg"
    secondary_symbols = set()

    if LAYOUTS_FILE.exists():
        data = json.loads(LAYOUTS_FILE.read_text(encoding="utf-8"))
        for layout in data.get("layouts", []):
            if layout.get("primary_tileset") == primary_symbol:
                sec = layout.get("secondary_tileset")
                if sec and sec != "NULL":
                    secondary_symbols.add(sec)

    return primary_symbol, sorted(secondary_symbols)


def render_tileset_sheet(primary_dir: Path, secondary_dir: Path | None, out_path: Path):
    prim_tiles = load_8x8_tiles(primary_dir)
    prim_pals = load_palettes(primary_dir)

    if secondary_dir:
        sec_tiles = load_8x8_tiles(secondary_dir)
        sec_pals = load_palettes(secondary_dir)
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
    num_metatiles = len(raw) // 16
    if num_metatiles == 0:
        return

    rows = (num_metatiles + METATILES_PER_ROW - 1) // METATILES_PER_ROW
    sheet = Image.new("RGBA", (METATILES_PER_ROW * 16, rows * 16), (0, 0, 0, 0))
    quad_offsets = [(0, 0), (8, 0), (0, 8), (8, 8)]

    for m_idx in range(num_metatiles):
        entries = struct.unpack_from("<8H", raw, m_idx * 16)
        meta_img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))

        for layer in range(2):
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
    print(f"Exported: {out_path.name} ({num_metatiles} metatiles)")


def main():
    symbol_map = map_symbols_to_folders()
    prim_sym, sec_syms = get_frlg_indoor_pairs()

    prim_dir = symbol_map.get(prim_sym)
    if not prim_dir or not prim_dir.is_dir():
        raise FileNotFoundError(
            f"Could not resolve primary tileset folder for {prim_sym}. "
            f"Found symbols: {len(symbol_map)}"
        )

    # 1. Export FRLG indoor primary (gTileset_Building_Frlg)
    render_tileset_sheet(prim_dir, None, OUTPUT_DIR / f"primary_{prim_dir.name}.png")

    # 2. Export every FRLG indoor secondary paired with gTileset_Building_Frlg
    for sec_sym in sec_syms:
        sec_dir = symbol_map.get(sec_sym)
        if sec_dir and sec_dir.is_dir():
            render_tileset_sheet(
                prim_dir, sec_dir, OUTPUT_DIR / f"secondary_{sec_dir.name}.png"
            )
        else:
            print(f"Warning: Folder not found for {sec_sym}")


if __name__ == "__main__":
    main()
