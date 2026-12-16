EventScript_BirchPokedexMilestoneGrant::
	lock
	callnative ClaimPendingPokedexGrant
	playse SE_DING_DONG
	waitse
	msgbox Text_BirchPokedexMilestoneGrant, MSGBOX_DEFAULT
	closemessage
	release
	end

Text_BirchPokedexMilestoneGrant::
	.string "POKéNAV - PROF. BIRCH:\n"
	.string "Great work, {PLAYER}! You've registered\l"
	.string "{STR_VAR_1} species in the PokéDEX!\p"
	.string "A research grant of ¥{STR_VAR_2} has\n"
	.string "been transferred to your account!$"
