package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;

public class HudBackgroundModule extends Module {
    public static boolean active;

    public HudBackgroundModule() {
        super("HUD-Hintergrund", "Dunkler Hintergrund hinter den HUD-Texten.", false);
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
