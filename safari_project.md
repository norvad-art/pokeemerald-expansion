# Safari - Project Documentation & Roadmap

## Project Overview
- **Base Codebase:** `rh-hideout/pokeemerald-expansion` (trimmed to Gen 1-3, `NATIONAL_DEX_COUNT = 386`)
- **Concept & Scope:** A cozy, zero-battle Pokemon Emerald ROM hack inspired by *Animal Crossing*'s museum and *Pokemon: Let's Go!*. The map layout consists solely of Littleroot Town and the Safari Zone (plus its Rest Houses), focused on exploring, catching all Gen 1-3 Pokemon (386 species), completing NPC requests/trades, and spending research grants.
- **Storage Capacity:** Standard 14 PC boxes x 30 slots (420 PC slots) + 6 party slots (426 total), providing full headroom for a complete 386-species Living Dex without altering Flash save sector sizes.

## Workflow & Conventions
- **Editing & Building:** Edited in VS Code and compiled via GitHub Actions (no Porymap GUI required; always clear emulator `.sav` files when testing startup or save-variable changes).
- **Map Scripting Convention:** Keep original `.inc` map files renamed as `og_scripts.inc` (with `Old_` prefixes on overridden labels) and write all new map events in `scripts.pory` with `.include ".../og_scripts.inc"` at the bottom.
- **Global Scripting Convention:** Place global overworld scripts in `data/scripts/*.inc` and include them at the bottom of `data/event_scripts.s` (use standard ASCII characters only in `.inc` strings to avoid `preproc` errors).

---

## Completed Features

### 1. Intro Truck Skip (`src/new_game.c` & `src/overworld.c`)
- `WarpToTruck()` warps directly to `MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB` at `(6, 7)` with `VAR_LITTLEROOT_INTRO_STATE = 7`, `VAR_LITTLEROOT_TOWN_STATE = 5`, and `FLAG_HIDE_LITTLEROOT_TOWN_BIRCHS_LAB_BIRCH` cleared.
- `CB2_NewGame()` uses `FieldCB_DefaultWarpExit` (or `FieldCB_WarpExitFadeFromBlack` for FRLG) and clears `gFieldCallback2 = NULL`.

### 2. Birch's Lab Starter Kit (`data/maps/LittlerootTown_ProfessorBirchsLab/scripts.pory`)
- Lets the player choose Bulbasaur, Charmander, or Squirtle (Level 5), registers their 3-stage line, unlocks the National Dex, Running Shoes, all 6 Safari Zone areas (`FLAG_SYS_GAME_CLEAR`), and Dynamo/Balance Badges (`FLAG_BADGE03_GET`, `FLAG_BADGE05_GET`) for overworld Rock Smash and Surf.
- Grants Town Map, Pokeblock Case, Mach Bike, Acro Bike, Old/Good/Super Rods, HM03 Surf, HM06 Rock Smash, 10 Poke Balls, and 3,000 Yen.

### 3. Free Safari Zone Entry (`data/maps/Route121_SafariZoneEntrance/scripts.pory` + `og_scripts.inc`)
- Removed the 500 Yen fee check/deduction and money box UI; full `EventScript_PokemonCenterPC` is active in the entrance lobby.

### 4. Catch-Only Full Evolutionary Family Pokedex Registration (`src/pokedex.c`)
- Disabled `FLAG_SET_SEEN` on wild encounters so entries only unlock when obtained in the party or PC (and stay permanently registered even if released or traded later).
- Hooked `FLAG_SET_CAUGHT` in `GetSetPokedexFlag()` using `NationalPokedexNumToSpecies(nationalDexNo + 1)`, `GetRootEvolutionSpecies()`, and `SetEvolutionBranchCaught()` so obtaining any single Pokemon marks its entire evolutionary line (including branching evolutions such as Oddish/Gloom/Vileplume/Bellossom) as Seen and Caught.

