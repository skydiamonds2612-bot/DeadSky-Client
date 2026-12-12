package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.TextHudModule;
import net.minecraft.client.MinecraftClient;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

public class CpsModule extends TextHudModule {
    private final Deque<Long> left = new ArrayDeque<>();
    private final Deque<Long> right = new ArrayDeque<>();
    private boolean lastLeft;
    private boolean lastRight;

    public CpsModule() {
        super("CPS", "Zeigt Klicks pro Sekunde (links | rechts).", true, 40);
    }

    @Override
    public void tick(MinecraftClient mc) {
        long now = System.currentTimeMillis();
        boolean l = mc.options.attackKey.isPressed();
        boolean r = mc.options.useKey.isPressed();
        if (l && !lastLeft) {
            left.addLast(now);
        }
        if (r && !lastRight) {
            right.addLast(now);
        }
        lastLeft = l;
        lastRight = r;
    }

    @Override
    protected void lines(MinecraftClient mc, List<String> out, boolean preview) {
        long now = System.currentTimeMillis();
        prune(left, now);
        prune(right, now);
        out.add(preview ? "CPS: 8 | 3" : "CPS: " + left.size() + " | " + right.size());
    }

    private static void prune(Deque<Long> clicks, long now) {
        while (!clicks.isEmpty() && now - clicks.peekFirst() > 1000) {
            clicks.removeFirst();
        }
    }
}
