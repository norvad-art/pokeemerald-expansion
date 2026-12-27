# Safari - Project Documentation & Roadmap

## Project Overview
- **Base Codebase:** `rh-hideout/pokeemerald-expansion` (trimmed to Gen 1-3, `NATIONAL_DEX_COUNT = 386`)
- **Concept & Scope:** A cozy, zero-battle Pokemon Emerald ROM hack inspired by *Animal Crossing*'s museum and *Pokemon: Let's Go!*. The map layout consists solely of Littleroot Town and the Safari Zone (plus its Rest Houses and Oceanic Museum interior), focused on exploring, catching all Gen 1-3 Pokemon (386 species), completing NPC requests/trades, and spending research grants.
- **Storage Capacity:** Standard 14 PC boxes x 30 slots (420 PC slots) + 6 party slots (426 total), providing full headroom for a complete 386-species Living Dex without altering Flash save sector sizes.

## Workflow & Conventions
- **Editing & Building:** Edited in VS Code / `github.dev` and compiled via GitHub Actions (no Porymap GUI required; always clear emulator `.sav` files when testing startup or save-variable changes).
- **Map Scripting Convention:** Keep original `.inc` map files renamed as `og_scripts.inc` (with `Old_` prefixes on overridden labels) and write all new map events in `scripts.pory` with `.include ".../og_scripts.inc"` at the bottom.
- **Global Scripting Convention:** Place global overworld scripts in `data/scripts/*.inc` and include them at the bottom of `data/event_scripts.s` (use standard ASCII characters only in `.inc` strings to avoid `preproc` errors).
- **Map Binary Patching & Preview Convention:** Patch `40x40` `map.bin` files via `tools/patch_safari_ponds.py` inside GitHub Actions workflows (`.github/workflows/safari_ponds_ci.yml` for ROM builds and `.github/workflows/preview_maps.yml` for fast ~15s PNG map + metatile reference previews) without mutating tracked `.bin` files in Git.

---

## Completed Features

### 1. Intro Truck Skip (`src/new_game.c` & `src/overworld.c`)
- `WarpToTruck()` warps directly to `MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB` at `(6, 7)` with `VAR_LITTLEROOT_INTRO_STATE = 7`, `VAR_LITTLEROOT_TOWN_STATE = 5`, and `FLAG_HIDE_LITTLEROOT_TOWN_BIRCHS_LAB_BIRCH` cleared.
- `CB2_NewGame()` uses `FieldCB_DefaultWarpExit` (or `FieldCB_WarpExitFadeFromBlack` for FRLG) and clears `gFieldCallback2 = NULL`.

### 2. Birch's Lab Starter Kit (`data/maps/LittlerootTown_ProfessorBirchsLab/scripts.pory`)
- Lets the player choose Bulbasaur, Charmander, or Squirtle (Level 5), registers their 3-stage line, unlocks the National Dex, Running Shoes, all 6 Safari Zone areas (`FLAG_SYS_GAME_CLEAR`), and Dynamo/Balance Badges (`FLAG_BADGE03_GET`, `FLAG_BADGE05_GET`) for overworld Rock Smash and Surf.
- Grants Town Map, Mach Bike, Acro Bike, Old/Good/Super Rods, HM03 Surf, HM06 Rock Smash, 10 Poke Balls, and 3,000 Yen (removed `ITEM_POKEBLOCK_CASE` to keep gameplay streamlined).

### 3. Free & Pokeblock-Free Safari Zone Entry (`data/maps/Route121_SafariZoneEntrance/scripts.pory` + `og_scripts.inc`)
- Removed the 500 Yen fee check/deduction, money box UI, and `ITEM_POKEBLOCK_CASE` entry requirement; full `EventScript_PokemonCenterPC` is active in the entrance lobby.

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

