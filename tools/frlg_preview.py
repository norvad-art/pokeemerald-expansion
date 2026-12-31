def build_tileset_dir_map():
    """Scans src/data/tilesets/ to map gTileset_* symbols to their actual folder paths."""
    gfx_to_dir = {}
    tilesets_src = Path("src/data/tilesets")

    # 1. Map every gTilesetTiles_* symbol to its directory from INCBIN paths
    if tilesets_src.exists():
        for h_file in tilesets_src.rglob("*.h"):
            text = h_file.read_text(encoding="utf-8", errors="ignore")
            for sym, path_str in re.findall(
                r"(gTilesetTiles_\w+)\s*\[\s*\]\s*=\s*INCBIN_\w+\(\s*\"([^\"]+)\"", text
            ):
                gfx_to_dir[sym] = Path(path_str).parent

    # 2. Map every gTileset_* struct to its gTilesetTiles_* symbol
    sym_to_dir = {}
    if tilesets_src.exists():
        for h_file in tilesets_src.rglob("*.h"):
            text = h_file.read_text(encoding="utf-8", errors="ignore")
            for sym, body in re.findall(
                r"const\s+struct\s+Tileset\s+(gTileset_\w+)\s*=\s*\{([^}]+)\};", text
            ):
                m = re.search(r"\.tiles\s*=\s*(gTilesetTiles_\w+)", body)
                if m and m.group(1) in gfx_to_dir:
                    sym_to_dir[sym] = gfx_to_dir[m.group(1)]

    return sym_to_dir


def resolve_tileset_dir(symbol, is_secondary, sym_to_dir):
    if symbol in sym_to_dir and sym_to_dir[symbol].exists():
        return sym_to_dir[symbol]

    sub = "secondary" if is_secondary else "primary"
    base_dir = Path(f"data/tilesets/{sub}")
    raw = symbol.replace("gTileset_", "")

    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", raw).lower().replace("__", "_")
    candidates = [
        base_dir / raw.lower(),
        base_dir / snake,
        base_dir / f"{snake}_frlg",
        base_dir / f"{raw.lower()}_frlg",
    ]
    for c in candidates:
        if c.exists():
            return c

    # Last-resort recursive scan inside data/tilesets for a matching folder name
    norm_target = re.sub(r"[^a-z0-9]", "", raw.lower())
    for folder in Path("data/tilesets").rglob("*"):
        if folder.is_dir() and (folder / "metatiles.bin").exists():
            norm_folder = re.sub(r"[^a-z0-9]", "", folder.name.lower())
            if norm_folder in (norm_target, f"{norm_target}frlg"):
                return folder

    raise FileNotFoundError(
        f"Could not find tileset directory for '{symbol}'. "
        f"Available in {base_dir}: {[p.name for p in base_dir.iterdir() if p.is_dir()]}"
    )
