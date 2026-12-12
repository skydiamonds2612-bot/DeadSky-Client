package dev.deadsky.client.ui;

import dev.deadsky.client.friends.HubApi;
import dev.deadsky.client.util.Rainbow;
import net.fabricmc.fabric.api.client.screen.v1.ScreenEvents;
import net.fabricmc.fabric.api.client.screen.v1.Screens;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.screen.GameMenuScreen;
import net.minecraft.client.gui.screen.TitleScreen;
import net.minecraft.client.gui.widget.ButtonWidget;
import net.minecraft.text.Text;

/** Fuegt dem Hauptmenue und dem Pausemenue die DeadSky-Knoepfe hinzu. */
public final class ScreenHooks {
    private ScreenHooks() {
    }

    public static void register() {
        ScreenEvents.AFTER_INIT.register((client, screen, w, h) -> {
            if (screen instanceof TitleScreen) {
                ScreenEvents.afterRender(screen).register((scr, ctx, mx, my, d) -> {
                    var tr = MinecraftClient.getInstance().textRenderer;
                    var m = ctx.getMatrices();
                    m.push();
                    m.translate(scr.width / 2f, 6f, 0f);
                    m.scale(2f, 2f, 1f);
                    ctx.drawCenteredTextWithShadow(tr, "DeadSky Client", 0, 0, 0xFF000000 | Rainbow.rgb(0f));
                    m.pop();
                });
            }
            if (screen instanceof TitleScreen || screen instanceof GameMenuScreen) {
                Screens.getButtons(screen).add(ButtonWidget.builder(Text.literal("§bDeadSky§r Freunde"),
                        b -> client.setScreen(new FriendsScreen(screen))).dimensions(w - 112, 6, 106, 20).build());
                Screens.getButtons(screen).add(ButtonWidget.builder(Text.literal("§bDeadSky§r Menü"),
                        b -> client.setScreen(new ClickGuiScreen())).dimensions(w - 112, 30, 106, 20).build());
            }
        });
    }

    public static void tick(MinecraftClient mc) {
        HubApi.tick(mc);
    }
}
