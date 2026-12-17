#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 40
MAP_HEIGHT = 40

# Verified gTileset_General / gTileset_Lilycove grassy pond metatiles (from SafariZone_Southwest)
POND_PALETTE = {
    "TL":    0x14B0,  # Top-left grassy shore (elevation 1, collision 1)
    "T":     0x14B1,  # Top grassy shore (elevation 1, collision 1)
    "TR":    0x14B2,  # Top-right grassy shore (elevation 1, collision 1)
    "L":     0x10B8,  # Left grassy shore (elevation 1, collision 0)
    "W":     0x10A1,  # Open pond water (elevation 1, collision 0 — surfable & fishable)
    "R":     0x10BA,  # Right grassy shore (elevation 1, collision 0)
    "BL":    0x10B8,  # Bottom water row left bank
    "B":     0x10A1,  # Bottom water row open water
    "BR":    0x10BA,  # Bottom water row right bank
    "LIP_L": 0x31E8,  # Grass-over-pond bottom-left shoreline lip (placed 1 row below pond)
    "LIP_M": 0x31E9,  # Grass-over-pond bottom shoreline lip (placed 1 row below pond)
}

def load_grid(path_str):
    path = Path(path_str)
    data = path.read_bytes()
    expected = MAP_WIDTH * MAP_HEIGHT * 2
    if len(data) != expected:
        raise ValueError(f"{path}: expected {expected} bytes, got {len(data)}")
    return list(struct.unpack(f"<{MAP_WIDTH * MAP_HEIGHT}H", data))

def save_grid(path_str, grid):
    Path(path_str).write_bytes(struct.pack(f"<{MAP_WIDTH * MAP_HEIGHT}H", *grid))

def apply_ascii_patch(grid, x0, y0, ascii_rows, palette, ground_tile=0x3001, grass_tile=0x300D, custom_tiles=None):
    """
    Stamps an ASCII terrain block onto `grid` starting at (x0, y0):
      '~' : Auto-tiled pond water + grassy top/side banks (with brown bottom lip on the row below)
      '.' : Cleared walkable light-green ground (e.g. removing 2x2 trees)
      'G' : Tall grass encounter tile
      '_' : Leave existing map tile unchanged
      Any other key in `custom_tiles` stamps that exact 16-bit metatile ID.
    """
    custom_tiles = custom_tiles or {}
    h = len(ascii_rows)
    w = max(len(r) for r in ascii_rows)
    padded = [r.ljust(w, "_") for r in ascii_rows]

    def is_water(rx, ry):
        if 0 <= ry < h and 0 <= rx < w:
            return padded[ry][rx] == "~"
        gx, gy = x0 + rx, y0 + ry
        if 0 <= gy < MAP_HEIGHT and 0 <= gx < MAP_WIDTH:
            return grid[gy * MAP_WIDTH + gx] in (palette["W"], palette["L"], palette["R"])
        return False

    for ry in range(h):
        for rx in range(w):
            ch = padded[ry][rx]
            if ch == "_":
                continue
            gx, gy = x0 + rx, y0 + ry
            if not (0 <= gx < MAP_WIDTH and 0 <= gy < MAP_HEIGHT):
                continue

            if ch in custom_tiles:
                grid[gy * MAP_WIDTH + gx] = custom_tiles[ch]
            elif ch == ".":
                grid[gy * MAP_WIDTH + gx] = ground_tile
            elif ch == "G":
                grid[gy * MAP_WIDTH + gx] = grass_tile
            elif ch == "~":
                n = is_water(rx, ry - 1)
                s = is_water(rx, ry + 1)
                west = is_water(rx - 1, ry)
                east = is_water(rx + 1, ry)

                if not n and not west:
                    tile = palette["TL"]
                elif not n and not east:
                    tile = palette["TR"]
                elif not s and not west:
                    tile = palette["BL"]
                elif not s and not east:
                    tile = palette["BR"]
                elif not n:
                    tile = palette["T"]
                elif not s:
                    tile = palette["B"]
                elif not west:
                    tile = palette["L"]
                elif not east:
                    tile = palette["R"]
                else:
                    tile = palette["W"]

                grid[gy * MAP_WIDTH + gx] = tile

                # Automatically place the thin brown pond lip on the grass row directly below the bottom water edge
                if not s and gy + 1 < MAP_HEIGHT:
                    grid[(gy + 1) * MAP_WIDTH + gx] = palette["LIP_L"] if not west else palette["LIP_M"]

if __name__ == "__main__":
    south_grid = load_grid("data/layouts/SafariZone_South/map.bin")

    # Capture the exact Pokeblock Feeder metatile at (24, 29) before overwriting it
    feeder_tile = south_grid[29 * MAP_WIDTH + 24]

    # Area 1 (SafariZone_South):
    # - 6x3 pond at x: 21..26, y: 29..31 (with brown bottom lip auto-placed on y: 32)
    # - Pokeblock Feeder moved to (24, 34)
    # - New 6x4 tall grass meadow at x: 21..26, y: 35..38 (leaving y: 39 border trees untouched)
    apply_ascii_patch(
        south_grid,
        x0=21,
        y0=29,
        ascii_rows=[
            "~~~~~~",  # y = 29 (Top grassy shore)
            "~~~~~~",  # y = 30 (Open surfable/fishable water)
            "~~~~~~",  # y = 31 (Open surfable/fishable water; y = 32 automatically gets brown lip)
            "______",  # y = 32 (Filled with LIP_L / LIP_M by row above)
            "......",  # y = 33 (Clean walkable strip between pond lip and feeder)
            "...F..",  # y = 34 (Relocated Pokeblock Feeder at x = 24, y = 34)
            "GGGGGG",  # y = 35 (New tall grass patch)
            "GGGGGG",  # y = 36 (New tall grass patch)
            "GGGGGG",  # y = 37 (New tall grass patch)
            "GGGGGG",  # y = 38 (New tall grass patch; y = 39 trees stay 100% intact)
        ],
        palette=POND_PALETTE,
        custom_tiles={"F": feeder_tile},
    )

    save_grid("data/layouts/SafariZone_South/map.bin", south_grid)
    print(f"Patched SafariZone_South successfully (feeder tile: {hex(feeder_tile)}).")
