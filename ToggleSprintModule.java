package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.option.KeyBinding;
import net.minecraft.client.util.InputUtil;

public class ToggleSprintModule extends Module {
    private boolean forced;

    public ToggleSprintModule() {
        super("Auto-Sprint", "Du sprintest automatisch, sobald du vorwaerts laeufst.", true);
    }

    @Override
    public void tick(MinecraftClient mc) {
        if (mc.player == null) {
            return;
        }
        KeyBinding sprint = mc.options.sprintKey;
        if (mc.options.forwardKey.isPressed() && !mc.player.isSneaking()) {
            sprint.setPressed(true);
            forced = true;
        } else if (forced) {
            release(mc);
        }
    }

    @Override
    protected void onDisable() {
        if (forced) {
            release(MinecraftClient.getInstance());
        }
    }

    /** Setzt die Sprint-Taste auf den Zustand der echten Taste zurueck. */
    private void release(MinecraftClient mc) {
        forced = false;
        KeyBinding sprint = mc.options.sprintKey;
        InputUtil.Key key = KeyBindingHelper.getBoundKeyOf(sprint);
        boolean physical = key.getCategory() == InputUtil.Type.KEYSYM
                && InputUtil.isKeyPressed(mc.getWindow().getHandle(), key.getCode());
        sprint.setPressed(physical);
    }
}
