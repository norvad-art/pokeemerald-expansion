#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 40
MAP_HEIGHT = 40

# Verified gTileset_General / gTileset_Lilycove grassy pond metatiles (standard light blue)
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
    "LIP_L": 0x3002,  # Clean dark-green bottom pond lip (elevation 3, collision 0)
    "LIP_M": 0x3002,  # Clean dark-green bottom pond lip (elevation 3, collision 0)
}

# Verified gTileset_General deep-blue grassy pond metatiles
DEEP_POND_PALETTE = {
    "TL":    0x1588,  # Top-left deep grassy shore (elevation 1, collision 1)
    "T":     0x1589,  # Top deep grassy shore (elevation 1, collision 1)
    "TR":    0x158A,  # Top-right deep grassy shore (elevation 1, collision 1)
    "L":     0x1190,  # Left deep grassy shore (elevation 1, collision 0)
    "W":     0x1170,  # Open deep pond water (elevation 1, collision 0 — surfable & fishable)
    "R":     0x1192,  # Right deep grassy shore (elevation 1, collision 0)
    "BL":    0x1190,  # Bottom water row left bank
    "B":     0x1170,  # Bottom water row open water
    "BR":    0x1192,  # Bottom water row right bank
    "LIP_L": 0x3002,  # Clean dark-green bottom pond lip (elevation 3, collision 0)
    "LIP_M": 0x3002,  # Clean dark-green bottom pond lip (elevation 3, collision 0)
}

