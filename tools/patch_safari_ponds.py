#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 40
MAP_HEIGHT = 40

# Verified gTileset_General pond metatiles (from SafariZone_Southwest/map.bin)
TILE_SHORE_TL = 0x14B0  # elevation 1, collision 1
TILE_SHORE_T  = 0x14B1  # elevation 1, collision 1
TILE_SHORE_TR = 0x14B2  # elevation 1, collision 1
TILE_SHORE_L  = 0x10B8  # elevation 1, collision 0
TILE_WATER    = 0x10A1  # elevation 1, collision 0 (surfable & fishable)
TILE_SHORE_R  = 0x10BA  # elevation 1, collision 0
TILE_SHORE_BL = 0x10C0  # elevation 1, collision 0
TILE_SHORE_B  = 0x10C1  # elevation 1, collision 0
TILE_SHORE_BR = 0x10C2  # elevation 1, collision 0


def stamp_pond(grid, x0, y0, width, height):
    x1 = x0 + width - 1
    y1 = y0 + height - 1
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if y == y0:
                tile = TILE_SHORE_TL if x == x0 else (TILE_SHORE_TR if x == x1 else TILE_SHORE_T)
            elif y == y1:
                tile = TILE_SHORE_BL if x == x0 else (TILE_SHORE_BR if x == x1 else TILE_SHORE_B)
            else:
                tile = TILE_SHORE_L if x == x0 else (TILE_SHORE_R if x == x1 else TILE_WATER)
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
    # Area 1 (SafariZone_South): 7x5 pond in the south-central clearing (x: 18..24, y: 32..36)
    patch_map("data/layouts/SafariZone_South/map.bin", [
        (18, 32, 7, 5),
    ])
