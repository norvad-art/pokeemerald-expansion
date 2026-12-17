#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 40
MAP_HEIGHT = 40

# Verified gTileset_General flat pond/lake metatiles (from SafariZone_Southeast/map.bin)
TILE_SHORE_TL  = 0x1188  # elevation 1, collision 0
TILE_SHORE_T1  = 0x115A  # elevation 1, collision 0
TILE_SHORE_T2  = 0x115B  # elevation 1, collision 0
TILE_SHORE_TR  = 0x1189  # elevation 1, collision 0
TILE_SHORE_L   = 0x1162  # elevation 1, collision 0
TILE_WATER     = 0x1170  # elevation 1, collision 0 (surfable & fishable)
TILE_SHORE_R   = 0x1164  # elevation 1, collision 0
TILE_SHORE_BL  = 0x1190  # elevation 1, collision 0
TILE_SHORE_B1  = 0x11A0  # elevation 1, collision 0
TILE_SHORE_B2  = 0x11A1  # elevation 1, collision 0
TILE_SHORE_BR  = 0x1191  # elevation 1, collision 0

def stamp_pond(grid, x0, y0, width, height):
    x1 = x0 + width - 1
    y1 = y0 + height - 1
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if y == y0:
                if x == x0:
                    tile = TILE_SHORE_TL
                elif x == x1:
                    tile = TILE_SHORE_TR
                else:
                    tile = TILE_SHORE_T1 if (x - x0) % 2 == 1 else TILE_SHORE_T2
            elif y == y1:
                if x == x0:
                    tile = TILE_SHORE_BL
                elif x == x1:
                    tile = TILE_SHORE_BR
                else:
                    tile = TILE_SHORE_B1 if (x - x0) % 2 == 1 else TILE_SHORE_B2
            else:
                if x == x0:
                    tile = TILE_SHORE_L
                elif x == x1:
                    tile = TILE_SHORE_R
                else:
                    tile = TILE_WATER
            grid[y * MAP_WIDTH + x] = tile

def patch_map(path_str, ponds):
    path = Path(path_str)
    data = path.read_bytes()
    expected_bytes = MAP_WIDTH * MAP_HEIGHT * 2
    if len(data) != expected_bytes:
        raise ValueError(f"{path}: expected {expected_bytes} bytes, got {len(data)}")

    grid = list(struct.unpack(f"<{MAP_WIDTH * MAP_HEIGHT}H", data))
    for (x0, y0, w, h) in ponds:
        stamp_pond(grid, x0, y0, w, h)

    path.write_bytes(struct.pack(f"<{MAP_WIDTH * MAP_HEIGHT}H", *grid))
    print(f"Patched {path} with {len(ponds)} pond(s).")

if __name__ == "__main__":
    # Area 1 (SafariZone_South): 6x3 pond 6 tiles below the Pokeblock Feeder (x: 22..27, y: 34..36)
    patch_map("data/layouts/SafariZone_South/map.bin", [
        (22, 34, 6, 3),
    ])
