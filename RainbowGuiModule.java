package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;

public class RainbowGuiModule extends Module {
    public static boolean active;

    public RainbowGuiModule() {
        super("Rainbow GUI", "Hotbar, Herzen und Fadenkreuz schimmern in Regenbogenfarben.", true);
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
