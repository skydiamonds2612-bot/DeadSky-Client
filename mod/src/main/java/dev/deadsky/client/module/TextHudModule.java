package dev.deadsky.client.module;

import dev.deadsky.client.module.impl.HudBackgroundModule;
import dev.deadsky.client.module.impl.RainbowHudTextModule;
import dev.deadsky.client.util.Rainbow;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;

import java.util.ArrayList;
import java.util.List;

/** HUD-Element aus Textzeilen (FPS, Koordinaten, CPS, Ping). */
public abstract class TextHudModule extends Module {
    private final int defY;

    protected TextHudModule(String name, String description, boolean defaultEnabled, int defY) {
        super(name, description, defaultEnabled);
        this.defY = defY;
    }

    /** Fuellt die Zeilen; preview = true, wenn kein Spiel laeuft (HUD-Editor im Hauptmenue). */
    protected abstract void lines(MinecraftClient mc, List<String> out, boolean preview);

    private List<String> collect(MinecraftClient mc) {
        List<String> out = new ArrayList<>();
        lines(mc, out, mc.player == null);
        return out;
    }

    @Override
    public boolean isHud() {
        return true;
    }

    @Override
    public int hudWidth(MinecraftClient mc) {
        int w = 40;
        for (String l : collect(mc)) {
            w = Math.max(w, mc.textRenderer.getWidth(l));
        }
        return w;
    }

    @Override
    public int hudHeight(MinecraftClient mc) {
        return Math.max(10, collect(mc).size() * 10);
    }

    @Override
    public void renderHud(DrawContext context, MinecraftClient mc, int x, int y) {
        List<String> lines = collect(mc);
        if (HudBackgroundModule.active) {
            context.fill(x - 2, y - 2, x + hudWidth(mc) + 2, y + hudHeight(mc) + 1, 0x66000000);
        }
        int yy = y;
        int n = 0;
        for (String line : lines) {
            int color = RainbowHudTextModule.active ? Rainbow.argb(n * 0.08f) : 0xFFFFFFFF;
            context.drawTextWithShadow(mc.textRenderer, line, x, yy, color);
            yy += 10;
            n++;
        }
    }

    @Override
    protected int defaultY(int sw, int sh) {
        return defY;
    }
}
