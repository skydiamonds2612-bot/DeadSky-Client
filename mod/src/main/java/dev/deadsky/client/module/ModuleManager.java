package dev.deadsky.client.module;

import dev.deadsky.client.Config;
import dev.deadsky.client.module.impl.ArmorHudModule;
import dev.deadsky.client.module.impl.CoordinatesModule;
import dev.deadsky.client.module.impl.FastBreakModule;
import dev.deadsky.client.module.impl.FastPlaceModule;
import dev.deadsky.client.module.impl.CpsModule;
import dev.deadsky.client.module.impl.FpsModule;
import dev.deadsky.client.module.impl.FullbrightModule;
import dev.deadsky.client.module.impl.HudBackgroundModule;
import dev.deadsky.client.module.impl.InfoModules;
import dev.deadsky.client.module.impl.ItemHudModule;
import dev.deadsky.client.module.impl.NoBobbingModule;
import dev.deadsky.client.module.impl.NoHurtCamModule;
import dev.deadsky.client.module.impl.RainbowHudTextModule;
import dev.deadsky.client.module.impl.KeystrokesModule;
import dev.deadsky.client.module.impl.PingModule;
import dev.deadsky.client.module.impl.RainbowBlockOutlineModule;
import dev.deadsky.client.module.impl.RainbowGuiModule;
import dev.deadsky.client.module.impl.RainbowNamesModule;
import dev.deadsky.client.module.impl.ToggleSprintModule;
import dev.deadsky.client.module.impl.ZoomModule;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class ModuleManager {
    private static final List<Module> MODULES = new ArrayList<>();
    private static boolean applied;

    private static int frames;
    private static long lastFpsUpdate = System.currentTimeMillis();
    private static int fps;

    private ModuleManager() {
    }

    public static void init() {
        MODULES.add(new FpsModule());
        MODULES.add(new CoordinatesModule());
        MODULES.add(new CpsModule());
        MODULES.add(new PingModule());
        MODULES.add(new KeystrokesModule());
        MODULES.add(new ArmorHudModule());
        MODULES.add(new ItemHudModule());
        MODULES.add(InfoModules.clock());
        MODULES.add(InfoModules.session());
        MODULES.add(InfoModules.ram());
        MODULES.add(new InfoModules.Speed());
        MODULES.add(InfoModules.server());
        MODULES.add(InfoModules.worldTime());
        MODULES.add(InfoModules.light());
        MODULES.add(InfoModules.blockInfo());
        MODULES.add(new InfoModules.DeathPoint());
        MODULES.add(new InfoModules.ArmorWarning());
        MODULES.add(new FastPlaceModule().cat("Bauen"));
        MODULES.add(new FastBreakModule().cat("Bauen"));
        MODULES.add(new ToggleSprintModule().cat("Bewegung"));
        MODULES.add(new ZoomModule().cat("Bewegung"));
        MODULES.add(new FullbrightModule().cat("Render"));
        MODULES.add(new RainbowBlockOutlineModule().cat("Render"));
        MODULES.add(new RainbowGuiModule().cat("Render"));
        MODULES.add(new RainbowNamesModule().cat("Render"));
        MODULES.add(new RainbowHudTextModule().cat("Render"));
        MODULES.add(new HudBackgroundModule().cat("Render"));
        MODULES.add(new NoBobbingModule().cat("Render"));
        MODULES.add(new NoHurtCamModule().cat("Render"));

        Config.Data saved = Config.load();
        for (Module module : MODULES) {
            module.loadState(saved.enabled.getOrDefault(module.name, module.defaultEnabled));
            module.loadHudPos(saved.positions.get(module.name));
        }
    }

    public static List<Module> all() {
        return Collections.unmodifiableList(MODULES);
    }

    public static int getFps() {
        return fps;
    }

    public static void tick(MinecraftClient mc) {
        if (!applied) {
            applied = true;
            for (Module module : MODULES) {
                module.applyOnStart();
            }
        }
        for (Module module : MODULES) {
            if (module.isEnabled()) {
                module.tick(mc);
            }
        }
    }

    public static void renderHud(DrawContext context) {
        frames++;
        long now = System.currentTimeMillis();
        if (now - lastFpsUpdate >= 1000) {
            fps = frames;
            frames = 0;
            lastFpsUpdate = now;
        }

        MinecraftClient mc = MinecraftClient.getInstance();
        if (mc.player == null || mc.options.hudHidden) {
            return;
        }

        int sw = mc.getWindow().getScaledWidth();
        int sh = mc.getWindow().getScaledHeight();
        for (Module module : MODULES) {
            if (module.isEnabled() && module.isHud()) {
                module.renderHud(context, mc, module.hudX(mc, sw, sh), module.hudY(mc, sw, sh));
            }
        }
    }

    public static void save() {
        Config.Data data = new Config.Data();
        for (Module module : MODULES) {
            data.enabled.put(module.name, module.isEnabled());
            if (module.hudPosOrNull() != null) {
                data.positions.put(module.name, module.hudPosOrNull());
            }
        }
        Config.save(data);
    }

    public static void shutdown() {
        for (Module module : MODULES) {
            module.shutdown();
        }
    }
}
