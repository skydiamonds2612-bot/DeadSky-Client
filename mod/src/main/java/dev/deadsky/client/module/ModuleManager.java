package dev.deadsky.client.module;

import dev.deadsky.client.Config;
import dev.deadsky.client.module.impl.CoordinatesModule;
import dev.deadsky.client.module.impl.CpsModule;
import dev.deadsky.client.module.impl.FpsModule;
import dev.deadsky.client.module.impl.FullbrightModule;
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
        MODULES.add(new ToggleSprintModule().cat("Bewegung"));
        MODULES.add(new ZoomModule().cat("Bewegung"));
        MODULES.add(new FullbrightModule().cat("Render"));
        MODULES.add(new RainbowBlockOutlineModule().cat("Render"));
        MODULES.add(new RainbowGuiModule().cat("Render"));
        MODULES.add(new RainbowNamesModule().cat("Render"));

        Map<String, Boolean> saved = Config.load();
        for (Module module : MODULES) {
            module.loadState(saved.getOrDefault(module.name, module.defaultEnabled));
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

        List<String> lines = new ArrayList<>();
        for (Module module : MODULES) {
            if (module.isEnabled()) {
                module.info(mc, lines);
            }
        }
        int y = 4;
        for (String line : lines) {
            context.drawTextWithShadow(mc.textRenderer, line, 4, y, 0xFFFFFFFF);
            y += 10;
        }
        for (Module module : MODULES) {
            if (module.isEnabled()) {
                module.render(context, mc);
            }
        }
    }

    public static void save() {
        Map<String, Boolean> map = new HashMap<>();
        for (Module module : MODULES) {
            map.put(module.name, module.isEnabled());
        }
        Config.save(map);
    }

    public static void shutdown() {
        for (Module module : MODULES) {
            module.shutdown();
        }
    }
}
