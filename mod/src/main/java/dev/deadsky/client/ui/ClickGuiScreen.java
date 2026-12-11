package dev.deadsky.client.ui;

import dev.deadsky.client.DeadSkyClient;
import dev.deadsky.client.module.Module;
import dev.deadsky.client.module.ModuleManager;
import dev.deadsky.client.module.impl.RainbowGuiModule;
import dev.deadsky.client.util.Rainbow;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.Screen;
import net.minecraft.text.Text;
import org.lwjgl.glfw.GLFW;

import java.util.ArrayList;
import java.util.List;

/** DeadSky-Menue (Rechts-Shift): Kategorien links, Funktionen als Schalter rechts. */
public class ClickGuiScreen extends Screen {
    private static final String[] CATEGORIES = {"HUD", "Render", "Bewegung"};
    private static int selected;
    private static final int W = 360, H = 220, SIDE = 90, ROW = 26;

    private int px, py, scroll;

    public ClickGuiScreen() {
        super(Text.literal("DeadSky Client"));
    }

    @Override
    protected void init() {
        px = (width - W) / 2;
        py = (height - H) / 2;
        scroll = 0;
    }

    @Override
    public boolean shouldPause() {
        return false;
    }

    private List<Module> current() {
        List<Module> out = new ArrayList<>();
        for (Module m : ModuleManager.all()) {
            if (m.category.equals(CATEGORIES[selected])) {
                out.add(m);
            }
        }
        return out;
    }

    private int accent() {
        return RainbowGuiModule.active ? Rainbow.argb(0f) : 0xFF6C5CE7;
    }

    @Override
    public void render(DrawContext ctx, int mouseX, int mouseY, float delta) {
        super.render(ctx, mouseX, mouseY, delta);
        ctx.fill(px, py, px + W, py + H, 0xEE0E0B1E);
        ctx.fill(px, py, px + SIDE, py + H, 0xFF14102A);
        ctx.fill(px, py, px + W, py + 2, accent());

        Text title = RainbowGuiModule.active ? Rainbow.text("DeadSky") : Text.literal("§lDeadSky");
        ctx.drawTextWithShadow(textRenderer, title, px + 10, py + 10, 0xFFFFFFFF);
        ctx.drawTextWithShadow(textRenderer, DeadSkyClient.VERSION, px + 10, py + 22, 0xFF8A86B0);

        int y = py + 44;
        for (int i = 0; i < CATEGORIES.length; i++) {
            boolean sel = i == selected;
            boolean hover = inside(mouseX, mouseY, px + 4, y, SIDE - 8, 20);
            if (sel) {
                ctx.fill(px + 4, y, px + SIDE - 4, y + 20, 0x556C5CE7);
                ctx.fill(px + 4, y, px + 6, y + 20, accent());
            } else if (hover) {
                ctx.fill(px + 4, y, px + SIDE - 4, y + 20, 0x22FFFFFF);
            }
            ctx.drawTextWithShadow(textRenderer, CATEGORIES[i], px + 14, y + 6, sel ? 0xFFFFFFFF : 0xFFAAA6D0);
            y += 24;
        }
        boolean fh = inside(mouseX, mouseY, px + 4, py + H - 28, SIDE - 8, 20);
        ctx.fill(px + 4, py + H - 28, px + SIDE - 4, py + H - 8, fh ? 0xAA00B894 : 0x6600B894);
        ctx.drawCenteredTextWithShadow(textRenderer, "Freunde", px + SIDE / 2, py + H - 22, 0xFFFFFFFF);

        List<Module> mods = current();
        int x0 = px + SIDE + 10, x1 = px + W - 10;
        int top = py + 12, bottom = py + H - 12;
        ctx.enableScissor(px + SIDE, top - 4, px + W, bottom + 4);
        int ry = top - scroll;
        for (Module m : mods) {
            boolean on = m.isEnabled();
            boolean hover = inside(mouseX, mouseY, x0, ry, x1 - x0, ROW - 3) && mouseY >= top && mouseY <= bottom;
            ctx.fill(x0, ry, x1, ry + ROW - 3, hover ? 0xFF211B40 : 0xFF181332);
            ctx.drawTextWithShadow(textRenderer, m.name, x0 + 8, ry + 4, 0xFFFFFFFF);
            String desc = textRenderer.trimToWidth(m.description, x1 - x0 - 60);
            ctx.drawTextWithShadow(textRenderer, desc, x0 + 8, ry + 14, 0xFF8A86B0);
            int tx = x1 - 34, ty = ry + 5;
            ctx.fill(tx, ty, tx + 26, ty + 12, on ? accent() : 0xFF3A3560);
            int kx = on ? tx + 14 : tx + 2;
            ctx.fill(kx, ty + 2, kx + 10, ty + 10, 0xFFFFFFFF);
            ry += ROW;
        }
        ctx.disableScissor();
        if (mods.isEmpty()) {
            ctx.drawTextWithShadow(textRenderer, "Keine Funktionen.", x0, top, 0xFF8A86B0);
        }
        ctx.drawTextWithShadow(textRenderer, "Rechts-Shift: schließen", px + W - 110, py + H - 11, 0x66FFFFFF);
    }

    private static boolean inside(double mx, double my, int x, int y, int w, int h) {
        return mx >= x && mx < x + w && my >= y && my < y + h;
    }

    @Override
    public boolean mouseClicked(double mx, double my, int button) {
        if (button == 0) {
            int y = py + 44;
            for (int i = 0; i < CATEGORIES.length; i++) {
                if (inside(mx, my, px + 4, y, SIDE - 8, 20)) {
                    selected = i;
                    scroll = 0;
                    return true;
                }
                y += 24;
            }
            if (inside(mx, my, px + 4, py + H - 28, SIDE - 8, 20)) {
                MinecraftClient.getInstance().setScreen(new FriendsScreen(this));
                return true;
            }
            int x0 = px + SIDE + 10, x1 = px + W - 10, top = py + 12, bottom = py + H - 12;
            int ry = top - scroll;
            for (Module m : current()) {
                if (my >= top && my <= bottom && inside(mx, my, x0, ry, x1 - x0, ROW - 3)) {
                    m.toggle();
                    return true;
                }
                ry += ROW;
            }
        }
        return super.mouseClicked(mx, my, button);
    }

    @Override
    public boolean mouseScrolled(double mx, double my, double h, double v) {
        int max = Math.max(0, current().size() * ROW - (H - 24));
        scroll = Math.max(0, Math.min(max, scroll - (int) (v * 12)));
        return true;
    }

    @Override
    public boolean keyPressed(int keyCode, int scanCode, int modifiers) {
        if (keyCode == GLFW.GLFW_KEY_RIGHT_SHIFT) {
            close();
            return true;
        }
        return super.keyPressed(keyCode, scanCode, modifiers);
    }
}
