package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.item.Item;
import net.minecraft.item.ItemStack;
import net.minecraft.item.Items;

/** Zeigt, wie viele Totems und Pfeile du hast, und wie viele Stueck des Items in deiner Hand. */
public class ItemHudModule extends Module {
    private static final int ROW = 18;

    public ItemHudModule() {
        super("Item-HUD", "Anzahl Totems, Pfeile und des Items in der Hand.", true);
    }

    @Override
    public boolean isHud() {
        return true;
    }

    @Override
    public int hudWidth(MinecraftClient mc) {
        return 20 + mc.textRenderer.getWidth("x0000");
    }

    @Override
    public int hudHeight(MinecraftClient mc) {
        return 3 * ROW;
    }

    @Override
    protected int defaultX(int sw, int sh) {
        return sw - 100;
    }

    @Override
    protected int defaultY(int sw, int sh) {
        return sh / 2 + 20;
    }

    @Override
    public void renderHud(DrawContext context, MinecraftClient mc, int x, int y) {
        PlayerEntity p = mc.player;
        row(context, mc, x, y, new ItemStack(Items.TOTEM_OF_UNDYING),
                p == null ? 2 : count(p, Items.TOTEM_OF_UNDYING));
        row(context, mc, x, y + ROW, new ItemStack(Items.ARROW),
                p == null ? 64 : count(p, Items.ARROW) + count(p, Items.SPECTRAL_ARROW) + count(p, Items.TIPPED_ARROW));
        if (p == null) {
            row(context, mc, x, y + 2 * ROW, new ItemStack(Items.GOLDEN_APPLE), 12);
            return;
        }
        ItemStack held = p.getMainHandStack();
        if (!held.isEmpty()) {
            row(context, mc, x, y + 2 * ROW, held, count(p, held.getItem()));
        }
    }

    private static void row(DrawContext context, MinecraftClient mc, int x, int y, ItemStack icon, int amount) {
        context.drawItem(icon, x, y);
        context.drawTextWithShadow(mc.textRenderer, "x" + amount, x + 20, y + 4, amount > 0 ? 0xFFFFFFFF : 0xFFFF5555);
    }

    /** Zaehlt alle Stuecke dieses Items im ganzen Inventar (Hotbar, Rucksack, Ruestung, Zweithand). */
    private static int count(PlayerEntity player, Item item) {
        int total = 0;
        for (int i = 0; i < player.getInventory().size(); i++) {
            ItemStack stack = player.getInventory().getStack(i);
            if (stack.isOf(item)) {
                total += stack.getCount();
            }
        }
        return total;
    }
}