### 5. Automatic Escalating Pokedex Milestone Grants + Birch Notification
- **Save Variables (`include/constants/vars.h`):** Allocated `VAR_POKEDEX_MILESTONE_TIER` (`0x40F7`), `VAR_PENDING_GRANT_YEN_LO` (`0x40F8`), and `VAR_PENDING_GRANT_YEN_HI` (`0x40F9`).
- **Milestone Logic (`src/pokedex.c` & `include/pokedex.h`):** Hooked `CheckPokedexMilestoneGrants()` inside `FLAG_SET_CAUGHT` to track National Dex `OWN` count across 11 escalating tiers (Total Grant Money: 273,000 Yen):
  - Tier 1: 10 species -> 2,000 Yen
  - Tier 2: 25 species -> 3,500 Yen
  - Tier 3: 45 species -> 5,000 Yen
  - Tier 4: 70 species -> 7,500 Yen
  - Tier 5: 100 species -> 10,000 Yen
  - Tier 6: 135 species -> 15,000 Yen
  - Tier 7: 175 species -> 20,000 Yen
  - Tier 8: 220 species -> 25,000 Yen
  - Tier 9: 270 species -> 35,000 Yen
  - Tier 10: 325 species -> 50,000 Yen
  - Tier 11: 386 species -> 100,000 Yen
- **Overworld Notification (`src/field_control_avatar.c`, `data/scripts/pokedex_milestones.inc`, `data/event_scripts.s`):** Intercepts `ProcessPlayerFieldInput()` whenever `GetPendingPokedexGrantYen() > 0` and field controls are unlocked, executing `EventScript_BirchPokedexMilestoneGrant` to deposit the funds via `ClaimPendingPokedexGrant()` and display Prof. Birch's PokeNav grant message box at the bottom of the screen (safe inside the Safari Zone and across exit warps).

### 6. In-Bag `ITEM_TOWN_MAP`, 6-Area Safari Zone `MAPSEC` Split & Directional Signs
- **Town Map Starter Grant (`data/maps/LittlerootTown_ProfessorBirchsLab/scripts.pory`):** Added `ITEM_TOWN_MAP` to `EventScript_GiveStarterKit` so players can view the Region Map directly from their Bag or Select-register it.
- **6-Sector Region Map Split (`src/data/region_map/region_map_sections.json`):** Split `MAPSEC_SAFARI_ZONE` into 6 distinct `MAPSEC` entries arranged in a clean 3x2 grid (`x: 15..17, y: 1..2`) so both the Town Map cursor and Pokedex Area habitat screen highlight each sub-area individually:
  - `MAPSEC_SAFARI_ZONE_NORTHWEST` (`SAFARI ZONE NW`, `(15, 1)`)
  - `MAPSEC_SAFARI_ZONE_NORTH` (`SAFARI ZONE NORTH`, `(16, 1)`)
  - `MAPSEC_SAFARI_ZONE_NORTHEAST` (`SAFARI ZONE NE`, `(17, 1)`)
  - `MAPSEC_SAFARI_ZONE_SOUTHWEST` (`SAFARI ZONE SW`, `(15, 2)`)
  - `MAPSEC_SAFARI_ZONE` (`SAFARI ZONE SOUTH`, `(16, 2)`)
  - `MAPSEC_SAFARI_ZONE_SOUTHEAST` (`SAFARI ZONE SE`, `(17, 2)`)
- **Map Headers & Directional Signs (`data/maps/SafariZone_*/map.json`, `scripts.pory`, `og_scripts.inc`):** Assigned each Safari Zone map its corresponding `region_map_section`, converted all 6 `scripts.inc` files to `og_scripts.inc` + `scripts.pory`, and added readable directional `bg_events` signs near key landmarks in all 6 areas.

---

## Inventory of Modified & Added Files

