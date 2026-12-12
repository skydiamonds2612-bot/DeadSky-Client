package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;

public class NoHurtCamModule extends Module {
    public static boolean active;

    public NoHurtCamModule() {
        super("Kein Schaden-Wackeln", "Die Kamera wackelt nicht mehr, wenn du Schaden nimmst.", false);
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