### 7. Gen 1-3 Wild Encounter Tables & Breakable Rock Expansion (`src/data/wild_encounters.json` & `data/maps/SafariZone_*/map.json`)
- **Breakable Rocks Added (`map.json`):** Added 4 `OBJ_EVENT_GFX_BREAKABLE_ROCK` objects (`EventScript_RockSmash`, `FLAG_TEMP_11`..`14`) to `SafariZone_South`, `SafariZone_Southeast`, `SafariZone_Southwest`, and `SafariZone_Northwest` (`SafariZone_North` and `SafariZone_Northeast` already had 6 and 5 rocks respectively), expanding total active wild encounter slots from 127 to **147 slots** across all 6 areas.
- **147-Slot Wild Encounter Tables (`src/data/wild_encounters.json`):**
  - Configured `12` Land + `5` Rock Smash (`encounter_rate: 45`) + `5` Water (`encounter_rate: 9`) + `10` Fishing (`encounter_rate: 35`) across all 6 Safari Zone areas (162 total active encounter slots including Area 1, 4, and 6 ponds).
  - **Themed Level Curve (`Lv. 10-45`):** Scales from `Lv. 10-25` for common meadow/forest/pond species up to `Lv. 30-45` for rare, pseudo-legendary, and legendary encounters for natural progression, low Living Dex candy grind, and strategic **Repel** filtering.
  - **All 9 Starters Catchable in Wild (`4%-5%`):** Kanto starters (`Bulbasaur`, `Charmander`, `Squirtle`) in `South`; Johto starters (`Chikorita`, `Cyndaquil`, `Totodile`) in `Southwest`; Hoenn starters (`Treecko`, `Torchic`, `Mudkip`) in `Southeast`.
  - **11 Roaming/Minor Legendaries in Rare Wild Slots (`1%-4%`):** `Suicune` (`Southeast` Surf), `Latias` (`Southwest` Surf), `Raikou` (`North` Land), `Registeel` (`North` Rock Smash), `Moltres` & `Entei` (`Northeast` Land), `Zapdos` & `Latios` (`Northwest` Land), `Articuno` (`Northwest` Surf), and `Regirock` & `Regice` (`Northwest` Rock Smash).
  - **Clean Rock Smash Pools:** Non-rock species (`Krabby`, `Corphish`, `Shellder`, `Slowpoke`, `Venonat`, `Paras`, `Nincada`, `Heracross`, `Sneasel`) were placed in Land, Water, or Fishing tables so Rock Smash exclusively features rock/ground/ruin species (`Diglett`, `Sandshrew`, `Cubone`, `Onix`, `Shuckle`, `Geodude`, `Nosepass`, `Corsola`, `Pineco`, `Seedot`, `Ledyba`, `Spinarak`, `Pinsir`, `Unown`, `Baltoy`, `Lunatone`, `Solrock`, `Aron`, `Rhyhorn`, `Swinub`, `Snorunt`, `Swablu`) and Regis.

### 8. Browser-Based Map Patching, PNG Preview Renderer & Area 1 Pond Expansion
- **ASCII Auto-Tiler Map Patcher (`tools/patch_safari_ponds.py`):** Built a Python map patcher that edits `40x40` `map.bin` layouts directly on the GitHub Actions runner using an ASCII grid (`~` = auto-tiled water + shoreline borders, `.` = cleared walkable ground, `G` = encounter tall grass, `_` = unchanged). Verified the exact `gTileset_General` / `gTileset_Lilycove` grassy pond metatile palette (`0x14B0..0x14B2` top shore, `0x10B8` / `0x10A1` / `0x10BA` open water & side banks, and `0x3002` clean dark-green grass bottom pond lip).
- **Area 1 (`SafariZone_South`) Pond & Meadow Layout:**
  - Placed a `6x3` surfable/fishable pond in the central meadow at `x: 21..26, y: 29..31` with its clean bottom shoreline lip (`0x3002`) on `y: 32`.
  - Added a `2`-row walkable path strip (`y: 33..34`) and a new `6x4` encounter tall grass patch (`0x300D`) in the south clearing (`x: 21..26, y: 35..38`), keeping the south border trees (`y: 39`) intact.
- **Fast PNG Map & Tileset Preview Pipeline (`tools/render_safari_preview.py` & `.github/workflows/preview_maps.yml`):** Created a ~15-second GitHub Actions workflow using Pillow to composite `tiles.png`, `metatiles.bin`, and `.pal` files from `primary/general` and `secondary/lilycove` (`NUM_TILES_IN_PRIMARY = 512`, `NUM_METATILES_IN_PRIMARY = 512`) into coordinate-labeled `640x640` PNG previews (`preview_SafariZone_*.png`) plus a hex-indexed `preview_tileset_reference.png` sheet.
- **Dedicated Pond ROM Build Workflow (`.github/workflows/safari_ponds_ci.yml`):** Added a separate CI workflow that runs `tools/patch_safari_ponds.py` prior to `make` and caches `build/` against `tools/patch_safari_ponds.py`, preserving `.github/workflows/safari_ci.yml` as an untouched fallback.

