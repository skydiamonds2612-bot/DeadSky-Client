package dev.deadsky.client.ui;

import dev.deadsky.client.module.Module;
import dev.deadsky.client.module.ModuleManager;
import dev.deadsky.client.module.impl.RainbowGuiModule;
import dev.deadsky.client.util.Rainbow;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.Screen;
import net.minecraft.text.Text;

import java.util.ArrayList;
import java.util.List;

/** HUD-Editor: Elemente mit der Maus an die gewuenschte Stelle ziehen. Rechtsklick setzt zurueck. */
public class HudEditorScreen extends Screen {
    private final Screen parent;
    private Module dragging;
    private int grabX, grabY;

    public HudEditorScreen(Screen parent) {
        super(Text.literal("HUD bearbeiten"));
        this.parent = parent;
    }

    @Override
    public boolean shouldPause() {
        return false;
    }

    private List<Module> elements() {
        List<Module> out = new ArrayList<>();
        for (Module m : ModuleManager.all()) {
            if (m.isHud() && m.isEnabled()) {
                out.add(m);
            }
        }
        return out;
    }

    private int ex(Module m) {
        return m.hudX(client, width, height);
    }

    private int ey(Module m) {
        return m.hudY(client, width, height);
    }

    @Override
    public void render(DrawContext ctx, int mouseX, int mouseY, float delta) {
        super.render(ctx, mouseX, mouseY, delta);
        MinecraftClient mc = MinecraftClient.getInstance();
        int accent = RainbowGuiModule.active ? Rainbow.argb(0f) : 0xFF6C5CE7;
        for (Module m : elements()) {
            int x = ex(m), y = ey(m), w = m.hudWidth(mc), h = m.hudHeight(mc);
            m.renderHud(ctx, mc, x, y);
            boolean hover = mouseX >= x && mouseX < x + w && mouseY >= y && mouseY < y + h;
            int c = m == dragging ? accent : hover ? 0xFFFFFFFF : 0x88FFFFFF;
            ctx.fill(x - 2, y - 2, x + w + 2, y - 1, c);
            ctx.fill(x - 2, y + h + 1, x + w + 2, y + h + 2, c);
            ctx.fill(x - 2, y - 2, x - 1, y + h + 2, c);
            ctx.fill(x + w + 1, y - 2, x + w + 2, y + h + 2, c);
            if (hover || m == dragging) {
                ctx.drawTextWithShadow(textRenderer, m.name, x, Math.max(0, y - 12), 0xFFFFFFFF);
            }
        }
        Text title = RainbowGuiModule.active ? Rainbow.text("HUD bearbeiten") : Text.literal("§bHUD§r bearbeiten");
        ctx.drawCenteredTextWithShadow(textRenderer, title, width / 2, 8, 0xFFFFFFFF);
        ctx.drawCenteredTextWithShadow(textRenderer,
                "Ziehen: verschieben · Rechtsklick: zurücksetzen · Esc: fertig", width / 2, 20, 0xFFB9B4E6);
        if (elements().isEmpty()) {
            ctx.drawCenteredTextWithShadow(textRenderer,
                    "Keine HUD-Elemente aktiv. Im DeadSky-Menü unter HUD einschalten.", width / 2, height / 2, 0xFFFF8888);
        }
    }

    @Override
    public boolean mouseClicked(double mx, double my, int button) {
        MinecraftClient mc = MinecraftClient.getInstance();
        List<Module> list = elements();
        for (int i = list.size() - 1; i >= 0; i--) {
            Module m = list.get(i);
            int x = ex(m), y = ey(m);
            if (mx >= x && mx < x + m.hudWidth(mc) && my >= y && my < y + m.hudHeight(mc)) {
                if (button == 0) {
                    dragging = m;
                    grabX = (int) mx - x;
                    grabY = (int) my - y;
                } else if (button == 1) {
                    m.resetHudPos();
                    ModuleManager.save();
                }
                return true;
            }
        }
        return super.mouseClicked(mx, my, button);
    }

    @Override
    public boolean mouseDragged(double mx, double my, int button, double dx, double dy) {
        if (dragging != null && button == 0) {
            MinecraftClient mc = MinecraftClient.getInstance();
            int x = (int) mx - grabX, y = (int) my - grabY;
            x = Math.max(0, Math.min(x, width - dragging.hudWidth(mc)));
            y = Math.max(0, Math.min(y, height - dragging.hudHeight(mc)));
            dragging.setHudPos(x, y);
            return true;
        }
        return super.mouseDragged(mx, my, button, dx, dy);
    }

    @Override
    public boolean mouseReleased(double mx, double my, int button) {
        if (dragging != null && button == 0) {
            dragging = null;
            ModuleManager.save();
            return true;
        }
        return super.mouseReleased(mx, my, button);
    }

    @Override
    public void close() {
        MinecraftClient.getInstance().setScreen(parent);
    }
}
