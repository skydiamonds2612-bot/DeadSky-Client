package dev.deadsky.client.module;

import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;

import java.util.List;

/** Basis fuer alle Funktionen, die im DeadSky-Menue ein- und ausgeschaltet werden. */
public abstract class Module {
    public final String name;
    public final String description;
    public final boolean defaultEnabled;
    public String category = "HUD";
    private boolean enabled;

    protected Module(String name, String description, boolean defaultEnabled) {
        this.name = name;
        this.description = description;
        this.defaultEnabled = defaultEnabled;
    }

    public Module cat(String c) {
        this.category = c;
        return this;
    }

    public boolean isEnabled() {
        return enabled;
    }

    /** Beim Laden der Config: nur Zustand setzen, onEnable() folgt im ersten Tick. */
    void loadState(boolean value) {
        this.enabled = value;
    }

    public void setEnabled(boolean value) {
        if (value == enabled) {
            return;
        }
        enabled = value;
        if (value) {
            onEnable();
        } else {
            onDisable();
        }
        ModuleManager.save();
    }

    public void toggle() {
        setEnabled(!enabled);
    }

    /** Wird einmal pro Tick aufgerufen, solange das Modul an ist. */
    public void tick(MinecraftClient mc) {
    }

    // ---- HUD-Elemente (frei verschiebbar im HUD-Editor) ----
    private int[] pos;

    public boolean isHud() {
        return false;
    }

    public int hudWidth(MinecraftClient mc) {
        return 0;
    }

    public int hudHeight(MinecraftClient mc) {
        return 0;
    }

    /** Zeichnet das Element mit der linken oberen Ecke bei (x, y). */
    public void renderHud(DrawContext context, MinecraftClient mc, int x, int y) {
    }

    protected int defaultX(int sw, int sh) {
        return 4;
    }

    protected int defaultY(int sw, int sh) {
        return 4;
    }

    public int hudX(MinecraftClient mc, int sw, int sh) {
        int x = pos != null ? pos[0] : defaultX(sw, sh);
        return Math.max(0, Math.min(x, Math.max(0, sw - hudWidth(mc))));
    }

    public int hudY(MinecraftClient mc, int sw, int sh) {
        int y = pos != null ? pos[1] : defaultY(sw, sh);
        return Math.max(0, Math.min(y, Math.max(0, sh - hudHeight(mc))));
    }

    public void setHudPos(int x, int y) {
        pos = new int[]{x, y};
    }

    public void resetHudPos() {
        pos = null;
    }

    public int[] hudPosOrNull() {
        return pos;
    }

    void loadHudPos(int[] p) {
        pos = p;
    }

    protected void onEnable() {
    }

    protected void onDisable() {
    }

    /** Spiel wird beendet: geaenderte Optionen zuruecksetzen, ohne den gespeicherten Zustand zu aendern. */
    void shutdown() {
        if (enabled) {
            onDisable();
        }
    }

    void applyOnStart() {
        if (enabled) {
            onEnable();
        }
    }
}
