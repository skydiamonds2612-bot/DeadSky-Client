package dev.deadsky.client;

import dev.deadsky.client.module.ModuleManager;
import dev.deadsky.client.ui.ClickGuiScreen;
import dev.deadsky.client.ui.ScreenHooks;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientLifecycleEvents;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.HudRenderCallback;
import net.minecraft.client.option.KeyBinding;
import net.minecraft.client.util.InputUtil;
import org.lwjgl.glfw.GLFW;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class DeadSkyClient implements ClientModInitializer {
    public static final String NAME = "DeadSky Client";
    public static final String VERSION = "v1";
    public static final Logger LOGGER = LoggerFactory.getLogger("DeadSky");

    public static KeyBinding menuKey;
    public static KeyBinding zoomKey;

    @Override
    public void onInitializeClient() {
        menuKey = KeyBindingHelper.registerKeyBinding(new KeyBinding(
                "key.deadsky.menu", InputUtil.Type.KEYSYM, GLFW.GLFW_KEY_RIGHT_SHIFT, "category.deadsky"));
        zoomKey = KeyBindingHelper.registerKeyBinding(new KeyBinding(
                "key.deadsky.zoom", InputUtil.Type.KEYSYM, GLFW.GLFW_KEY_C, "category.deadsky"));

        ModuleManager.init();

        ClientTickEvents.START_CLIENT_TICK.register(ModuleManager::tick);
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            while (menuKey.wasPressed()) {
                if (client.currentScreen == null) {
                    client.setScreen(new ClickGuiScreen());
                }
            }
        });
        ScreenHooks.register();
        ClientTickEvents.END_CLIENT_TICK.register(ScreenHooks::tick);
        HudRenderCallback.EVENT.register((context, tickCounter) -> ModuleManager.renderHud(context));
        ClientLifecycleEvents.CLIENT_STOPPING.register(client -> ModuleManager.shutdown());

        LOGGER.info("{} {} geladen", NAME, VERSION);
    }
}
