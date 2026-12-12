package dev.deadsky.client.mixin;

import dev.deadsky.client.util.Rainbow;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.SplashOverlay;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Eigener DeadSky-Ladebildschirm mit Balken (ueber dem normalen Mojang-Ladebildschirm). */
@Mixin(SplashOverlay.class)
public class SplashOverlayMixin {
    private long deadskyStart = 0L;

    @Inject(method = "render", at = @At("TAIL"))
    private void deadsky$render(DrawContext ctx, int mouseX, int mouseY, float delta, CallbackInfo ci) {
        MinecraftClient mc = MinecraftClient.getInstance();
        if (deadskyStart == 0L) {
            deadskyStart = System.currentTimeMillis();
        }
        int w = ctx.getScaledWindowWidth(), h = ctx.getScaledWindowHeight();
        long t = System.currentTimeMillis() - deadskyStart;
        // Die Fortschrittsanzeige kommt aus der Zeit (sanft), damit es ohne Zugriff auf interne Felder funktioniert.
        float p = Math.min(0.95f, 1f - (float) Math.exp(-t / 2500.0));
        ctx.fill(0, 0, w, h, 0xFF0B0820);
        var m = ctx.getMatrices();
        m.push();
        m.translate(w / 2f, h / 2f - 30f, 0f);
        m.scale(3f, 3f, 1f);
        ctx.drawCenteredTextWithShadow(mc.textRenderer, "DeadSky Client", 0, 0, 0xFF000000 | Rainbow.rgb(0f));
        m.pop();
        ctx.drawCenteredTextWithShadow(mc.textRenderer, "Wird geladen ...", w / 2, h / 2 + 4, 0xFF8A86B0);
        int bw = Math.min(260, w - 40), bx = (w - bw) / 2, by = h / 2 + 24;
        ctx.fill(bx - 1, by - 1, bx + bw + 1, by + 9, 0xFF3A3560);
        ctx.fill(bx, by, bx + bw, by + 8, 0xFF181332);
        int fw = (int) (bw * p);
        for (int i = 0; i < fw; i++) {
            ctx.fill(bx + i, by, bx + i + 1, by + 8, 0xFF000000 | Rainbow.hsv(i / (float) bw * 0.6f));
        }
    }
}
