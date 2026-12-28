#!/usr/bin/env python3
from pathlib import Path


def patch_file(path_str: str, guard_token: str, replacements: list[tuple[str, str]]) -> None:
    path = Path(path_str)
    content = path.read_text(encoding="utf-8")

    if guard_token in content:
        print(f"[SKIP] {path_str} already patched.")
        return

    for idx, (old, new) in enumerate(replacements, start=1):
        count = content.count(old)
        if count != 1:
            raise RuntimeError(
                f"[ERROR] {path_str} anchor #{idx} matched {count} times (expected 1):\n{old}"
            )
        content = content.replace(old, new, 1)

    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(content)
    print(f"[OK] Patched {path_str} ({len(replacements)} hunk(s)).")


def patch_safari_zone_h() -> None:
    old = """u32 GetSafariBallCount(void);
u32 GetSafariZoneBallMultiplier(void);
enum SafariActions GetSafariActions(void);
void DecrementSafariBalls(void);

#endif // GUARD_SAFARI_ZONE_H"""

    new = """u32 GetSafariBallCount(void);
u32 GetSafariZoneBallMultiplier(void);
enum SafariActions GetSafariActions(void);
void DecrementSafariBalls(void);

enum SafariLureType
{
    SAFARI_LURE_NONE = 0,
    SAFARI_LURE_SHINY = 1,
    SAFARI_LURE_RARE = 2,
    SAFARI_LURE_DELUXE = 3,
};

bool32 IsSafariShinyLureActive(void);
bool32 IsSafariRareLureActive(void);
bool32 UpdateSafariLureTimer(void);
void GetSafariLureStatus(void);
void ActivateOrExtendSafariLure(void);

#endif // GUARD_SAFARI_ZONE_H"""

    patch_file("include/safari_zone.h", "IsSafariShinyLureActive", [(old, new)])


def patch_safari_zone_c() -> None:
    hunk_includes = (
        '#include "constants/map_groups.h"\n',
        '#include "constants/characters.h"\n#include "constants/map_groups.h"\n#include "constants/maps.h"\n',
    )

    hunk_state = (
        """EWRAM_DATA static u16 sSafariZoneStepCounter = 0;""",
        """EWRAM_DATA static u16 sSafariZoneStepCounter = 0;

#define SAFARI_LURE_DURATION_FRAMES (5 * 60 * 60)   // 5:00 (18,000 frames at 60 FPS)
#define SAFARI_LURE_MAX_FRAMES      (15 * 60 * 60)  // 15:00 cap (54,000 frames)

EWRAM_DATA static u8 sSafariLureType = SAFARI_LURE_NONE;
EWRAM_DATA static u32 sSafariLureFrames = 0;""",
    )

    hunk_exit = (
        """void ExitSafariMode(void)
{
    TryPutSafariFanClubOnAir(sSafariZoneCaughtMons, sSafariZonePkblkUses);
    SetSafariExitWarp();
    ResetSafariZoneFlag();
}""",
        """void ExitSafariMode(void)
{
    TryPutSafariFanClubOnAir(sSafariZoneCaughtMons, sSafariZonePkblkUses);
    SetSafariExitWarp();
    ResetSafariZoneFlag();
    sSafariLureType = SAFARI_LURE_NONE;
    sSafariLureFrames = 0;
}""",
    )

    hunk_funcs = (
        """bool8 ScrCmd_getactivesafari(struct ScriptContext * ctx)
{
    gSpecialVar_Result = sActiveSafari;
    return FALSE;
}""",
        """bool8 ScrCmd_getactivesafari(struct ScriptContext * ctx)
{
    gSpecialVar_Result = sActiveSafari;
    return FALSE;
}

extern const u8 SafariZone_EventScript_LureExpired[];

bool32 IsSafariShinyLureActive(void)
{
    return GetSafariZoneFlag() && sSafariLureFrames > 0
        && (sSafariLureType == SAFARI_LURE_SHINY || sSafariLureType == SAFARI_LURE_DELUXE);
}

bool32 IsSafariRareLureActive(void)
{
    return GetSafariZoneFlag() && sSafariLureFrames > 0
        && (sSafariLureType == SAFARI_LURE_RARE || sSafariLureType == SAFARI_LURE_DELUXE);
}

bool32 UpdateSafariLureTimer(void)
{
    if (!GetSafariZoneFlag() || sSafariLureFrames == 0)
        return FALSE;

    // Pause timer inside Safari Zone Rest House or Slateport Oceanic Museum
    if ((gSaveBlock1Ptr->location.mapGroup == MAP_GROUP(MAP_SAFARI_ZONE_REST_HOUSE)
      && gSaveBlock1Ptr->location.mapNum == MAP_NUM(MAP_SAFARI_ZONE_REST_HOUSE))
     || (gSaveBlock1Ptr->location.mapGroup == MAP_GROUP(MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_1F)
      && (gSaveBlock1Ptr->location.mapNum == MAP_NUM(MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_1F)
       || gSaveBlock1Ptr->location.mapNum == MAP_NUM(MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_2F))))
    {
        return FALSE;
    }

    sSafariLureFrames--;
    if (sSafariLureFrames == 0)
    {
        sSafariLureType = SAFARI_LURE_NONE;
        ScriptContext_SetupScript(SafariZone_EventScript_LureExpired);
        return TRUE;
    }
    return FALSE;
}

static const u8 sText_LureNameShiny[]  = _("SHINY LURE");
static const u8 sText_LureNameRare[]   = _("RARE SCENT");
static const u8 sText_LureNameDeluxe[] = _("DELUXE LURE");

void GetSafariLureStatus(void)
{
    u32 totalSeconds, mins, secs;

    if (!GetSafariZoneFlag() || sSafariLureFrames == 0 || sSafariLureType == SAFARI_LURE_NONE)
    {
        gSpecialVar_Result = SAFARI_LURE_NONE;
        gSpecialVar_0x8005 = 0;
        return;
    }

    totalSeconds = (sSafariLureFrames + 59) / 60;
    mins = totalSeconds / 60;
    secs = totalSeconds % 60;

    gSpecialVar_Result = sSafariLureType;
    gSpecialVar_0x8005 = mins;

    switch (sSafariLureType)
    {
    case SAFARI_LURE_SHINY:
        StringCopy(gStringVar1, sText_LureNameShiny);
        break;
    case SAFARI_LURE_RARE:
        StringCopy(gStringVar1, sText_LureNameRare);
        break;
    default:
        StringCopy(gStringVar1, sText_LureNameDeluxe);
        break;
    }

    ConvertIntToDecimalStringN(gStringVar2, mins, STR_CONV_MODE_LEADING_ZEROS, 2);
    gStringVar2[2] = CHAR_COLON;
    ConvertIntToDecimalStringN(&gStringVar2[3], secs, STR_CONV_MODE_LEADING_ZEROS, 2);
}

void ActivateOrExtendSafariLure(void)
{
    u8 newType = gSpecialVar_0x8004;

    if (sSafariLureType == newType && sSafariLureFrames > 0)
    {
        sSafariLureFrames += SAFARI_LURE_DURATION_FRAMES;
        if (sSafariLureFrames > SAFARI_LURE_MAX_FRAMES)
            sSafariLureFrames = SAFARI_LURE_MAX_FRAMES;
    }
    else
    {
        sSafariLureType = newType;
        sSafariLureFrames = SAFARI_LURE_DURATION_FRAMES;
    }

    GetSafariLureStatus();
}""",
    )

    patch_file(
        "src/safari_zone.c",
        "IsSafariShinyLureActive",
        [hunk_includes, hunk_state, hunk_exit, hunk_funcs],
    )


