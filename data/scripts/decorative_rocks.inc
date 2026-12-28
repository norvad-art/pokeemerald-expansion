SafariZone_EventScript_DecorativeRockSmash::
	lockall
	msgbox SafariZone_Text_DecorativeRockPrompt, MSGBOX_YESNO
	goto_if_ne VAR_RESULT, YES, SafariZone_EventScript_DecorativeRockCancel
	closemessage
	playse SE_M_ROCK_THROW
	waitse
	special RockSmashWildEncounter
	releaseall
	end

SafariZone_EventScript_DecorativeRockCancel::
	closemessage
	releaseall
	end

SafariZone_Text_DecorativeRockPrompt:
	.string "This rock looks breakable.\n"
	.string "Would you like to smash it?$"
