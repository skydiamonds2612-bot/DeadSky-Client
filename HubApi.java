package dev.deadsky.client.friends;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import dev.deadsky.client.DeadSkyClient;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.toast.SystemToast;
import net.minecraft.client.toast.SystemToast.Type;
import net.minecraft.server.integrated.IntegratedServer;
import net.minecraft.text.Text;
import net.minecraft.util.NetworkUtils;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Spricht mit dem DeadSky-Launcher (lokale API), der die Verbindung zum Freunde-Hub haelt. */
public final class HubApi {
    private static final String API = System.getProperty("deadsky.api", "");
    private static final String TOKEN = System.getProperty("deadsky.token", "");
    private static final boolean OFFLINE = Boolean.parseBoolean(System.getProperty("deadsky.offline", "false"));
    private static final Gson GSON = new Gson();
    private static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    private static final ExecutorService POOL = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "DeadSky-Hub");
        t.setDaemon(true);
        return t;
    });

    private static volatile JsonObject snapshot = new JsonObject();
    private static volatile int version;
    private static volatile String message = "";
    private static final Set<String> seenInvites = new HashSet<>();
    private static boolean firstPoll = true;
    private static int tickCounter;
    private static volatile boolean polling;

    private HubApi() {
    }

    public static boolean available() {
        return !API.isEmpty() && !TOKEN.isEmpty();
    }

    public static JsonObject snapshot() {
        return snapshot;
    }

    public static int version() {
        return version;
    }

    public static String message() {
        return message;
    }

    public static void setMessage(String m) {
        message = m == null ? "" : m;
        version++;
    }

    /** Alle ~3 Sekunden aus dem Client-Tick aufrufen. */
    public static void tick(MinecraftClient mc) {
        if (!available() || ++tickCounter < 60) {
            return;
        }
        tickCounter = 0;
        refresh(mc);
    }

    public static void refresh(MinecraftClient mc) {
        if (!available() || polling) {
            return;
        }
        polling = true;
        POOL.execute(() -> {
            try {
                JsonObject res = call("GET", "/api/friends", null);
                if (res != null && res.has("ok")) {
                    snapshot = res;
                    version++;
                    notifyInvites(mc, res);
                }
            } finally {
                polling = false;
            }
        });
    }

    private static void notifyInvites(MinecraftClient mc, JsonObject res) {
        JsonArray invites = res.has("invites") && res.get("invites").isJsonArray() ? res.getAsJsonArray("invites") : new JsonArray();
        for (JsonElement e : invites) {
            JsonObject inv = e.getAsJsonObject();
            String iid = inv.get("iid").getAsString();
            if (seenInvites.add(iid) && !firstPoll) {
                String from = inv.get("from").getAsString();
                String world = inv.get("world").getAsString();
                mc.execute(() -> SystemToast.add(mc.getToastManager(), Type.PERIODIC_NOTIFICATION,
                        Text.literal("DeadSky: Einladung"), Text.literal(from + " lädt dich in \"" + world + "\" ein")));
            }
        }
        firstPoll = false;
    }

    /** POST an den Launcher; Antwort wird im Hintergrund verarbeitet, danach neu geladen. */
    public static void post(String route, JsonObject body, Runnable after) {
        MinecraftClient mc = MinecraftClient.getInstance();
        POOL.execute(() -> {
            JsonObject res = call("POST", "/api/friends/" + route, body == null ? new JsonObject() : body);
            String err = null;
            if (res == null) {
                err = "Launcher nicht erreichbar.";
            } else if (res.has("ok") && !res.get("ok").getAsBoolean()) {
                err = res.has("error") ? res.get("error").getAsString() : "Fehler.";
            }
            message = err == null ? "" : err;
            version++;
            JsonObject r = res;
            mc.execute(() -> {
                if (after != null && r != null) {
                    after.run();
                }
            });
            refresh(mc);
        });
    }

    public static JsonObject obj(String k, String v) {
        JsonObject o = new JsonObject();
        o.addProperty(k, v);
        return o;
    }

    /** Welt fuer LAN oeffnen (falls noetig) und Freund einladen. */
    public static void invite(String friendId) {
        MinecraftClient mc = MinecraftClient.getInstance();
        IntegratedServer server = mc.getServer();
        if (server == null) {
            setMessage("Zum Einladen zuerst eine Einzelspieler-Welt öffnen.");
            return;
        }
        if (!server.isRemote()) {
            boolean ok = server.openToLan(mc.interactionManager.getCurrentGameMode(), false, NetworkUtils.findLocalPort());
            if (!ok) {
                setMessage("Die Welt konnte nicht für LAN geöffnet werden.");
                return;
            }
        }
        if (OFFLINE) {
            server.setOnlineMode(false);
        }
        int port = server.getServerPort();
        String world = server.getSaveProperties().getLevelName();
        JsonObject body = new JsonObject();
        body.addProperty("friend", friendId);
        body.addProperty("port", port);
        body.addProperty("world", world);
        post("invite", body, () -> setMessage("Einladung gesendet."));
    }

    private static JsonObject call(String method, String path, JsonObject body) {
        try {
            HttpRequest.Builder b = HttpRequest.newBuilder(URI.create(API + path))
                    .timeout(Duration.ofSeconds(8)).header("X-Token", TOKEN);
            if ("POST".equals(method)) {
                b.header("Content-Type", "application/json")
                        .POST(HttpRequest.BodyPublishers.ofString(GSON.toJson(body == null ? new JsonObject() : body)));
            } else {
                b.GET();
            }
            HttpResponse<String> r = HTTP.send(b.build(), HttpResponse.BodyHandlers.ofString());
            return GSON.fromJson(r.body(), JsonObject.class);
        } catch (Exception e) {
            DeadSkyClient.LOGGER.debug("Launcher-API: {}", e.toString());
            return null;
        }
    }
}