### 9. Museum Curator NPC & Slateport Oceanic Museum Warp Connection
- **Curator NPC (`data/maps/SafariZone_South/map.json` & `scripts.pory`):** Placed `OBJ_EVENT_GFX_OLD_MAN` at `(26, 24)` (`SafariZone_South_EventScript_MuseumCurator`) with a `MSGBOX_YESNO` prompt that hides Team Aqua grunts (`FLAG_HIDE_SLATEPORT_CITY_OCEANIC_MUSEUM_AQUA_GRUNTS`), ensures Capt. Stern is visible (`clearflag(FLAG_HIDE_SLATEPORT_CITY_OCEANIC_MUSEUM_2F_CAPTAIN_STERN)`), and warps the player into `MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_1F` at `(9, 7)`, plus a dedicated return warp at `(26, 25)` (`warp_id: 1`).
- **Museum Interior Setup (`data/maps/SlateportCity_OceanicMuseum_1F/map.json` & `2F/map.json`):** Enabled `allow_running: true` on both floors, removed the 50 Yen entrance fee `coord_events` on `1F`, and retargeted the south exit warps at `(9, 8)` and `(10, 8)` directly back to `MAP_SAFARI_ZONE_SOUTH` (`dest_warp_id: 1`).
- **Step Counter Pause (`src/safari_zone.c`):** Updated `SafariZoneTakeStep()` to skip decrementing `sSafariZoneStepCounter` while inside `MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_1F` or `MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_2F` so exploring the Museum preserves Safari steps and balls.

### 10. Safari Zone Entrance Supply Vendor & 3-Tier Catching Charm Upgrade
- **Vendor NPC & Streamlined Mart (`data/maps/Route121_SafariZoneEntrance/map.json` & `scripts.pory`):** Placed `OBJ_EVENT_GFX_TEALA` at `(17, 8)` (`Route121_SafariZoneEntrance_EventScript_MartClerk`) selling Repels (`Repel`, `Super Repel`, `Max Repel`), Leveling Candies (`Rare Candy`, `Exp. Candy S`, `Exp. Candy M`, `Exp. Candy L`), Evolution Stones (`Fire`, `Water`, `Thunder`, `Leaf`, `Moon`, `Sun`), Held/Special Evolution Items (`King's Rock`, `Metal Coat`, `Dragon Scale`, `Upgrade`, `Deep Sea Tooth`, `Deep Sea Scale`, `Prism Scale`), and `ITEM_LINKING_CORD` (dropped Escape Rope and Pokeblock Blender to keep gameplay simple and cozy).
- **3-Tier Catching Charm Upgrade (`include/constants/vars.h`, `src/battle_script_commands.c`, `Route121_SafariZoneEntrance/scripts.pory`):**
  - Allocated `VAR_CATCHING_CHARM_TIER` (`0x40FA`).
  - Added 3-tier purchase/upgrade flow at the Mart Clerk: **Tier 1** (`10,000 Yen` -> `1.35x` catch odds + grants `ITEM_CATCHING_CHARM`), **Tier 2** (`25,000 Yen` -> `1.70x` catch odds), and **Tier 3** (`50,000 Yen` -> `2.10x` catch odds).
  - Hooked `VAR_CATCHING_CHARM_TIER` into `ComputeCaptureOdds()` in `src/battle_script_commands.c`.

### 11. Safari Museum System (17-Type Wings, 5 Fossil Egg Quests & Donation Protection)
- **Save Variables (`include/constants/vars.h`):** Allocated `VAR_MUSEUM_TYPES_LO` (`0x40FB`), `VAR_MUSEUM_TYPES_HI` (`0x40FC`), `VAR_MUSEUM_FOSSIL_PROGRESS_LO` (`0x40FD`), `VAR_MUSEUM_FOSSIL_PROGRESS_HI` (`0x40FE`), and `VAR_MUSEUM_FOSSIL_EGGS_CLAIMED` (`0x40FF`).
- **C Backend & Specials (`src/pokedex.c`, `include/pokedex.h`, `data/specials.inc`):**
  - Supports donating directly from **PC Boxes** (`chooseboxmon`) or **Party** (`ChoosePartyMon`) while enforcing keeping at least 1 party member.
  - **17-Type Wings (`SlateportCity_OceanicMuseum_1F`):** Accepts regular Pokemon only (excludes Eggs, Legendaries/Mythicals, all 9 Starter lines, and all 5 Fossil lines), tracks all 17 classic Gen 1-3 types, pays **5,000 Yen** per newly filled Type Wing (`85,000 Yen` total), and awards **`ITEM_MYSTIC_TICKET`** at **10/17** wings (`FLAG_RECEIVED_MYSTIC_TICKET`) and **`ITEM_OLD_SEA_MAP`** at **17/17 wings + 250 Pokedex caught** (`FLAG_RECEIVED_OLD_SEA_MAP`).
  - **2F Paleontology Wing & 5 Fossil Egg Quests (`SlateportCity_OceanicMuseum_2F` Capt. Stern):** Unlocks upon donating **`SPECIES_RELICANTH`** (1% Super Rod in `SafariZone_North`), then accepts the 4 required evolved specimens for each of the 5 exclusive Fossil Eggs (`Omanyte`, `Kabuto`, `Lileep`, `Anorith`, `Aerodactyl` — explicitly allowing `Charizard` for the Aerodactyl set) and awards Level 5 Eggs via `giveegg`.
  - **Triple Donation Protection:** Automatically blocks donating any Pokemon that has a **PC Marking** (`MON_DATA_MARKINGS != 0`, e.g., Heart/Circle/Square/Triangle in PC), is **holding any item** (`MON_DATA_HELD_ITEM != ITEM_NONE`), or is stored in **Box 14** (protected Living Dex box).

