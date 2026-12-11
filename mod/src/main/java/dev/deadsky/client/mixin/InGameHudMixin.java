package dev.deadsky.client.mixin;

import com.mojang.blaze3d.systems.RenderSystem;
import dev.deadsky.client.module.impl.RainbowGuiModule;
import dev.deadsky.client.util.Rainbow;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.hud.InGameHud;
import net.minecraft.client.render.RenderTickCounter;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(InGameHud.class)
public class InGameHudMixin {
    @Inject(method = "render", at = @At("HEAD"), require = 0)
    private void deadsky$tint(DrawContext context, RenderTickCounter tickCounter, CallbackInfo ci) {
        if (RainbowGuiModule.active) {
            float[] c = Rainbow.floats(0f);
            RenderSystem.setShaderColor(c[0], c[1], c[2], 1.0f);
        }
    }

    @Inject(method = "render", at = @At("RETURN"), require = 0)
    private void deadsky$untint(DrawContext context, RenderTickCounter tickCounter, CallbackInfo ci) {
        if (RainbowGuiModule.active) {
            RenderSystem.setShaderColor(1f, 1f, 1f, 1f);
        }
    }
}
