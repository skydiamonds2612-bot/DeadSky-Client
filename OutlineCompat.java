package dev.deadsky.client.util;

import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderContext;
import net.minecraft.block.ShapeContext;
import net.minecraft.client.render.RenderLayer;
import net.minecraft.client.render.VertexConsumer;
import net.minecraft.client.render.WorldRenderer;
import net.minecraft.util.shape.VoxelShape;

/** Zeichnet den Block-Rahmen; je Minecraft-Version etwas anders. */
public final class OutlineCompat {
    private OutlineCompat() {
    }

    public static void draw(WorldRenderContext ctx, WorldRenderContext.BlockOutlineContext o, float[] c) {
        VoxelShape shape = o.blockState().getOutlineShape(ctx.world(), o.blockPos(), ShapeContext.of(o.entity()));
        VertexConsumer vc = ctx.consumers().getBuffer(RenderLayer.getLines());
        double x = o.blockPos().getX() - o.cameraX();
        double y = o.blockPos().getY() - o.cameraY();
        double z = o.blockPos().getZ() - o.cameraZ();
        int argb = 0xFF000000 | ((int) (c[0] * 255) << 16) | ((int) (c[1] * 255) << 8) | (int) (c[2] * 255);
        WorldRenderer.drawShapeOutline(ctx.matrixStack(), vc, shape, x, y, z, argb);
    }
}