### 12. Littleroot Town Daycare Relocation & Universal Breeding Pair Exchange (Part 1)
- **Littleroot Town Relocation & Layout Patcher (`tools/patch_littleroot.py`, `data/maps/LittlerootTown/map.json`, `scripts.pory`, `og_scripts.inc`):**
  - Relocated the Pokemon Day Care building (`MAP_ROUTE117_POKEMON_DAY_CARE`) into Littleroot Town (`x0=13, y0=12`, door warp at `(14, 15)`), placed `LOCALID_LITTLEROOT_DAYCARE_MAN` at `(17, 15)` (`LittlerootTown_EventScript_DaycareMan`), and aligned `TownSign` `(9, 3)` and `DaycareSign` `(12, 15)` `bg_events` at `elevation: 3`.
- **Incense Removal & Live Egg Preview (`src/daycare.c`, `data/specials.inc`, `data/maps/Route117_PokemonDayCare/map.json`, `scripts.pory`):**
  - Disabled `AlterEggSpeciesWithIncenseItem()` in `_GiveEggFromDaycare()` so **Marill/Azumarill** and **Wobbuffet** produce **Azurill** and **Wynaut** Eggs without needing Sea Incense or Lax Incense.
  - Added `PreviewBreedingPairEgg()` and `ConsumeBreedingPairForEgg()` specials so `Route117_PokemonDayCare_EventScript_CustomDaycareWoman` accepts any compatible Male + Female pair (same Egg Group) or any breedable Pokemon (M/F/Genderless) + **Ditto**, previews the exact resulting Egg species before trading, gives friendly 1-sentence rejection hints, and blocks trading away marked (`MON_DATA_MARKINGS != 0`) or item-holding (`MON_DATA_HELD_ITEM != ITEM_NONE`) Pokemon while preserving at least 1 healthy party member.

### 13. Daycare Part 2: 4-Slot Background Egg Incubator (`Route117_PokemonDayCare`)
- **Save Storage & Sector Headroom (`include/global.h` & `include/config/save.h`):** Added `struct BoxPokemon incubatorEggs[4]` to `struct SaveBlock1` and enabled `FREE_MYSTERY_EVENT_BUFFERS = TRUE` in `include/config/save.h` (freeing 1,104 bytes of unused `ramScript` buffer so `SaveBlock1` stays well within its 4 Flash sectors).
- **Background Hatching (`src/daycare.c`):** Hooked into `TryToHatchEgg()` every 256 overworld steps to decrement stored Eggs' `MON_DATA_FRIENDSHIP` (remaining hatch cycles) down to `1` while the player explores the Safari Zone with full party space, so withdrawn Eggs hatch on the next step cycle and trigger full evolutionary line Pokedex registration.
- **Specials & Crate Menu (`src/daycare.c`, `data/specials.inc`, `Route117_PokemonDayCare/map.json`, `scripts.pory`):** Wired crate `(5, 2)` (`Route117_PokemonDayCare_EventScript_EggIncubator`) with `GetIncubatorEggCount`, `BufferIncubatorEggSummaries`, `DepositPartyEggToIncubator`, and `WithdrawIncubatorEggToParty` via `dynmultichoice`.

---

## Inventory of Modified & Added Files

