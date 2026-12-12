package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.item.ItemStack;
import net.minecraft.item.Items;

/** Zeigt die getragene Ruestung mit Haltbarkeit (z. B. 512/592), farbig nach Zustand. */
public class ArmorHudModule extends Module {
    private static final int ROW = 18;
    private static final EquipmentSlot[] SLOTS = {
            EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.LEGS, EquipmentSlot.FEET};

    public ArmorHudModule() {
        super("Ruestungs-HUD", "Zeigt Ruestung und Haltbarkeit der getragenen Teile.", true);
    }

    @Override
    public boolean isHud() {
        return true;
    }

    @Override
    public int hudWidth(MinecraftClient mc) {
        return 20 + mc.textRenderer.getWidth("0000/0000");
    }

    @Override
    public int hudHeight(MinecraftClient mc) {
        return SLOTS.length * ROW;
    }

    @Override
    protected int defaultX(int sw, int sh) {
        return sw - 100;
    }

    @Override
    protected int defaultY(int sw, int sh) {
        return sh / 2 - 60;
    }

    @Override
    public void renderHud(DrawContext context, MinecraftClient mc, int x, int y) {
        for (int i = 0; i < SLOTS.length; i++) {
            ItemStack stack = stackFor(mc, i);
            if (stack.isEmpty()) {
                continue;
            }
            int ry = y + i * ROW;
            context.drawItem(stack, x, ry);
            if (stack.isDamageable()) {
                int max = stack.getMaxDamage();
                int left = max - stack.getDamage();
                float frac = max <= 0 ? 1f : left / (float) max;
                int color = frac > 0.6f ? 0xFF55FF55 : frac > 0.3f ? 0xFFFFFF55 : 0xFFFF5555;
                context.drawTextWithShadow(mc.textRenderer, left + "/" + max, x + 20, ry + 4, color);
            }
        }
    }

    private static ItemStack stackFor(MinecraftClient mc, int i) {
        if (mc.player == null) {   // Vorschau im HUD-Editor
            return new ItemStack(switch (i) {
                case 0 -> Items.DIAMOND_HELMET;
                case 1 -> Items.DIAMOND_CHESTPLATE;
                case 2 -> Items.DIAMOND_LEGGINGS;
                default -> Items.DIAMOND_BOOTS;
            });
        }
        return mc.player.getEquippedStack(SLOTS[i]);
    }
}
