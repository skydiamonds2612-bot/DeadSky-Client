package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;

public class RainbowNamesModule extends Module {
    public static boolean active;

    public RainbowNamesModule() {
        super("Rainbow Playernames", "Namen ueber Spielerkoepfen leuchten in Regenbogenfarben.", true);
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