### C Source & Header Files
- `src/new_game.c` *(Modified — intro truck skip)*
- `src/overworld.c` *(Modified — direct warp into Birch's Lab)*
- `src/pokedex.c` *(Modified — catch-only dex registration, full evolutionary branch unlock, milestone grant checks, Safari Museum 17-Type Wing & 5 Fossil Egg quest backend + PC Marking/Held-Item/Box 14 protection)*
- `include/pokedex.h` *(Modified — milestone grant & Safari Museum helper declarations)*
- `include/constants/vars.h` *(Modified — allocated `VAR_POKEDEX_MILESTONE_TIER`, `VAR_PENDING_GRANT_YEN_LO`, `VAR_PENDING_GRANT_YEN_HI`, `VAR_CATCHING_CHARM_TIER`, `VAR_MUSEUM_TYPES_LO`, `VAR_MUSEUM_TYPES_HI`, `VAR_MUSEUM_FOSSIL_PROGRESS_LO`, `VAR_MUSEUM_FOSSIL_PROGRESS_HI`, `VAR_MUSEUM_FOSSIL_EGGS_CLAIMED`)*
- `include/global.h` *(Modified — added `struct BoxPokemon incubatorEggs[4]` to `struct SaveBlock1`)*
- `include/config/save.h` *(Modified — enabled `FREE_MYSTERY_EVENT_BUFFERS` to free 1,104 bytes in `SaveBlock1`)*
- `src/field_control_avatar.c` *(Modified — overworld PokeNav grant notification trigger)*
- `src/safari_zone.c` *(Modified — paused Safari Zone step drain inside `SlateportCity_OceanicMuseum_1F` and `2F`)*
- `src/battle_script_commands.c` *(Modified — applied 3-tier `ITEM_CATCHING_CHARM` catch rate multipliers in `ComputeCaptureOdds()`)*
- `src/daycare.c` *(Modified — removed Incense requirement for Azurill/Wynaut, added `PreviewBreedingPairEgg()` & `ConsumeBreedingPairForEgg()`, and implemented 4-slot background Egg Incubator specials & step ticking)*

### Data & Global Script Files
- `src/data/region_map/region_map_sections.json` *(Modified — split Safari Zone into 6 `MAPSEC` entries on a 3x2 grid)*
- `data/region_map/region_map_layout.h` *(Modified — updated region map layout grid for Safari Zone sectors)*
- `data/scripts/pokedex_milestones.inc` *(Added — Prof. Birch PokeNav grant notification script)*
- `data/event_scripts.s` *(Modified — included `data/scripts/pokedex_milestones.inc`)*
- `data/specials.inc` *(Modified — registered `Museum_*`, `PreviewBreedingPairEgg`, `ConsumeBreedingPairForEgg`, and `Incubator*` specials)*
- `src/data/wild_encounters.json` *(Modified — configured custom Gen 1-3 wild encounter slots across all 6 Safari Zone areas, including Area 1, 4, and 6 pond water & fishing encounters)*

### Tools & GitHub Actions Workflows
- `tools/patch_safari_ponds.py` *(Added — ASCII auto-tiler for Safari Zone `map.bin` ponds, tree clearings, and tall grass patches; currently patches Area 1 `SafariZone_South`)*
- `tools/patch_littleroot.py` *(Added — patches relocated Daycare building and Town/Daycare signs into `data/layouts/LittlerootTown/map.bin`)*
- `tools/render_safari_preview.py` *(Added — renders coordinate-gridded `640x640` map PNGs and hex-labeled metatile reference sheet)*
- `.github/workflows/safari_ponds_ci.yml` *(Added — ROM build workflow running `tools/patch_safari_ponds.py` before `make`)*
- `.github/workflows/preview_maps.yml` *(Added — fast ~15s PNG map & tileset preview generator workflow)*

### Map JSON & Script Files
- `data/maps/LittlerootTown/map.json` *(Modified — relocated Daycare warp/NPC and aligned TownSign `(9, 3)` & DaycareSign `(12, 15)` `bg_events`)*
- `data/maps/LittlerootTown/scripts.pory` *(Modified — added `LittlerootTown_EventScript_DaycareSign` & `LittlerootTown_EventScript_DaycareMan`)*
- `data/maps/LittlerootTown/og_scripts.inc` *(Modified — restored `LittlerootTown_EventScript_TownSign`)*
- `data/maps/LittlerootTown_ProfessorBirchsLab/scripts.pory` *(Added/Modified — starter selection, National Dex/badges/HMs/bikes/rods/Town Map starter kit without Pokeblock Case)*
- `data/maps/LittlerootTown_ProfessorBirchsLab/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/Route117_PokemonDayCare/map.json` *(Modified — pointed `LOCALID_DAYCARE_LADY` to `Route117_PokemonDayCare_EventScript_CustomDaycareWoman` and wired crate `(5, 2)` to `Route117_PokemonDayCare_EventScript_EggIncubator`)*
- `data/maps/Route117_PokemonDayCare/scripts.pory` *(Added/Modified — universal breeding pair exchange with live Egg preview & rejection hints, plus 4-slot Egg Incubator script on crate `(5, 2)`)*
- `data/maps/Route117_PokemonDayCare/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/Route121_SafariZoneEntrance/map.json` *(Modified — placed `MartClerk` NPC at `(17, 8)`)*
- `data/maps/Route121_SafariZoneEntrance/scripts.pory` *(Added/Modified — free & Pokeblock-free Safari Zone entry, PC access, 3-tier Catching Charm upgrade, and streamlined supply mart)*
- `data/maps/Route121_SafariZoneEntrance/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_South/map.json` *(Modified — added directional sign `bg_event`, 4 breakable rock `object_events`, Museum Curator NPC at `(26, 24)`, and return warp at `(26, 25)`)*
- `data/maps/SafariZone_South/scripts.pory` *(Added — South area directional sign script & Museum Curator warp script)*
- `data/maps/SafariZone_South/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Southeast/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_SOUTHEAST` + directional sign `bg_event` + 4 breakable rock `object_events`)*
- `data/maps/SafariZone_Southeast/scripts.pory` *(Added — Southeast area directional sign script)*
- `data/maps/SafariZone_Southeast/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Southwest/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_SOUTHWEST` + directional sign `bg_event` + 4 breakable rock `object_events`)*
- `data/maps/SafariZone_Southwest/scripts.pory` *(Added — Southwest area directional sign script)*
- `data/maps/SafariZone_Southwest/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_North/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_NORTH` + directional sign `bg_event`)*
- `data/maps/SafariZone_North/scripts.pory` *(Added — North area directional sign script)*
- `data/maps/SafariZone_North/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Northeast/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_NORTHEAST` + directional sign `bg_event`)*
- `data/maps/SafariZone_Northeast/scripts.pory` *(Added — Northeast area directional sign script)*
- `data/maps/SafariZone_Northeast/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SafariZone_Northwest/map.json` *(Modified — set `MAPSEC_SAFARI_ZONE_NORTHWEST` + directional sign `bg_event` + 4 breakable rock `object_events`)*
- `data/maps/SafariZone_Northwest/scripts.pory` *(Added — Northwest area directional sign script)*
- `data/maps/SafariZone_Northwest/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SlateportCity_OceanicMuseum_1F/map.json` *(Modified — enabled `allow_running: true`, removed 50 Yen entrance fee `coord_events`, and retargeted south exit warps back to `MAP_SAFARI_ZONE_SOUTH`)*
- `data/maps/SlateportCity_OceanicMuseum_1F/scripts.pory` *(Added — 17-Type Wing Gallery donation & MysticTicket / Old Sea Map reward script)*
- `data/maps/SlateportCity_OceanicMuseum_1F/og_scripts.inc` *(Renamed from `scripts.inc`)*
- `data/maps/SlateportCity_OceanicMuseum_2F/map.json` *(Modified — enabled `allow_running: true`)*
- `data/maps/SlateportCity_OceanicMuseum_2F/scripts.pory` *(Added — Paleontology Wing Relicanth unlock & 5 Fossil Egg quest script)*
- `data/maps/SlateportCity_OceanicMuseum_2F/og_scripts.inc` *(Renamed from `scripts.inc`)*

