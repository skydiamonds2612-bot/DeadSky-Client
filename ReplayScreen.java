package dev.deadsky.client.ui;

import dev.deadsky.client.util.Rainbow;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.Screen;
import net.minecraft.client.gui.widget.ButtonWidget;
import net.minecraft.text.Text;
import net.minecraft.util.Util;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

/** Eigene Replay-Oberflaeche: zeigt den installierten Replay-Mod und die Aufnahmen. */
public class ReplayScreen extends Screen {
    private final Screen parent;
    private final List<String> rows = new ArrayList<>();

    public ReplayScreen(Screen parent) {
        super(Text.literal("DeadSky Replay"));
        this.parent = parent;
    }

    private static Path gameDir() {
        return FabricLoader.getInstance().getGameDir();
    }

    @Override
    protected void init() {
        rows.clear();
        for (Path dir : new Path[]{gameDir().resolve("replay_recordings"), gameDir().resolve("flashback").resolve("replays")}) {
            if (!Files.isDirectory(dir)) {
                continue;
            }
            try (Stream<Path> s = Files.list(dir)) {
                s.filter(p -> p.getFileName().toString().toLowerCase().matches(".*\\.(mcpr|zip)"))
                        .sorted(Comparator.comparingLong((Path p) -> p.toFile().lastModified()).reversed())
                        .limit(12)
                        .forEach(p -> rows.add(p.getFileName() + "  (" + Math.max(1, p.toFile().length() / 1024) + " KB)"));
            } catch (Exception ignored) {
                // Ordner nicht lesbar: einfach nichts anzeigen
            }
        }
        int cx = width / 2;
        addDrawableChild(ButtonWidget.builder(Text.literal("Ordner öffnen"), b -> {
            File f = gameDir().resolve("replay_recordings").toFile();
            if (!f.isDirectory()) {
                f = gameDir().resolve("flashback").resolve("replays").toFile();
            }
            if (!f.isDirectory()) {
                f = gameDir().toFile();
            }
            Util.getOperatingSystem().open(f);
        }).dimensions(cx - 105, height - 30, 100, 20).build());
        addDrawableChild(ButtonWidget.builder(Text.literal("Zurück"), b -> close())
                .dimensions(cx + 5, height - 30, 100, 20).build());
    }

    @Override
    public void render(DrawContext ctx, int mx, int my, float delta) {
        renderBackground(ctx, mx, my, delta);
        int cx = width / 2;
        ctx.fill(cx - 170, 20, cx + 170, height - 40, 0xE00B0820);
        ctx.drawCenteredTextWithShadow(textRenderer, "DeadSky Replay", cx, 30, 0xFF000000 | Rainbow.rgb(0f));
        boolean rm = FabricLoader.getInstance().isModLoaded("replaymod");
        boolean fb = FabricLoader.getInstance().isModLoaded("flashback");
        ctx.drawTextWithShadow(textRenderer, "ReplayMod: " + (rm ? "§ainstalliert" : "§cnicht installiert"), cx - 160, 50, 0xFFFFFFFF);
        ctx.drawTextWithShadow(textRenderer, "Flashback: " + (fb ? "§ainstalliert" : "§cnicht installiert"), cx - 160, 62, 0xFFFFFFFF);
        if (!rm && !fb) {
            ctx.drawTextWithShadow(textRenderer, "§7Installiere einen Replay-Mod im Launcher unter „Replay“.", cx - 160, 78, 0xFFFFFFFF);
        } else {
            ctx.drawTextWithShadow(textRenderer, "§7Aufgenommen wird automatisch, sobald du eine Welt betrittst.", cx - 160, 78, 0xFFFFFFFF);
        }
        ctx.drawTextWithShadow(textRenderer, "Aufnahmen", cx - 160, 98, 0xFFB9B4E6);
        int y = 110;
        if (rows.isEmpty()) {
            ctx.drawTextWithShadow(textRenderer, "Noch keine Aufnahmen.", cx - 160, y, 0xFF8A86B0);
        }
        for (String r : rows) {
            if (y > height - 56) {
                break;
            }
            ctx.drawTextWithShadow(textRenderer, textRenderer.trimToWidth(r, 320), cx - 160, y, 0xFFFFFFFF);
            y += 11;
        }
        super.render(ctx, mx, my, delta);
    }

    @Override
    public void close() {
        MinecraftClient.getInstance().setScreen(parent);
    }
}
