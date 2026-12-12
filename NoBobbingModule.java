package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;

public class NoBobbingModule extends Module {
    private boolean changed;
    private boolean old = true;

    public NoBobbingModule() {
        super("Kein View-Bobbing", "Die Kamera wackelt beim Laufen nicht mehr.", false);
    }

    @Override
    protected void onEnable() {
        var option = MinecraftClient.getInstance().options.getBobView();
        if (!changed) {
            old = option.getValue();
            changed = true;
        }
        option.setValue(false);
    }

    @Override
    protected void onDisable() {
        if (changed) {
            changed = false;
            MinecraftClient.getInstance().options.getBobView().setValue(old);
        }
    }
}