---

## Roadmap & Milestones

### Map & Encounter Follow-Up [COMPLETED]
- **Area 1 (`MAP_SAFARI_ZONE_SOUTH`) Water & Fishing Encounters:** Added `water_mons` (`5` slots) and `fishing_mons` (`10` slots) in `src/data/wild_encounters.json` for the new Area 1 pond.
- **Area 4 (`SafariZone_North`) & Area 6 (`SafariZone_Northeast`) Ponds & Encounters:** Verified vanilla ponds in `preview_SafariZone_North.png` (`x: 16..20, y: 34..38`) and `preview_SafariZone_Northeast.png` (`x: 5..9, y: 27..30`) and verified their `water_mons` (`5` slots) and `fishing_mons` (`10` slots) in `src/data/wild_encounters.json`.

### Step #4 [COMPLETED]: Safari Zone Vendor NPC, Evolution Candies & Catching Charm
- **Status:** Completed and implemented across `include/constants/vars.h`, `src/battle_script_commands.c`, `data/maps/Route121_SafariZoneEntrance/map.json`, and `data/maps/Route121_SafariZoneEntrance/scripts.pory`.
- **Location:** Place a Pokemart clerk NPC inside `Route121_SafariZoneEntrance` (`OBJ_EVENT_GFX_TEALA` at `(17, 8)`, displays standard Yen money box UI cleanly without conflicting with the in-zone Safari HUD).
- **Streamlined Shop Inventory (No Pokeblocks/Blender Needed):**
  - **Repels:** `Repel`, `Super Repel`, `Max Repel` (for filtering encounters by level).
  - **Leveling Candies:** `Rare Candy`, `Exp. Candy S`, `Exp. Candy M`, `Exp. Candy L` (for quick Living Dex evolutions).
  - **Evolution Stones:** `Fire Stone`, `Water Stone`, `Thunder Stone`, `Leaf Stone`, `Moon Stone`, `Sun Stone`.
  - **Held & Special Evolution Items:** `King's Rock`, `Metal Coat`, `Dragon Scale`, `Upgrade`, `Deep Sea Tooth`, `Deep Sea Scale`, `Prism Scale` (for Feebas -> Milotic without Beauty stats), and `ITEM_LINKING_CORD` (for trade evolutions).
