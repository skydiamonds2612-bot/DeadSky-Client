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
    private static final String[] CATEGORIES = {"HUD", "Info", "Bauen", "Render", "Bewegung"};
    private static int selected;
    private static final int W = 360, H = 244, SIDE = 90, ROW = 26, PER_PAGE = 6;

    private int px, py, page;

    public ClickGuiScreen() {
        super(Text.literal("DeadSky Client"));
    }

    @Override
    protected void init() {
        px = (width - W) / 2;
        py = (height - H) / 2;
        page = 0;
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
            y += 22;
        }
        boolean rh = inside(mouseX, mouseY, px + 4, py + H - 76, SIDE - 8, 20);
        ctx.fill(px + 4, py + H - 76, px + SIDE - 4, py + H - 56, rh ? 0xAAE17055 : 0x66E17055);
        ctx.drawCenteredTextWithShadow(textRenderer, "Replay", px + SIDE / 2, py + H - 70, 0xFFFFFFFF);
        boolean eh = inside(mouseX, mouseY, px + 4, py + H - 52, SIDE - 8, 20);
        ctx.fill(px + 4, py + H - 52, px + SIDE - 4, py + H - 32, eh ? 0xAA6C5CE7 : 0x666C5CE7);
        ctx.drawCenteredTextWithShadow(textRenderer, "HUD-Editor", px + SIDE / 2, py + H - 46, 0xFFFFFFFF);
        boolean fh = inside(mouseX, mouseY, px + 4, py + H - 28, SIDE - 8, 20);
        ctx.fill(px + 4, py + H - 28, px + SIDE - 4, py + H - 8, fh ? 0xAA00B894 : 0x6600B894);
        ctx.drawCenteredTextWithShadow(textRenderer, "Freunde", px + SIDE / 2, py + H - 22, 0xFFFFFFFF);

        List<Module> all = current();
        int pages = Math.max(1, (all.size() + PER_PAGE - 1) / PER_PAGE);
        page = Math.max(0, Math.min(page, pages - 1));
        List<Module> mods = all.subList(page * PER_PAGE, Math.min(all.size(), (page + 1) * PER_PAGE));
        int x0 = px + SIDE + 10, x1 = px + W - 10;
        int top = py + 12;
        int ry = top;
        for (Module m : mods) {
            boolean on = m.isEnabled();
            boolean hover = inside(mouseX, mouseY, x0, ry, x1 - x0, ROW - 3);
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
        if (all.isEmpty()) {
            ctx.drawTextWithShadow(textRenderer, "Keine Funktionen.", x0, top, 0xFF8A86B0);
        }
        if (pages > 1) {
            int by = py + H - 24;
            ctx.fill(x0, by, x0 + 18, by + 14, page > 0 ? 0xFF3A3560 : 0xFF1B1735);
            ctx.drawCenteredTextWithShadow(textRenderer, "<", x0 + 9, by + 3, 0xFFFFFFFF);
            ctx.drawCenteredTextWithShadow(textRenderer, (page + 1) + " / " + pages, x0 + 48, by + 3, 0xFFB9B4E6);
            ctx.fill(x0 + 78, by, x0 + 96, by + 14, page < pages - 1 ? 0xFF3A3560 : 0xFF1B1735);
            ctx.drawCenteredTextWithShadow(textRenderer, ">", x0 + 87, by + 3, 0xFFFFFFFF);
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
                    page = 0;
                    return true;
                }
                y += 22;
            }
            if (inside(mx, my, px + 4, py + H - 28, SIDE - 8, 20)) {
                MinecraftClient.getInstance().setScreen(new FriendsScreen(this));
                return true;
            }
            if (inside(mx, my, px + 4, py + H - 76, SIDE - 8, 20)) {
                MinecraftClient.getInstance().setScreen(new ReplayScreen(this));
                return true;
            }
            if (inside(mx, my, px + 4, py + H - 52, SIDE - 8, 20)) {
                MinecraftClient.getInstance().setScreen(new HudEditorScreen(this));
                return true;
            }
            int x0 = px + SIDE + 10, x1 = px + W - 10, top = py + 12;
            List<Module> all = current();
            int pages = Math.max(1, (all.size() + PER_PAGE - 1) / PER_PAGE);
            int by = py + H - 24;
            if (pages > 1 && inside(mx, my, x0, by, 18, 14) && page > 0) {
                page--;
                return true;
            }
            if (pages > 1 && inside(mx, my, x0 + 78, by, 18, 14) && page < pages - 1) {
                page++;
                return true;
            }
            int ry = top;
            for (Module m : all.subList(Math.min(page, pages - 1) * PER_PAGE,
                    Math.min(all.size(), (Math.min(page, pages - 1) + 1) * PER_PAGE))) {
                if (inside(mx, my, x0, ry, x1 - x0, ROW - 3)) {
                    m.toggle();
                    return true;
                }
                ry += ROW;
            }
        }
        return super.mouseClicked(mx, my, button);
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
