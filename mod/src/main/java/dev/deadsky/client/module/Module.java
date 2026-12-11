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

    /** Textzeilen fuer die HUD-Liste oben links. */
    public void info(MinecraftClient mc, List<String> lines) {
    }

    /** Eigene Zeichnung auf dem HUD (z. B. Tasten-Anzeige). */
    public void render(DrawContext context, MinecraftClient mc) {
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
