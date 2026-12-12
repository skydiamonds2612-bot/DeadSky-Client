package dev.deadsky.client.module.impl;

import dev.deadsky.client.mixin.MinecraftClientAccessor;
import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;

/** Entfernt die Wartezeit zwischen dem Platzieren von Bloecken (haelt man die rechte Maustaste, wird jeden Tick gesetzt). */
public class FastPlaceModule extends Module {
    public FastPlaceModule() {
        super("Fast Place", "Bloecke ohne Wartezeit platzieren. Auf manchen Servern verboten.", false);
    }

    @Override
    public void tick(MinecraftClient mc) {
        if (mc.player != null && (Object) mc instanceof MinecraftClientAccessor accessor) {
            accessor.deadsky$setItemUseCooldown(0);
        }
    }
}
