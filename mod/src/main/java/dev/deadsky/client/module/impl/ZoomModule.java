package dev.deadsky.client.module.impl;

import dev.deadsky.client.DeadSkyClient;
import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;

public class ZoomModule extends Module {
    private static final int ZOOM_FOV = 30;

    private boolean zooming;
    private int oldFov;
    private double oldSensitivity;

    public ZoomModule() {
        super("Zoom", "Taste C halten zum Heranzoomen (Taste im Menue der Steuerung aenderbar).", true);
    }

    @Override
    public void tick(MinecraftClient mc) {
        boolean down = DeadSkyClient.zoomKey != null && DeadSkyClient.zoomKey.isPressed();
        if (down && !zooming) {
            zooming = true;
            oldFov = mc.options.getFov().getValue();
            oldSensitivity = mc.options.getMouseSensitivity().getValue();
            mc.options.getFov().setValue(ZOOM_FOV);
            mc.options.getMouseSensitivity().setValue(oldSensitivity * 0.4);
        } else if (!down && zooming) {
            restore(mc);
        }
    }

    @Override
    protected void onDisable() {
        if (zooming) {
            restore(MinecraftClient.getInstance());
        }
    }

    private void restore(MinecraftClient mc) {
        zooming = false;
        mc.options.getFov().setValue(oldFov);
        mc.options.getMouseSensitivity().setValue(oldSensitivity);
    }
}
