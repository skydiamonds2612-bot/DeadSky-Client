package dev.deadsky.client.module.impl;

import dev.deadsky.client.module.Module;
import dev.deadsky.client.module.TextHudModule;
import net.minecraft.client.MinecraftClient;
import net.minecraft.util.hit.BlockHitResult;
import net.minecraft.util.hit.HitResult;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;

/** Kleine Info-Anzeigen fuer das HUD (alle frei verschiebbar). */
public final class InfoModules {
    private static final long START = System.currentTimeMillis();

    private InfoModules() {
    }

    private interface Lines {
        void fill(MinecraftClient mc, List<String> out, boolean preview);
    }

    private static final class Simple extends TextHudModule {
        private final Lines lines;

        Simple(String name, String desc, int y, Lines lines) {
            super(name, desc, false, y);
            this.lines = lines;
            this.category = "Info";
        }

        @Override
        protected void lines(MinecraftClient mc, List<String> out, boolean preview) {
            lines.fill(mc, out, preview);
        }
    }

    public static Module clock() {
        return new Simple("Uhrzeit", "Zeigt die echte Uhrzeit.", 70, (mc, out, p) ->
                out.add(LocalTime.now().format(DateTimeFormatter.ofPattern("HH:mm:ss"))));
    }

    public static Module session() {
        return new Simple("Spielzeit (Sitzung)", "Wie lange du in dieser Sitzung schon spielst.", 82, (mc, out, p) -> {
            long s = (System.currentTimeMillis() - START) / 1000;
            out.add(String.format(Locale.ROOT, "Sitzung: %d:%02d:%02d", s / 3600, (s / 60) % 60, s % 60));
        });
    }

    public static Module ram() {
        return new Simple("RAM", "Speicherverbrauch von Minecraft.", 94, (mc, out, p) -> {
            Runtime r = Runtime.getRuntime();
            long used = (r.totalMemory() - r.freeMemory()) / 1048576;
            out.add("RAM: " + used + "/" + (r.maxMemory() / 1048576) + " MB");
        });
    }

    public static Module server() {
        return new Simple("Server-Adresse", "Zeigt, auf welchem Server du bist.", 106, (mc, out, p) -> {
            if (p) {
                out.add("Server: mc.beispiel.de");
            } else if (mc.getCurrentServerEntry() != null) {
                out.add("Server: " + mc.getCurrentServerEntry().address);
            } else {
                out.add("Einzelspieler");
            }
        });
    }

    public static Module worldTime() {
        return new Simple("Weltzeit", "Tag und Uhrzeit in der Minecraft-Welt.", 118, (mc, out, p) -> {
            long t = p || mc.world == null ? 6000 : mc.world.getTimeOfDay();
            long day = t / 24000;
            long inDay = t % 24000;
            long hour = (inDay / 1000 + 6) % 24;
            long minute = (inDay % 1000) * 60 / 1000;
            out.add(String.format(Locale.ROOT, "Tag %d, %02d:%02d", day + 1, hour, minute));
        });
    }

    public static Module light() {
        return new Simple("Lichtstufe", "Lichtstufe an deiner Position (unter 8 koennen Monster spawnen).", 130, (mc, out, p) -> {
            if (p || mc.world == null || mc.player == null) {
                out.add("Licht: 15");
            } else {
                out.add("Licht: " + mc.world.getLightLevel(mc.player.getBlockPos()));
            }
        });
    }

    public static Module blockInfo() {
        return new Simple("Block-Info", "Name und Position des Blocks, den du anschaust.", 142, (mc, out, p) -> {
            if (p) {
                out.add("Block: Stein");
                return;
            }
            if (mc.world != null && mc.crosshairTarget instanceof BlockHitResult hit
                    && hit.getType() == HitResult.Type.BLOCK) {
                out.add("Block: " + mc.world.getBlockState(hit.getBlockPos()).getBlock().getName().getString());
                out.add(String.format(Locale.ROOT, "%d / %d / %d",
                        hit.getBlockPos().getX(), hit.getBlockPos().getY(), hit.getBlockPos().getZ()));
            }
        });
    }

