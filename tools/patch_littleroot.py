#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 20
MAP_HEIGHT = 20

# Littleroot Town 4x4 building layout matrix (door 0x013 at offset +2, +3)
LITTLEROOT_BUILDING_4X4 = [
    [0x008, 0x009, 0x009, 0x00A],  # Row 1: roof top
    [0x010, 0x011, 0x011, 0x012],  # Row 2: roof / upper wall
    [0x018, 0x019, 0x00B, 0x01A],  # Row 3: wall + door top
    [0x020, 0x021, 0x013, 0x022],  # Row 4: base wall + walkable door
]

def load_grid(path_str, width=MAP_WIDTH, height=MAP_HEIGHT):
    path = Path(path_str)
    data = path.read_bytes()
    expected = width * height * 2
    if len(data) != expected:
        raise ValueError(f"{path}: expected {expected} bytes, got {len(data)}")
    return list(struct.unpack(f"<{width * height}H", data))

def save_grid(path_str, grid, width=MAP_WIDTH, height=MAP_HEIGHT):
    Path(path_str).write_bytes(struct.pack(f"<{width * height}H", *grid))

def place_building(grid, x0, y0, matrix, width=MAP_WIDTH, height=MAP_HEIGHT, door_meta=0x013):
    """
    Stamps a 2D metatile matrix onto `grid` with top-left at (x0, y0).
    Copies exact collision/elevation flags from the player's house at (3, 4..7)
    and assigns walkable door flags from (4, 7) to `door_meta`.
    """
    house_flags = [
        [grid[(4 + dy) * width + 3] & 0xFC00 for _ in range(4)]
        for dy in range(4)
    ]
    door_flags = grid[7 * width + 4] & 0xFC00

    for dy, row in enumerate(matrix):
        for dx, meta_id in enumerate(row):
            gx, gy = x0 + dx, y0 + dy
            if 0 <= gx < width and 0 <= gy < height:
                flags = door_flags if meta_id == door_meta else house_flags[min(dy, 3)][min(dx, 3)]
                grid[gy * width + gx] = flags | meta_id

def patch_littleroot(grid, x0=13, y0=12, sign_pos=(16, 16), width=MAP_WIDTH, height=MAP_HEIGHT):
    place_building(grid, x0=x0, y0=y0, matrix=LITTLEROOT_BUILDING_4X4, width=width, height=height)
    if sign_pos is not None:
        sx, sy = sign_pos
        if 0 <= sx < width and 0 <= sy < height:
            grid[sy * width + sx] = grid[7 * width + 7]

if __name__ == "__main__":
    map_path = "data/layouts/LittlerootTown/map.bin"
    littleroot_grid = load_grid(map_path)
    patch_littleroot(littleroot_grid, x0=13, y0=12, sign_pos=(16, 16))
    save_grid(map_path, littleroot_grid)
    print("Patched LittlerootTown successfully.")
