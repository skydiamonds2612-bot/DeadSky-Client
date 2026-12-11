package dev.deadsky.client.module.impl;

import dev.deadsky.client.mixin.SimpleOptionAccessor;
import dev.deadsky.client.module.Module;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.option.SimpleOption;

public class FullbrightModule extends Module {
    private static final double FULLBRIGHT = 16.0;

    private boolean active;
    private double oldGamma = 0.5;

    public FullbrightModule() {
        super("Fullbright", "Alles ist hell, auch in Hoehlen. Auf manchen Servern verboten.", false);
    }

    @Override
    protected void onEnable() {
        SimpleOption<Double> gamma = MinecraftClient.getInstance().options.getGamma();
        if (!active) {
            double current = gamma.getValue();
            oldGamma = current > 1.0 ? 0.5 : current;
            active = true;
        }
        setUnchecked(gamma, FULLBRIGHT);
    }

    @Override
    protected void onDisable() {
        if (active) {
            active = false;
            MinecraftClient.getInstance().options.getGamma().setValue(oldGamma);
        }
    }

    @SuppressWarnings("unchecked")
    private static void setUnchecked(SimpleOption<Double> option, double value) {
        ((SimpleOptionAccessor<Double>) (Object) option).deadsky$setValue(value);
    }
}