# Light-blue grassy pond with standard grass (0x3001), flower edge (0x31CE), and tree-crown bottom lip (0x31E9 / 0x31E8)
# Light-blue grassy pond with standard grass (0x5001), flower edge (0x51CE), and tree-crown bottom lip (0x51E9 / 0x51E8)
TREE_LIP_POND_PALETTE = {
    "GROUND":   0x5001,  # Standard green grass (0x001 + elevation 5, collision 0)
    "TL":       0x14B0,  # Top-left grassy shore (elevation 1, collision 1)
    "T":        0x14B1,  # Top grassy shore (elevation 1, collision 1)
    "TR":       0x14B2,  # Top-right grassy shore (elevation 1, collision 1)
    "L":        0x10B8,  # Left grassy shore (elevation 1, collision 0)
    "W":        0x10A1,  # Open pond water (elevation 1, collision 0 — surfable & fishable)
    "R":        0x10BA,  # Right grassy shore (elevation 1, collision 0)
    "BL":       0x10B8,  # Bottom water row left bank
    "B":        0x10A1,  # Bottom water row open water
    "BR":       0x10BA,  # Bottom water row right bank
    "LIP_EDGE": 0x51CE,  # Leftmost bottom edge tile (0x1CE + elevation 5, collision 0)
    "LIP_L":    0x51E9,  # Top-right tree crown + bottom pond lip (first alternating tile)
    "LIP_M":    0x51E8,  # Top-left tree crown + bottom pond lip (second alternating tile)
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
      '~' : Auto-tiled pond water + grassy top/side banks (with bottom lip on the row below)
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

                # Place the bottom pond lip on the row directly below the bottom water edge
                if not s and gy + 1 < MAP_HEIGHT:
                    if not west and "LIP_EDGE" in palette:
                        grid[(gy + 1) * MAP_WIDTH + gx] = palette["LIP_EDGE"]
                    elif palette["LIP_L"] != palette["LIP_M"]:
                        grid[(gy + 1) * MAP_WIDTH + gx] = palette["LIP_L"] if ((rx - 1) % 2 == 0) else palette["LIP_M"]
                    else:
                        grid[(gy + 1) * MAP_WIDTH + gx] = palette["LIP_L"] if not west else palette["LIP_M"]
if __name__ == "__main__":
    # Area 1 (SafariZone_South):
    # - 6x3 pond at x: 21..26, y: 29..31 (with clean 0x3002 bottom lip auto-placed on y: 32)
    # - Pokeblock Feeder at x: 28, y: 28 (top: 0x3310) & y: 29 (bottom: 0x3318)
    south_grid = load_grid("data/layouts/SafariZone_South/map.bin")
    apply_ascii_patch(
        south_grid,
        x0=21,
        y0=28,
        ascii_rows=[
            "_______A",  # y = 28 (x=28 -> Feeder top 0x3310)
            "~~~~~~_B",  # y = 29 (x=21..26 -> Pond top shore, x=28 -> Feeder bottom 0x3318)
            "~~~~~~__",  # y = 30 (x=21..26 -> Open surfable/fishable water)
            "~~~~~~__",  # y = 31 (x=21..26 -> Open surfable/fishable water; y=32 gets 0x3002 lip)
            "________",  # y = 32 (Filled with LIP_L / LIP_M by row above)
        ],
        palette=POND_PALETTE,
        custom_tiles={
            "A": 0x3310,  # Metatile 0x310 + elevation 3, collision 0 (or 0x0310 if elevation 0)
            "B": 0x3318,  # Metatile 0x318 + elevation 3, collision 0 (or 0x0318 if elevation 0)
        },
    )
    save_grid("data/layouts/SafariZone_South/map.bin", south_grid)
    print("Patched SafariZone_South successfully.")

    # Area 4 (SafariZone_North):
    # - y = 33, x: 17..20 -> 0x3001 (Standard green grass)
    # - y = 34, x: 16..20 -> 0x14B0 (x=16), 0x14B1 (x=17..19), 0x14B2 (x=20)
    # - y = 35..38, x: 16..20 -> 0x10B8 (x=16), 0x10A1 (x=17..19), 0x10BA (x=20)
    # - y = 37..38, x = 15 -> 0x3001 (Standard green grass)
    # - y = 39, x: 15..20 -> 0x31CE (x=15), 0x31E9 (x=16), 0x31E8 (x=17), 0x31E9 (x=18), 0x31E8 (x=19), 0x31E9 (x=20)
    north_grid = load_grid("data/layouts/SafariZone_North/map.bin")
    apply_ascii_patch(
        north_grid,
        x0=15,
        y0=33,
        ascii_rows=[
            "__....",  # y = 33 (x: 17..20 -> 0x3001)
            "_[TTT]",  # y = 34 (x=16 -> 0x14B0, x=17..19 -> 0x14B1, x=20 -> 0x14B2)
            "_lwwwr",  # y = 35 (x=16 -> 0x10B8, x=17..19 -> 0x10A1, x=20 -> 0x10BA)
            "_lwwwr",  # y = 36 (x=16 -> 0x10B8, x=17..19 -> 0x10A1, x=20 -> 0x10BA)
            ".lwwwr",  # y = 37 (x=15 -> 0x3001, x=16 -> 0x10B8, x=17..19 -> 0x10A1, x=20 -> 0x10BA)
            ".lwwwr",  # y = 38 (x=15 -> 0x3001, x=16 -> 0x10B8, x=17..19 -> 0x10A1, x=20 -> 0x10BA)
            "FRLRLR",  # y = 39 (x: 15..20 -> 0x31CE, 0x31E9, 0x31E8, 0x31E9, 0x31E8, 0x31E9)
        ],
        palette=TREE_LIP_POND_PALETTE,
        ground_tile=TREE_LIP_POND_PALETTE["GROUND"],
        custom_tiles={
            "[": TREE_LIP_POND_PALETTE["TL"],        # 0x14B0 at x=16, y=34
            "T": TREE_LIP_POND_PALETTE["T"],         # 0x14B1 at x=17..19, y=34
            "]": TREE_LIP_POND_PALETTE["TR"],        # 0x14B2 at x=20, y=34
            "l": TREE_LIP_POND_PALETTE["L"],         # 0x10B8 at x=16, y=35..38
            "w": TREE_LIP_POND_PALETTE["W"],         # 0x10A1 at x=17..19, y=35..38
            "r": TREE_LIP_POND_PALETTE["R"],         # 0x10BA at x=20, y=35..38
            "F": TREE_LIP_POND_PALETTE["LIP_EDGE"],  # 0x31CE at x=15, y=39
            "R": TREE_LIP_POND_PALETTE["LIP_L"],     # 0x31E9 at x=16, 18, 20, y=39
            "L": TREE_LIP_POND_PALETTE["LIP_M"],     # 0x31E8 at x=17, 19, y=39
        },
    )
    save_grid("data/layouts/SafariZone_North/map.bin", north_grid)
    print("Patched SafariZone_North successfully.")

    # Area 6 (SafariZone_Northeast):
    # - 4x4 deep-blue pond at x: 5..8, y: 27..30 (with clean 0x3002 bottom lip auto-placed on y: 31)
    northeast_grid = load_grid("data/layouts/SafariZone_Northeast/map.bin")
    apply_ascii_patch(
        northeast_grid,
        x0=5,
        y0=27,
        ascii_rows=[
            "~~~~",  # y = 27 (Top deep grassy shore)
            "~~~~",  # y = 28 (Open deep surfable/fishable water)
            "~~~~",  # y = 29 (Open deep surfable/fishable water)
            "~~~~",  # y = 30 (Open deep surfable/fishable water; y = 31 gets clean 0x3002 lip)
            "____",  # y = 31 (Filled with LIP_L / LIP_M by row above)
        ],
        palette=DEEP_POND_PALETTE,
    )
    save_grid("data/layouts/SafariZone_Northeast/map.bin", northeast_grid)
    print("Patched SafariZone_Northeast successfully.")
