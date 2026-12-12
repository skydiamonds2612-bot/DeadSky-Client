package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.font.TextRenderer;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.option.GameOptions;

public class KeystrokesModule extends Module {
    private static final int SIZE = 20;
    private static final int GAP = 2;
    private static final int STEP = SIZE + GAP;

    public KeystrokesModule() {
        super("Tasten-Anzeige", "Zeigt WASD, Maustasten und Leertaste.", true);
    }

    @Override
    public boolean isHud() {
        return true;
    }

    @Override
    public int hudWidth(MinecraftClient mc) {
        return 3 * SIZE + 2 * GAP;
    }

    @Override
    public int hudHeight(MinecraftClient mc) {
        return 3 * STEP + 14;
    }

    @Override
    protected int defaultY(int sw, int sh) {
        return sh / 2 - 30;
    }

    @Override
    public void renderHud(DrawContext context, MinecraftClient mc, int x, int y) {
        GameOptions o = mc.options;
        TextRenderer font = mc.textRenderer;
        boolean live = mc.player != null;
        box(context, font, "W", x + STEP, y, SIZE, SIZE, live && o.forwardKey.isPressed());
        box(context, font, "A", x, y + STEP, SIZE, SIZE, live && o.leftKey.isPressed());
        box(context, font, "S", x + STEP, y + STEP, SIZE, SIZE, live && o.backKey.isPressed());
        box(context, font, "D", x + 2 * STEP, y + STEP, SIZE, SIZE, live && o.rightKey.isPressed());
        int half = (3 * SIZE + 2 * GAP - GAP) / 2;
        box(context, font, "LMB", x, y + 2 * STEP, half, SIZE, live && o.attackKey.isPressed());
        box(context, font, "RMB", x + half + GAP, y + 2 * STEP, half, SIZE, live && o.useKey.isPressed());
        box(context, font, "SPACE", x, y + 3 * STEP, 3 * SIZE + 2 * GAP, 14, live && o.jumpKey.isPressed());
    }

    private static void box(DrawContext context, TextRenderer font, String label,
                            int x, int y, int w, int h, boolean pressed) {
        context.fill(x, y, x + w, y + h, pressed ? 0xAAFFFFFF : 0x66000000);
        int textWidth = font.getWidth(label);
        context.drawTextWithShadow(font, label, x + (w - textWidth) / 2, y + (h - 8) / 2,
                pressed ? 0xFF000000 : 0xFFFFFFFF);
    }
}
