package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import dev.deadsky.client.util.Rainbow;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents;
import net.minecraft.client.render.RenderLayer;
import net.minecraft.client.render.VertexConsumer;
import net.minecraft.client.render.WorldRenderer;
import net.minecraft.block.ShapeContext;
import net.minecraft.util.shape.VoxelShape;

public class RainbowBlockOutlineModule extends Module {
    public static boolean active;
    private static boolean registered;

    public RainbowBlockOutlineModule() {
        super("Rainbow Block Outline", "Der Rahmen um den angeschauten Block wechselt die Farben.", true);
        if (!registered) {
            registered = true;
            WorldRenderEvents.BLOCK_OUTLINE.register((ctx, outline) -> {
                if (!active || ctx.consumers() == null) {
                    return true;
                }
                VoxelShape shape = outline.blockState().getOutlineShape(
                        ctx.world(), outline.blockPos(), ShapeContext.of(outline.entity()));
                VertexConsumer vc = ctx.consumers().getBuffer(RenderLayer.getLines());
                float[] c = Rainbow.floats(0f);
                WorldRenderer.drawShapeOutline(ctx.matrixStack(), vc, shape,
                        outline.blockPos().getX() - outline.cameraX(),
                        outline.blockPos().getY() - outline.cameraY(),
                        outline.blockPos().getZ() - outline.cameraZ(),
                        c[0], c[1], c[2], 1.0f, true);
                return false;
            });
        }
    }

    @Override
    protected void onEnable() {
        active = true;
    }

    @Override
    protected void onDisable() {
        active = false;
    }
}
