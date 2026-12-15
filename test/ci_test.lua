local frame = 0

callbacks:add("frame", function()
    frame = frame + 1

    if frame == 150 then
        emu:addKey(C.GBA_KEY.START)
    elseif frame == 160 then
        emu:clearKey(C.GBA_KEY.START)
    elseif frame == 220 then
        emu:addKey(C.GBA_KEY.A)
    elseif frame == 230 then
        emu:clearKey(C.GBA_KEY.A)
    end

    if frame >= 360 then
        console:log("Safari ROM booted cleanly!")
        os.exit(0)
    end
end)
