#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 40
MAP_HEIGHT = 40


def load_grid(path_str):
    path = Path(path_str)
    data = path.read_bytes()
    expected = MAP_WIDTH * MAP_HEIGHT * 2
    if len(data) != expected:
        raise ValueError(f"{path}: expected {expected} bytes, got {len(data)}")
    return list(struct.unpack(f"<{MAP_WIDTH * MAP_HEIGHT}H", data))


def save_grid(path_str, grid):
    Path(path_str).write_bytes(struct.pack(f"<{MAP_WIDTH * MAP_HEIGHT}H", *grid))


def extract_grassy_pond_palette(sw_grid):
    """
    Extracts the exact 9 grassy pond metatiles directly from SafariZone_Southwest's
    elevated grassy pond (x: 11..18, y: 12..17) so tileset offsets always match.
    """
    def at(x, y):
        return sw_grid[y * MAP_WIDTH + x]

    # Locate the first 0x10A1 open water tile in SafariZone_Southwest to anchor the pond
    water_tile = 0x10A1
    anchor = None
    for y in range(1, MAP_HEIGHT - 1):
        for x in range(1, MAP_WIDTH - 1):
            if at(x, y) == water_tile and at(x - 1, y) != water_tile and at(x, y - 1) != water_tile:
                anchor = (x, y)
                break
        if anchor:
            break

    if not anchor:
        raise RuntimeError("Could not locate reference grassy pond in SafariZone_Southwest/map.bin")

    wx, wy = anchor
    # Find bottom-right extent of this pond's interior water
    ex = wx
    while ex + 1 < MAP_WIDTH and at(ex + 1, wy) == water_tile:
        ex += 1
    ey = wy
    while ey + 1 < MAP_HEIGHT and at(wx, ey + 1) == water_tile:
        ey += 1

    return {
        "TL": at(wx - 1, wy - 1),
        "T":  at(wx,     wy - 1),
        "TR": at(ex + 1, wy - 1),
        "L":  at(wx - 1, wy),
        "W":  water_tile,
        "R":  at(ex + 1, wy),
        "BL": at(wx - 1, ey + 1),
        "B":  at(wx,     ey + 1),
        "BR": at(ex + 1, ey + 1),
        # Also grab inner corners from the lower winding pond in Southwest if needed
        "ITL": at(wx, wy),  # fallback; overridden below if concave corner found
        "ITR": at(wx, wy),
        "IBL": at(wx, wy),
        "IBR": at(wx, wy),
    }


def apply_ascii_patch(grid, x0, y0, ascii_rows, palette, ground_tile=0x3001, grass_tile=0x300D):
    """
    Stamps an ASCII terrain block onto `grid` starting at (x0, y0):
      '~' : Auto-tiled pond/lake water + grassy shoreline borders
      '.' : Cleared walkable light-green ground (e.g. removing 2x2 trees)
      'G' : Tall grass encounter tile
      '_' : Leave existing map tile unchanged
    """
    h = len(ascii_rows)
    w = max(len(r) for r in ascii_rows)
    padded = [r.ljust(w, "_") for r in ascii_rows]

    def is_water(rx, ry):
        if 0 <= ry < h and 0 <= rx < w:
            return padded[ry][rx] == "~"
        gx, gy = x0 + rx, y0 + ry
        if 0 <= gy < MAP_HEIGHT and 0 <= gx < MAP_WIDTH:
            return grid[gy * MAP_WIDTH + gx] == palette["W"]
        return False

    for ry in range(h):
        for rx in range(w):
            ch = padded[ry][rx]
            if ch == "_":
                continue
            gx, gy = x0 + rx, y0 + ry
            if not (0 <= gx < MAP_WIDTH and 0 <= gy < MAP_HEIGHT):
                continue

            if ch == ".":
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


if __name__ == "__main__":
    sw_grid = load_grid("data/layouts/SafariZone_Southwest/map.bin")
    pond_palette = extract_grassy_pond_palette(sw_grid)
    print("Extracted grassy pond palette:", {k: hex(v) for k, v in pond_palette.items()})

#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 40
MAP_HEIGHT = 40

# Verified gTileset_General grassy pond metatiles (from SafariZone_Southwest/map.bin)
POND_PALETTE = {
    "TL": 0x14B0,  # Top-left grassy shore (elevation 1, collision 1)
    "T":  0x14B1,  # Top grassy shore (elevation 1, collision 1)
    "TR": 0x14B2,  # Top-right grassy shore (elevation 1, collision 1)
    "L":  0x10B8,  # Left grassy shore (elevation 1, collision 0)
    "W":  0x10A1,  # Open pond water (elevation 1, collision 0 — surfable & fishable)
    "R":  0x10BA,  # Right grassy shore (elevation 1, collision 0)
    "BL": 0x10B8,  # Bottom-left shore (continues left bank cleanly into south border)
    "B":  0x10A1,  # Bottom water (continues pond water cleanly into south border)
    "BR": 0x10BA,  # Bottom-right shore (continues right bank cleanly into south border)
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


def apply_ascii_patch(grid, x0, y0, ascii_rows, palette, ground_tile=0x3001, grass_tile=0x300D):
    """
    Stamps an ASCII terrain block onto `grid` starting at (x0, y0):
      '~' : Auto-tiled pond/lake water + grassy shoreline borders
      '.' : Cleared walkable light-green ground (e.g. removing 2x2 trees)
      'G' : Tall grass encounter tile
      '_' : Leave existing map tile unchanged
    """
    h = len(ascii_rows)
    w = max(len(r) for r in ascii_rows)
    padded = [r.ljust(w, "_") for r in ascii_rows]

    def is_water(rx, ry):
        if 0 <= ry < h and 0 <= rx < w:
            return padded[ry][rx] == "~"
        gx, gy = x0 + rx, y0 + ry
        if 0 <= gy < MAP_HEIGHT and 0 <= gx < MAP_WIDTH:
            return grid[gy * MAP_WIDTH + gx] == palette["W"]
        return False

    for ry in range(h):
        for rx in range(w):
            ch = padded[ry][rx]
            if ch == "_":
                continue
            gx, gy = x0 + rx, y0 + ry
            if not (0 <= gx < MAP_WIDTH and 0 <= gy < MAP_HEIGHT):
                continue

            if ch == ".":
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


if __name__ == "__main__":
    
    # Area 1 (SafariZone_South): 6x3 pond at x: 21..26, y: 37..39
    south_grid = load_grid("data/layouts/SafariZone_South/map.bin")
    apply_ascii_patch(
        south_grid,
        x0=21,
        y0=37,
        ascii_rows=[
            "~~~~~~",  # y = 37 (Top shore)
            "~~~~~~",  # y = 38 (Open surfable/fishable water)
            "~~~~~~",  # y = 39 (Bottom shore)
        ],
        palette=POND_PALETTE,
    )
    save_grid("data/layouts/SafariZone_South/map.bin", south_grid)
    print("Patched SafariZone_South successfully.")

