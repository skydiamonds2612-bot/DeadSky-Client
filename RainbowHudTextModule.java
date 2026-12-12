package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;

public class RainbowHudTextModule extends Module {
    public static boolean active;

    public RainbowHudTextModule() {
        super("Rainbow HUD-Text", "HUD-Texte (FPS, Koordinaten ...) in Regenbogenfarben.", false);
    }

    @Override
    protected void onEnable() {
        active = true;
    }

    @Override
    protected void onDisable() {
        active = false;
    }
}
