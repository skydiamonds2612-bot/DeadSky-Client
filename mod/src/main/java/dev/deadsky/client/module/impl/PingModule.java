package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.network.PlayerListEntry;

import java.util.List;

public class PingModule extends Module {
    public PingModule() {
        super("Ping", "Zeigt die Latenz zum Server (nur im Mehrspieler).", false);
    }

    @Override
    public void info(MinecraftClient mc, List<String> lines) {
        if (mc.player == null || mc.getNetworkHandler() == null) {
            return;
        }
        PlayerListEntry entry = mc.getNetworkHandler().getPlayerListEntry(mc.player.getUuid());
        if (entry != null) {
            lines.add("Ping: " + entry.getLatency() + " ms");
        }
    }
}
