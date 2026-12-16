# Safari Pokepedia - Project Documentation & Roadmap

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
- Grants Pokeblock Case, Mach Bike, Acro Bike, Old/Good/Super Rods, HM03 Surf, HM06 Rock Smash, 10 Poke Balls, and 3,000 Yen.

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

---

## Remaining Roadmap

### Step #3 (Up Next): In-Bag `ITEM_TOWN_MAP` + 6-Area Safari Zone Region Map & Wooden Signs
- Add `ITEM_TOWN_MAP` to the starter kit in Birch's Lab.
- Place informational wooden map signs inside the Safari Zone areas.
- Split the 6 Safari Zone maps into individual `MAPSEC` coordinates on a custom Safari Zone Region Map so players can view area layouts and Pokedex habitats clearly.

### Step #4: Safari Zone Vendor NPC & Fun Evolution Candies
- Place a Pokemart clerk NPC inside the Safari Zone entrance or Rest House selling Repels, Berries, Rare Candies, Exp. Candies, Evolution Stones, and Linking Cords (plus optional Safari Ball refills or step upgrades).

### Step #5: In-Zone Pokemon Request NPCs (Research Bounties)
- Place Researcher NPCs inside the Safari Zone Rest Houses who pay cash bounties for catching requested species (scanning both the active party and PC Boxes automatically).

### Step #6: In-Zone NPC Trades (`src/data/ingame_trades.h` + `scripts.pory`)
- Add NPC collectors in the Rest Houses who trade rare or starter/version-exclusive Pokemon with the player to help fill Pokedex entries.

### Step #7: Gen 1-3 Wild Encounter Tables (`src/data/wild_encounters.json`)
- Populate all 192 encounter slots across the 6 Safari Zone areas (12 Grass + 5 Surf + 10 Fishing + 5 Rock Smash per area = 32 slots x 6 areas) so all ~190 Gen 1-3 evolutionary families (386 total species, including unchosen starters) are discoverable and catchable.