- **Locked-In Catch-Rate Upgrade (Option B — Expanded to 3 Tiers):** Sold **`ITEM_CATCHING_CHARM`** as a 3-tier upgradeable key item tracked via `VAR_CATCHING_CHARM_TIER` (`0x40FA`) and hooked into `ComputeCaptureOdds()` in `src/battle_script_commands.c`:
  - **Tier 1 (`10,000 Yen`):** Grants `ITEM_CATCHING_CHARM` -> `1.35x` catch odds.
  - **Tier 2 (`25,000 Yen`):** Upgrades to Lv. 2 -> `1.70x` catch odds.
  - **Tier 3 (`50,000 Yen`):** Maxes out at Lv. 3 -> `2.10x` catch odds.

### Part 2 [COMPLETED]: Safari Museum (17-Type Wings & 5 Fossil Egg Quests)
- **Status:** Completed and implemented across `include/constants/vars.h`, `include/pokedex.h`, `src/pokedex.c`, `data/specials.inc`, `data/maps/SafariZone_South/scripts.pory`, and `data/maps/SlateportCity_OceanicMuseum_1F` & `2F`.
- **Features:** Supports PC Box (`chooseboxmon`) and Party (`ChoosePartyMon`) donations, 17-Type Wing cash prizes (`5,000 Yen` per new type) + `ITEM_MYSTIC_TICKET` (10/17) + `ITEM_OLD_SEA_MAP` (17/17 + 250 Dex), `Relicanth` Paleontology Wing unlock, all 5 Fossil Egg quests (`Omanyte`, `Kabuto`, `Lileep`, `Anorith`, `Aerodactyl`), and PC Marking / Held-Item / Box 14 donation protection.

### Daycare Part 2 [IN PROGRESS — Incubator Completed]: 4-Slot Egg Incubator & Optional Plush Toy Donation Box (`Route117_PokemonDayCare`)
- **Left Crate (`x: 5, y: 2` `bg_event`, `elevation: 3`, `BG_EVENT_PLAYER_FACING_ANY` — COMPLETED):** **4-Slot Multi-Egg Incubator** (`Route117_PokemonDayCare_EventScript_EggIncubator`).
  - Stores up to 4 Eggs in `gSaveBlock1Ptr->incubatorEggs[4]` and decrements remaining hatch cycles down to `1` every 256 overworld steps inside `TryToHatchEgg()`.
- **Right Crate (`x: 6, y: 2` `bg_event`, `elevation: 3`, `BG_EVENT_PLAYER_FACING_ANY` — Optional Follow-Up):** **Plush Toy Donation Box** (`Route117_PokemonDayCare_EventScript_ToyDonationBox`).
  - Accepts duplicate Secret Base Plush Dolls won from the Rest House Slot Machine (`checkdecoration` / `removedecoration`) so the Doll bag never fills up, displaying a heartwarming charity message about gifting plushies to visiting children and young Pokemon.