    /** Geschwindigkeit in Bloecken pro Sekunde (waagerecht). */
    public static final class Speed extends TextHudModule {
        private double lastX, lastZ, speed;
        private boolean have;

        public Speed() {
            super("Geschwindigkeit", "Deine Laufgeschwindigkeit in Bloecken pro Sekunde.", false, 154);
            this.category = "Info";
        }

        @Override
        public void tick(MinecraftClient mc) {
            if (mc.player == null) {
                have = false;
                return;
            }
            double x = mc.player.getX(), z = mc.player.getZ();
            if (have) {
                speed = Math.sqrt((x - lastX) * (x - lastX) + (z - lastZ) * (z - lastZ)) * 20.0;
            }
            lastX = x;
            lastZ = z;
            have = true;
        }

        @Override
        protected void lines(MinecraftClient mc, List<String> out, boolean preview) {
            out.add(String.format(Locale.ROOT, "Speed: %.1f m/s", preview ? 4.3 : speed));
        }
    }

    /** Merkt sich den letzten Todespunkt, schreibt ihn in den Chat und zeigt ihn an. */
    public static final class DeathPoint extends TextHudModule {
        private boolean wasDead;
        private String last = "-";

        public DeathPoint() {
            super("Todespunkt", "Merkt sich, wo du gestorben bist (auch im Chat).", false, 166);
            this.category = "Info";
        }

        @Override
        public void tick(MinecraftClient mc) {
            if (mc.player == null || mc.world == null) {
                return;
            }
            boolean dead = mc.player.isDead() || mc.player.getHealth() <= 0f;
            if (dead && !wasDead) {
                last = String.format(Locale.ROOT, "%d / %d / %d (%s)", mc.player.getBlockX(), mc.player.getBlockY(),
                        mc.player.getBlockZ(), mc.world.getRegistryKey().getValue().getPath());
                mc.player.sendMessage(net.minecraft.text.Text.literal("§b[DeadSky]§r Du bist gestorben bei " + last), false);
            }
            wasDead = dead;
        }

        @Override
        protected void lines(MinecraftClient mc, List<String> out, boolean preview) {
            out.add("Tod: " + (preview ? "120 / 64 / -33 (overworld)" : last));
        }
    }

    /** Warnt in der Mitte des Bildschirms, wenn Ruestung fast kaputt ist. */
    public static final class ArmorWarning extends Module {
        private int cooldown;

        public ArmorWarning() {
            super("Ruestungs-Warnung", "Warnt, wenn ein Ruestungsteil unter 10 % Haltbarkeit faellt.", false);
            this.category = "Info";
        }

        @Override
        public void tick(MinecraftClient mc) {
            if (mc.player == null) {
                return;
            }
            if (cooldown > 0) {
                cooldown--;
                return;
            }
            net.minecraft.entity.EquipmentSlot[] slots = {net.minecraft.entity.EquipmentSlot.HEAD,
                    net.minecraft.entity.EquipmentSlot.CHEST, net.minecraft.entity.EquipmentSlot.LEGS,
                    net.minecraft.entity.EquipmentSlot.FEET};
            for (net.minecraft.entity.EquipmentSlot slot : slots) {
                net.minecraft.item.ItemStack s = mc.player.getEquippedStack(slot);
                if (!s.isEmpty() && s.isDamageable() && s.getMaxDamage() > 0
                        && (s.getMaxDamage() - s.getDamage()) < s.getMaxDamage() * 0.1) {
                    mc.inGameHud.setOverlayMessage(net.minecraft.text.Text.literal(
                            "§cAchtung: " + s.getName().getString() + " fast kaputt!"), false);
                    cooldown = 200;
                    return;
                }
            }
        }
    }
}
