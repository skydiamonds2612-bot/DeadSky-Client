package dev.deadsky.client.module.impl;

import dev.deadsky.client.mixin.ClientPlayerInteractionManagerAccessor;
import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;

/** Entfernt im Kreativmodus die Wartezeit zwischen zwei abgebauten Bloecken. Nur im Kreativmodus aktiv. */
public class FastBreakModule extends Module {
    public FastBreakModule() {
        super("Fast Break (Kreativ)", "Bloecke im Kreativmodus ohne Wartezeit abbauen. Nur im Kreativmodus.", false);
    }

    @Override
    public void tick(MinecraftClient mc) {
        if (mc.player == null || mc.interactionManager == null) {
            return;
        }
        if (mc.interactionManager.getCurrentGameMode().isCreative()
                && (Object) mc.interactionManager instanceof ClientPlayerInteractionManagerAccessor accessor) {
            accessor.deadsky$setBlockBreakingCooldown(0);
        }
    }
}