def patch_field_control_avatar_c() -> None:
    old = """    if (GetPendingPokedexGrantYen() > 0)
    {
        ScriptContext_SetupScript(EventScript_BirchPokedexMilestoneGrant);
        return TRUE;
    }"""

    new = """    if (GetPendingPokedexGrantYen() > 0)
    {
        ScriptContext_SetupScript(EventScript_BirchPokedexMilestoneGrant);
        return TRUE;
    }

    if (UpdateSafariLureTimer() == TRUE)
        return TRUE;"""

    patch_file("src/field_control_avatar.c", "UpdateSafariLureTimer", [(old, new)])


def patch_pokemon_c() -> None:
    hunk_include = (
        '#include "pokemon.h"\n',
        '#include "pokemon.h"\n#include "safari_zone.h"\n',
    )

    hunk_odds = (
        """    if (LURE_STEP_COUNT != 0)
        totalRerolls += 1;""",
        """    if (LURE_STEP_COUNT != 0)
        totalRerolls += 1;

    if (IsSafariShinyLureActive())
        totalRerolls += 6;""",
    )

    patch_file("src/pokemon.c", "IsSafariShinyLureActive", [hunk_include, hunk_odds])


def patch_wild_encounter_c() -> None:
    hunk_land = (
        """    if (swap)
        wildMonIndex = 11 - wildMonIndex;

    return wildMonIndex;
}""",
        """    if (swap)
        wildMonIndex = 11 - wildMonIndex;

    if (IsSafariRareLureActive() && wildMonIndex < 8 && (Random() % 100) < 65)
        wildMonIndex = 8 + (Random() % 4);

    return wildMonIndex;
}""",
    )

    hunk_water = (
        """    if (swap)
        wildMonIndex = 4 - wildMonIndex;

    return wildMonIndex;
}

// Mostly equivalent to ChooseWildMonIndex_WaterRock""",
        """    if (swap)
        wildMonIndex = 4 - wildMonIndex;

    if (IsSafariRareLureActive() && wildMonIndex < 3 && (Random() % 100) < 65)
        wildMonIndex = 3 + (Random() % 2);

    return wildMonIndex;
}

// Mostly equivalent to ChooseWildMonIndex_WaterRock""",
    )

    hunk_rocks = (
        """    if (swap)
        wildMonIndex = 4 - wildMonIndex;

    return wildMonIndex;
}

// NUM_FISHING_MONS_ENCOUNTER_SLOTS""",
        """    if (swap)
        wildMonIndex = 4 - wildMonIndex;

    if (IsSafariRareLureActive() && wildMonIndex < 3 && (Random() % 100) < 65)
        wildMonIndex = 3 + (Random() % 2);

    return wildMonIndex;
}

// NUM_FISHING_MONS_ENCOUNTER_SLOTS""",
    )

    hunk_fishing = (
        """        if (swap)
            wildMonIndex = 14 - wildMonIndex;
        break;
    }
    return wildMonIndex;
}""",
        """        if (swap)
            wildMonIndex = 14 - wildMonIndex;
        break;
    }

    if (IsSafariRareLureActive() && (Random() % 100) < 65)
    {
        if (rod == GOOD_ROD)
            wildMonIndex = 4;
        else if (rod == SUPER_ROD)
            wildMonIndex = 8 + (Random() % 2);
    }

    return wildMonIndex;
}""",
    )

    patch_file(
        "src/wild_encounter.c",
        "IsSafariRareLureActive",
        [hunk_land, hunk_water, hunk_rocks, hunk_fishing],
    )


if __name__ == "__main__":
    patch_safari_zone_h()
    patch_safari_zone_c()
    patch_field_control_avatar_c()
    patch_pokemon_c()
    patch_wild_encounter_c()
    print("All Lure Station C patches applied successfully.")
