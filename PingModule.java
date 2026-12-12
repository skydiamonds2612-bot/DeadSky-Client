package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.TextHudModule;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.network.PlayerListEntry;

import java.util.List;

public class PingModule extends TextHudModule {
    public PingModule() {
        super("Ping", "Zeigt die Latenz zum Server (nur im Mehrspieler).", false, 52);
    }

    @Override
    protected void lines(MinecraftClient mc, List<String> out, boolean preview) {
        if (preview || mc.player == null) {
            out.add("Ping: 25 ms");
            return;
        }
        if (mc.getNetworkHandler() == null) {
            return;
        }
        PlayerListEntry entry = mc.getNetworkHandler().getPlayerListEntry(mc.player.getUuid());
        if (entry != null) {
            out.add("Ping: " + entry.getLatency() + " ms");
        }
    }
}
