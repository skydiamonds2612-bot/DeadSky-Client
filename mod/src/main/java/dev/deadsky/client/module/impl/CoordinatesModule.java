package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;

import java.util.List;
import java.util.Locale;

public class CoordinatesModule extends Module {
    public CoordinatesModule() {
        super("Koordinaten", "Zeigt Position und Blickrichtung.", true);
    }

    @Override
    public void info(MinecraftClient mc, List<String> lines) {
        if (mc.player == null) {
            return;
        }
        lines.add(String.format(Locale.ROOT, "XYZ: %d / %d / %d",
                mc.player.getBlockX(), mc.player.getBlockY(), mc.player.getBlockZ()));
        String facing = mc.player.getHorizontalFacing().asString();
        lines.add("Blick: " + facing.substring(0, 1).toUpperCase(Locale.ROOT) + facing.substring(1));
    }
}
