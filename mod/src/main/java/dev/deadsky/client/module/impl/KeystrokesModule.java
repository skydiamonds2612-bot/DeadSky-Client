package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.font.TextRenderer;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.option.GameOptions;

public class KeystrokesModule extends Module {
    private static final int SIZE = 20;
    private static final int GAP = 2;

    public KeystrokesModule() {
        super("Tasten-Anzeige", "Zeigt WASD, Maustasten und Leertaste am linken Rand.", true);
    }

    @Override
    public void render(DrawContext context, MinecraftClient mc) {
        GameOptions o = mc.options;
        TextRenderer font = mc.textRenderer;
        int x = 4;
        int y = mc.getWindow().getScaledHeight() / 2 - 30;
        int step = SIZE + GAP;

        box(context, font, "W", x + step, y, SIZE, SIZE, o.forwardKey.isPressed());
        box(context, font, "A", x, y + step, SIZE, SIZE, o.leftKey.isPressed());
        box(context, font, "S", x + step, y + step, SIZE, SIZE, o.backKey.isPressed());
        box(context, font, "D", x + 2 * step, y + step, SIZE, SIZE, o.rightKey.isPressed());

        int half = (3 * SIZE + 2 * GAP - GAP) / 2;
        box(context, font, "LMB", x, y + 2 * step, half, SIZE, o.attackKey.isPressed());
        box(context, font, "RMB", x + half + GAP, y + 2 * step, half, SIZE, o.useKey.isPressed());
        box(context, font, "SPACE", x, y + 3 * step, 3 * SIZE + 2 * GAP, 14, o.jumpKey.isPressed());
    }

    private static void box(DrawContext context, TextRenderer font, String label,
                            int x, int y, int w, int h, boolean pressed) {
        context.fill(x, y, x + w, y + h, pressed ? 0xAAFFFFFF : 0x66000000);
        int textWidth = font.getWidth(label);
        context.drawTextWithShadow(font, label, x + (w - textWidth) / 2, y + (h - 8) / 2,
                pressed ? 0xFF000000 : 0xFFFFFFFF);
    }
}
