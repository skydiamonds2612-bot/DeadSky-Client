package dev.deadsky.client.ui;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import dev.deadsky.client.friends.HubApi;
import dev.deadsky.client.module.impl.RainbowGuiModule;
import dev.deadsky.client.util.Rainbow;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.Screen;
import net.minecraft.client.gui.screen.multiplayer.MultiplayerScreen;
import net.minecraft.client.gui.widget.ButtonWidget;
import net.minecraft.client.gui.widget.TextFieldWidget;
import net.minecraft.text.Text;

import java.util.ArrayList;
import java.util.List;

/** Freundesliste: Freunde hinzufuegen, in die eigene Welt einladen, Einladungen annehmen. */
public class FriendsScreen extends Screen {
    private final Screen parent;
    private TextFieldWidget codeField;
    private int shownVersion = -1;
    private int page;
    private final List<String> lines = new ArrayList<>();
    private int lineY;

    public FriendsScreen(Screen parent) {
        super(Text.literal("DeadSky Freunde"));
        this.parent = parent;
    }

    @Override
    protected void init() {
        HubApi.refresh(MinecraftClient.getInstance());
        build();
    }

    private static String str(JsonObject o, String k) {
        return o.has(k) && !o.get(k).isJsonNull() ? o.get(k).getAsString() : "";
    }

    private static JsonArray arr(JsonObject o, String k) {
        return o.has(k) && o.get(k).isJsonArray() ? o.getAsJsonArray(k) : new JsonArray();
    }

    private void build() {
        clearChildren();
        lines.clear();
        shownVersion = HubApi.version();
        JsonObject s = HubApi.snapshot();
        int left = width / 2 - 150;
        int y = 36;

        if (!HubApi.available()) {
            lines.add("Bitte den DeadSky-Launcher zum Starten benutzen.");
        } else if (!s.has("configured") || !s.get("configured").getAsBoolean()) {
            lines.add("Kein Hub eingetragen. Im Launcher unter Freunde die Hub-Adresse setzen.");
        } else if (!s.get("connected").getAsBoolean()) {
            lines.add("Nicht mit dem Hub verbunden: " + str(s, "error"));
        }

        if (s.has("me") && s.get("me").isJsonObject()) {
            JsonObject me = s.getAsJsonObject("me");
            String code = str(me, "code");
            lines.add("Dein Freundescode: " + code);
            addDrawableChild(ButtonWidget.builder(Text.literal("Kopieren"), b ->
                    MinecraftClient.getInstance().keyboard.setClipboard(code)).dimensions(left + 230, y + 16, 70, 18).build());
        }
        y += 40;

        codeField = new TextFieldWidget(textRenderer, left, y, 220, 18, Text.literal("Code"));
        codeField.setMaxLength(32);
        addDrawableChild(codeField);
        addDrawableChild(ButtonWidget.builder(Text.literal("Hinzufügen"), b -> {
            String c = codeField.getText().trim();
            if (!c.isEmpty()) {
                HubApi.post("add", HubApi.obj("code", c), () -> codeField.setText(""));
            }
        }).dimensions(left + 230, y, 70, 18).build());
        y += 26;

        List<Row> rows = new ArrayList<>();
        for (JsonElement e : arr(s, "invites")) {
            JsonObject o = e.getAsJsonObject();
            String iid = str(o, "iid");
            rows.add(new Row(str(o, "from") + " lädt dich ein: " + str(o, "world"), "Beitreten", null,
                    () -> join(iid), "Ablehnen", () -> HubApi.post("dismiss", HubApi.obj("iid", iid), null)));
        }
        for (JsonElement e : arr(s, "incoming")) {
            JsonObject o = e.getAsJsonObject();
            String id = str(o, "id");
            rows.add(new Row("Anfrage von " + str(o, "name"), "Annehmen", null,
                    () -> HubApi.post("accept", HubApi.obj("id", id), null), "Ablehnen",
                    () -> HubApi.post("decline", HubApi.obj("id", id), null)));
        }
        for (JsonElement e : arr(s, "friends")) {
            JsonObject o = e.getAsJsonObject();
            String id = str(o, "id");
            boolean online = o.has("online") && o.get("online").getAsBoolean();
            String world = str(o, "world");
            String label = (online ? "§a●§r " : "§7● ") + str(o, "name")
                    + (world.isEmpty() ? "" : " §8(" + world + ")");
            rows.add(new Row(label, "Einladen", online ? Boolean.TRUE : Boolean.FALSE,
                    () -> HubApi.invite(id), "Entfernen", () -> HubApi.post("remove", HubApi.obj("id", id), null)));
        }

        int perPage = Math.max(1, (height - y - 50) / 22);
        int pages = Math.max(1, (rows.size() + perPage - 1) / perPage);
        page = Math.max(0, Math.min(page, pages - 1));
        lineY = y;
        for (int i = page * perPage; i < Math.min(rows.size(), (page + 1) * perPage); i++) {
            Row r = rows.get(i);
            final int ry = y;
            lines.add("@" + ry + "|" + r.label);
            addDrawableChild(ButtonWidget.builder(Text.literal(r.main), b -> r.mainAction.run())
                    .dimensions(left + 160, ry, 65, 18).build()).active = r.enabled == null || r.enabled;
            addDrawableChild(ButtonWidget.builder(Text.literal(r.second), b -> r.secondAction.run())
                    .dimensions(left + 230, ry, 70, 18).build());
            y += 22;
        }
        if (rows.isEmpty()) {
            lines.add("@" + y + "|§7Noch keine Freunde – gib oben den Code eines Freundes ein.");
        }
        if (pages > 1) {
            addDrawableChild(ButtonWidget.builder(Text.literal("<"), b -> { page--; build(); })
                    .dimensions(left, height - 44, 20, 18).build()).active = page > 0;
            addDrawableChild(ButtonWidget.builder(Text.literal(">"), b -> { page++; build(); })
                    .dimensions(left + 280, height - 44, 20, 18).build()).active = page < pages - 1;
        }
        addDrawableChild(ButtonWidget.builder(Text.literal("Zurück"), b -> close())
                .dimensions(width / 2 - 50, height - 24, 100, 18).build());
    }

