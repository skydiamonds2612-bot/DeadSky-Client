package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import dev.deadsky.client.util.OutlineCompat;
import dev.deadsky.client.util.Rainbow;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents;

public class RainbowBlockOutlineModule extends Module {
    public static boolean active;
    private static boolean registered;

    public RainbowBlockOutlineModule() {
        super("Rainbow Block Outline", "Der Rahmen um den angeschauten Block wechselt die Farben.", true);
        if (!registered) {
            registered = true;
            WorldRenderEvents.BLOCK_OUTLINE.register((ctx, outline) -> {
                if (!active || ctx.consumers() == null) {
                    return true;
                }
                OutlineCompat.draw(ctx, outline, Rainbow.floats(0f));
                return false;
            });
        }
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
