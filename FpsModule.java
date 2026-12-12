package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.ModuleManager;
import dev.deadsky.client.module.TextHudModule;
import net.minecraft.client.MinecraftClient;

import java.util.List;

public class FpsModule extends TextHudModule {
    public FpsModule() {
        super("FPS", "Zeigt die Bilder pro Sekunde.", true, 4);
    }

    @Override
    protected void lines(MinecraftClient mc, List<String> out, boolean preview) {
        out.add("FPS: " + (preview ? 144 : ModuleManager.getFps()));
    }
}
