package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import dev.deadsky.client.module.ModuleManager;
import net.minecraft.client.MinecraftClient;

import java.util.List;

public class FpsModule extends Module {
    public FpsModule() {
        super("FPS", "Zeigt die Bilder pro Sekunde oben links.", true);
    }

    @Override
    public void info(MinecraftClient mc, List<String> lines) {
        lines.add("FPS: " + ModuleManager.getFps());
    }
}