    private void join(String iid) {
        MinecraftClient mc = MinecraftClient.getInstance();
        if (mc.world != null) {
            HubApi.setMessage("Zum Beitreten zuerst die aktuelle Welt verlassen.");
            return;
        }
        HubApi.post("join", HubApi.obj("iid", iid), () ->
                mc.setScreen(new MultiplayerScreen(parent instanceof MultiplayerScreen ? new net.minecraft.client.gui.screen.TitleScreen() : parent)));
    }

    @Override
    public void tick() {
        if (shownVersion != HubApi.version()) {
            String keep = codeField == null ? "" : codeField.getText();
            build();
            if (codeField != null) {
                codeField.setText(keep);
            }
        }
    }

    @Override
    public void render(DrawContext ctx, int mouseX, int mouseY, float delta) {
        super.render(ctx, mouseX, mouseY, delta);
        int left = width / 2 - 150;
        Text title = RainbowGuiModule.active ? Rainbow.text("DeadSky Freunde") : Text.literal("§bDeadSky§r Freunde");
        ctx.drawCenteredTextWithShadow(textRenderer, title, width / 2, 12, 0xFFFFFFFF);
        int y = 36;
        for (String l : lines) {
            if (l.startsWith("@")) {
                int bar = l.indexOf('|');
                ctx.drawTextWithShadow(textRenderer, l.substring(bar + 1), left, Integer.parseInt(l.substring(1, bar)) + 5, 0xFFFFFFFF);
            } else {
                ctx.drawTextWithShadow(textRenderer, l, left, y + 5, 0xFFDDDDDD);
                y += 12;
            }
        }
        if (codeField != null && codeField.getText().isEmpty() && !codeField.isFocused()) {
            ctx.drawTextWithShadow(textRenderer, "Freundescode eingeben", codeField.getX() + 4, codeField.getY() + 5, 0xFF777777);
        }
        String m = HubApi.message();
        if (!m.isEmpty()) {
            ctx.drawCenteredTextWithShadow(textRenderer, m, width / 2, height - 38, 0xFFFF8888);
        }
    }

    @Override
    public void close() {
        MinecraftClient.getInstance().setScreen(parent);
    }

    private record Row(String label, String main, Boolean enabled, Runnable mainAction, String second, Runnable secondAction) {
    }
}
