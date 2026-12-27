#!/usr/bin/env python3
import struct
from pathlib import Path

MAP_WIDTH = 20
MAP_HEIGHT = 20

# Pure 4x4 building layout matrix (door 0x021 at offset +1, +3; window 0x013 at +2, +3)
LITTLEROOT_BUILDING_4X4 = [
    [0x008, 0x009, 0x009, 0x00A],  # Row 1: roof top
    [0x010, 0x011, 0x011, 0x012],  # Row 2: roof / upper wall
    [0x018, 0x019, 0x00B, 0x01A],  # Row 3: wall + door top + window top
    [0x020, 0x021, 0x013, 0x022],  # Row 4: base wall + walkable door (0x021) + window base (0x013)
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

def place_building(grid, x0, y0, matrix, width=MAP_WIDTH, height=MAP_HEIGHT, door_meta=0x021, doormat_meta=0x201):
    house_flags = [
        [grid[(4 + dy) * width + 3] & 0xFC00 for _ in range(4)]
        for dy in range(4)
    ]

    for dy, row in enumerate(matrix):
        for dx, meta_id in enumerate(row):
            gx, gy = x0 + dx, y0 + dy
            if 0 <= gx < width and 0 <= gy < height:
                flags = 0x0000 if meta_id == door_meta else house_flags[min(dy, 3)][min(dx, 3)]
                grid[gy * width + gx] = flags | meta_id
                if meta_id == door_meta and doormat_meta is not None and (gy + 1) < height:
                    front_idx = (gy + 1) * width + gx
                    elev_flags = grid[front_idx] & 0xF000  # Keep ground elevation, collision = 0 (walkable)
                    grid[front_idx] = elev_flags | doormat_meta

def place_sign(grid, pos, width=MAP_WIDTH, height=MAP_HEIGHT):
    if pos is not None:
        sx, sy = pos
        if 0 <= sx < width and 0 <= sy < height:
            grid[sy * width + sx] = 0x0C03

def patch_littleroot(grid, x0=13, y0=12, town_sign_pos=(9, 3), daycare_sign_pos=(12, 15)):
    place_building(grid, x0=x0, y0=y0, matrix=LITTLEROOT_BUILDING_4X4)
    place_sign(grid, town_sign_pos)
    place_sign(grid, daycare_sign_pos)

if __name__ == "__main__":
    map_path = "data/layouts/LittlerootTown/map.bin"
    littleroot_grid = load_grid(map_path)
    patch_littleroot(littleroot_grid, x0=13, y0=12, town_sign_pos=(9, 3), daycare_sign_pos=(12, 15))
    save_grid(map_path, littleroot_grid)
    print("Patched LittlerootTown successfully.")
