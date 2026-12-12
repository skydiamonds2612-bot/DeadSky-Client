package dev.deadsky.client;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import net.fabricmc.loader.api.FabricLoader;

import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

/** Speichert, welche Module an sind und wo die HUD-Elemente liegen (config/deadsky.json). */
public final class Config {
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

    public static final class Data {
        public final Map<String, Boolean> enabled = new HashMap<>();
        public final Map<String, int[]> positions = new HashMap<>();
    }

    private Config() {
    }

    private static Path file() {
        return FabricLoader.getInstance().getConfigDir().resolve("deadsky.json");
    }

    public static Data load() {
        Data data = new Data();
        try (Reader reader = Files.newBufferedReader(file())) {
            JsonObject root = GSON.fromJson(reader, JsonObject.class);
            if (root == null) {
                return data;
            }
            // Altes Format: flache Liste Name -> true/false
            JsonObject modules = root.has("modules") && root.get("modules").isJsonObject()
                    ? root.getAsJsonObject("modules") : root;
            for (Map.Entry<String, JsonElement> e : modules.entrySet()) {
                if (e.getValue().isJsonPrimitive() && e.getValue().getAsJsonPrimitive().isBoolean()) {
                    data.enabled.put(e.getKey(), e.getValue().getAsBoolean());
                }
            }
            if (root.has("hud") && root.get("hud").isJsonObject()) {
                for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("hud").entrySet()) {
                    if (e.getValue().isJsonObject()) {
                        JsonObject o = e.getValue().getAsJsonObject();
                        if (o.has("x") && o.has("y")) {
                            data.positions.put(e.getKey(), new int[]{o.get("x").getAsInt(), o.get("y").getAsInt()});
                        }
                    }
                }
            }
        } catch (Exception e) {
            // keine oder kaputte Datei: Standardwerte
        }
        return data;
    }

    public static void save(Data data) {
        JsonObject root = new JsonObject();
        JsonObject modules = new JsonObject();
        data.enabled.forEach(modules::addProperty);
        root.add("modules", modules);
        JsonObject hud = new JsonObject();
        data.positions.forEach((name, p) -> {
            JsonObject o = new JsonObject();
            o.addProperty("x", p[0]);
            o.addProperty("y", p[1]);
            hud.add(name, o);
        });
        root.add("hud", hud);
        try {
            Files.createDirectories(file().getParent());
            try (Writer writer = Files.newBufferedWriter(file())) {
                GSON.toJson(root, writer);
            }
        } catch (IOException e) {
            DeadSkyClient.LOGGER.warn("Konnte deadsky.json nicht speichern", e);
        }
    }
}