### C Source & Header Files
- `src/new_game.c` *(Modified — intro truck skip)*
- `src/overworld.c` *(Modified — direct warp into Birch's Lab)*
- `src/pokedex.c` *(Modified — catch-only dex registration, full evolutionary branch unlock, milestone grant checks)*
- `include/pokedex.h` *(Modified — milestone grant helper declarations)*
- `include/constants/vars.h` *(Modified — allocated `VAR_POKEDEX_MILESTONE_TIER`, `VAR_PENDING_GRANT_YEN_LO`, `VAR_PENDING_GRANT_YEN_HI`)*
- `src/field_control_avatar.c` *(Modified — overworld PokeNav grant notification trigger)*

### Data & Global Script Files
- `src/data/region_map/region_map_sections.json` *(Modified — split Safari Zone into 6 `MAPSEC` entries on a 3x2 grid)*
- `data/scripts/pokedex_milestones.inc` *(Added — Prof. Birch PokeNav grant notification script)*
- `data/event_scripts.s` *(Modified — included `data/scripts/pokedex_milestones.inc`)*

### Map JSON & Script Files
- `data/maps/LittlerootTown_ProfessorBirchsLab/scripts.pory` *(Added/Modified — starter selection, National Dex/badges/HMs/bikes/rods/Town Map starter kit)*
- `data/maps/LittlerootTown_ProfessorBirchsLab/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/Route121_SafariZoneEntrance/scripts.pory` *(Added/Modified — free Safari Zone entry + PC access)*
- `data/maps/Route121_SafariZoneEntrance/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_South/map.json` *(Modified — added directional sign `bg_event`)*
- `data/maps/SafariZone_South/scripts.pory` *(Added — South area directional sign script)*
- `data/maps/SafariZone_South/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Southeast/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_SOUTHEAST` + directional sign `bg_event`)*
- `data/maps/SafariZone_Southeast/scripts.pory` *(Added — Southeast area directional sign script)*
- `data/maps/SafariZone_Southeast/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Southwest/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_SOUTHWEST` + directional sign `bg_event`)*
- `data/maps/SafariZone_Southwest/scripts.pory` *(Added — Southwest area directional sign script)*
- `data/maps/SafariZone_Southwest/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_North/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_NORTH` + directional sign `bg_event`)*
- `data/maps/SafariZone_North/scripts.pory` *(Added — North area directional sign script)*
- `data/maps/SafariZone_North/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Northeast/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_NORTHEAST` + directional sign `bg_event`)*
- `data/maps/SafariZone_Northeast/scripts.pory` *(Added — Northeast area directional sign script)*
- `data/maps/SafariZone_Northeast/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Northwest/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_NORTHWEST` + directional sign `bg_event`)*
- `data/maps/SafariZone_Northwest/scripts.pory` *(Added — Northwest area directional sign script)*
- `data/maps/SafariZone_Northwest/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/region_map/region_map_layout.h` 
---

## Remaining Roadmap

### Step #4 (Up Next): Safari Zone Vendor NPC & Fun Evolution Candies
- Place a Pokemart clerk NPC inside the Safari Zone entrance or Rest House selling Repels, Berries, Rare Candies, Exp. Candies, Evolution Stones, and Linking Cords (plus optional Safari Ball refills or step upgrades).

### Step #5: In-Zone Pokemon Request NPCs (Research Bounties)
- Place Researcher NPCs inside the Safari Zone Rest Houses who pay cash bounties for catching requested species (scanning both the active party and PC Boxes automatically).

### Step #6: In-Zone NPC Trades (`src/data/ingame_trades.h` + `scripts.pory`)
- Add NPC collectors in the Rest Houses who trade rare or starter/version-exclusive Pokemon with the player to help fill Pokedex entries.

### Step #7: Gen 1-3 Wild Encounter Tables (`src/data/wild_encounters.json`)
- Populate all 192 encounter slots across the 6 Safari Zone areas (12 Grass + 5 Surf + 10 Fishing + 5 Rock Smash per area = 32 slots x 6 areas) so all ~190 Gen 1-3 evolutionary families (386 total species, including unchosen starters) are discoverable and catchable.