### Step #5 (Up Next): Pokeblock Feeder Lure Stations, Anti-Tedium Hunting Tools, Research Bounties & Event Island Pilot
1. **Repurposed Pokeblock Feeder Lure / Bait Stations (250-Step Safari Zone Buffs):**
   - Since physical Pokeblock Feeder objects already exist across all 6 Safari Zone areas (and Pokeblocks were removed to keep gameplay streamlined), repurpose them into Yen-operated **Lure / Bait Stations** lasting **250 Safari steps** (or until leaving the Safari Zone, tracked via `SafariZoneTakeStep()`):
     - **Always Visible — Shiny Lure (`5,000 Yen`):** Boosts Shiny odds (e.g., `+4` to `+8` extra shiny personality rerolls in wild encounter generation) for 250 steps, providing a rewarding cosmetic money sink without breaking progression rarity.
     - **Hidden Until Late-Game Pokedex Milestone (e.g., `220+` or `250+` Caught / `VAR_POKEDEX_MILESTONE_TIER >= 8`) — Rare Scent / Rare Bait (`15,000 Yen`):** Kept completely hidden in the feeder menu until the player reaches the late-game Pokedex milestone so early-game rare encounters remain genuinely rare; once unlocked, shifts wild encounter slot weights toward rare slots (`slots 8-11` in Land, `3-4` in Water/Rock Smash) so 1%-5% holdouts (starters, Relicanth, roaming Legendaries) appear ~3x-4x more often during endgame cleanup.
     - **Hidden Until Same Pokedex Milestone — Deluxe Lure (`18,000 Yen`):** Combines **both** Shiny Lure + Rare Scent for 250 steps.
2. **Additional Anti-Tedium Hunting Improvements:**
   - **DexNav / Habitat Radar:** Enable `pokeemerald-expansion`'s built-in DexNav (or a Rest House Habitat Radar) so players can actively scan for registered species or spot shaking grass patches with boosted Shiny/Egg Move odds instead of relying solely on blind grass-running.
   - **Repel + Level Curve Synergy Tips:** Add a Rest House tip board highlighting that **Max Repel + a Lv. 30+ lead Pokemon** filters out common `Lv. 10-25` encounters and isolates rare `Lv. 30-45` spawns.
3. **In-Zone Pokemon Request NPCs (Research Bounties):**
   - Place Researcher NPCs across the Safari Zone Rest Houses / areas who pay cash bounties for catching requested species (scanning both the active party and all 14 PC Boxes automatically).
4. **Self-Service Yen -> Plush Slot Machine:**
   - Add a Slot Machine in a Rest House (`checkmoney` / `removemoney` -> temporary Coins -> `PlaySlotMachine` -> auto-dispenses `DECOR_*_DOLL` plushies on payout, paired with the optional Daycare Toy Donation Box).
5. **Event Island Pilot NPC:**
   - Add a Safari Zone Pilot NPC who checks `ITEM_MYSTIC_TICKET` / `ITEM_OLD_SEA_MAP` and warps the player to Navel Rock (`Lugia` / `Ho-Oh`) and Faraway Island (`Mew`).

### Step #6: In-Zone NPC Trades (`src/data/ingame_trades.h` + `scripts.pory`)
- Add NPC collectors in the Rest Houses / Safari Zone to provide:
  - **Exclusive Box-Art & Mythical Legendaries:** `Mewtwo`, `Celebi`, `Kyogre`, `Groudon`, `Rayquaza`, `Jirachi`, `Deoxys` (plus `Mew`, `Lugia`, `Ho-Oh` if not caught via Event Islands).
  - **Special Exclusive Species (3):** `Porygon`, `Ditto`, `Smeargle`.
  - **Remaining Standard Gen 1-3 Families (~40 lines)** not covered in `wild_encounters.json`.
  - **Locked-In Backup Trades:** All **9 Starters** (`Bulbasaur`, `Charmander`, `Squirtle`, `Chikorita`, `Cyndaquil`, `Totodile`, `Treecko`, `Torchic`, `Mudkip`) and all **22 non-fossil, non-Regi Rock Smash species** (`Diglett`, `Sandshrew`, `Cubone`, `Onix`, `Shuckle`, `Geodude`, `Nosepass`, `Corsola`, `Pineco`, `Seedot`, `Ledyba`, `Spinarak`, `Pinsir`, `Unown`, `Baltoy`, `Lunatone`, `Solrock`, `Aron`, `Rhyhorn`, `Swinub`, `Snorunt`, `Swablu`) so players can obtain them either via wild encounters or Rest House trades.
