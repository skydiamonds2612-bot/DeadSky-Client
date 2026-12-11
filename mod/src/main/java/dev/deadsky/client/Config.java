package dev.deadsky.client;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.reflect.TypeToken;
import net.fabricmc.loader.api.FabricLoader;

import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

/** Speichert, welche Module an sind (config/deadsky.json). */
public final class Config {
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

    private Config() {
    }

    private static Path file() {
        return FabricLoader.getInstance().getConfigDir().resolve("deadsky.json");
    }

    public static Map<String, Boolean> load() {
        try (Reader reader = Files.newBufferedReader(file())) {
            Map<String, Boolean> map = GSON.fromJson(reader, new TypeToken<Map<String, Boolean>>() {
            }.getType());
            return map != null ? map : new HashMap<>();
        } catch (Exception e) {
            return new HashMap<>();
        }
    }

    public static void save(Map<String, Boolean> map) {
        try {
            Files.createDirectories(file().getParent());
            try (Writer writer = Files.newBufferedWriter(file())) {
                GSON.toJson(map, writer);
            }
        } catch (IOException e) {
            DeadSkyClient.LOGGER.warn("Konnte deadsky.json nicht speichern", e);
        }
    }
}
