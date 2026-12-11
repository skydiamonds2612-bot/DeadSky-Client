package dev.deadsky.client.util;

import net.minecraft.text.MutableText;
import net.minecraft.text.Style;
import net.minecraft.text.Text;
import net.minecraft.text.TextColor;

/** Regenbogenfarben ohne java.awt. */
public final class Rainbow {
    private Rainbow() {
    }

    /** RGB (ohne Alpha) fuer einen Farbton; offset verschiebt entlang des Regenbogens (0..1). */
    public static int rgb(float offset) {
        float t = (System.currentTimeMillis() % 4000L) / 4000.0f;
        return hsv(t + offset);
    }

    public static int hsv(float h) {
        h = h - (float) Math.floor(h);
        float s = 0.85f, v = 1.0f;
        float x = h * 6f;
        int i = (int) Math.floor(x);
        float f = x - i;
        float p = v * (1 - s), q = v * (1 - s * f), t = v * (1 - s * (1 - f));
        float r, g, b;
        switch (i % 6) {
            case 0 -> { r = v; g = t; b = p; }
            case 1 -> { r = q; g = v; b = p; }
            case 2 -> { r = p; g = v; b = t; }
            case 3 -> { r = p; g = q; b = v; }
            case 4 -> { r = t; g = p; b = v; }
            default -> { r = v; g = p; b = q; }
        }
        return ((int) (r * 255) << 16) | ((int) (g * 255) << 8) | (int) (b * 255);
    }

    public static int argb(float offset) {
        return 0xFF000000 | rgb(offset);
    }

    public static float[] floats(float offset) {
        int c = rgb(offset);
        return new float[]{((c >> 16) & 255) / 255f, ((c >> 8) & 255) / 255f, (c & 255) / 255f};
    }

    /** Text Buchstabe fuer Buchstabe in Regenbogenfarben. */
    public static MutableText text(String s) {
        MutableText out = Text.empty();
        int n = Math.max(1, s.length());
        int idx = 0;
        for (int i = 0; i < s.length(); ) {
            int cp = s.codePointAt(i);
            i += Character.charCount(cp);
            out.append(Text.literal(new String(Character.toChars(cp)))
                    .setStyle(Style.EMPTY.withColor(TextColor.fromRgb(rgb(idx / (float) n)))));
            idx++;
        }
        return out;
    }
}
