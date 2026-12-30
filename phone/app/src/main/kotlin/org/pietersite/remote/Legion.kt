package org.pietersite.remote

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

data class App(val kind: String, val id: String, val name: String, val installed: Boolean = false, val about: String = "", val picture: String = "")
data class Job(val id: String, val app: App, val state: String, val note: String, val percent: Int)
data class Status(val at: Long = 0, val battery: Int = 0, val plugged: Boolean = false, val every: Int = 10, val from: Int = 0, val to: Int = 0, val wakes: Boolean = true) {
    /** When an install would start if the Legion is asleep now. It doesn't wake itself in its quiet hours. */
    fun start(): String {
        if (!wakes) return "when you next wake it"
        val h = java.util.Calendar.getInstance().get(java.util.Calendar.HOUR_OF_DAY)
        val quiet = if (from <= to) h in from until to else h >= from || h < to
        return if (quiet) "after $to:00" else "within $every minutes"
    }
}

fun picture(steamId: String) = "https://cdn.cloudflare.steamstatic.com/steam/apps/$steamId/header.jpg"

/** What this phone knows about the Legion, kept between starts. */
class Legion private constructor(c: Context) {
    private val prefs = c.getSharedPreferences("legion", Context.MODE_PRIVATE)
    var mail by mutableStateOf(Mail.from(prefs.getString("pair", null))); private set
    var games by mutableStateOf(emptyList<App>()); private set
    var jobs by mutableStateOf(emptyList<Job>()); private set
    var status by mutableStateOf(Status()); private set
    private var state = JSONObject(prefs.getString("state", "{}")!!)
    private var sent = JSONArray(prefs.getString("sent", "[]")!!)         // asked for, but the Legion hasn't said it got them
    private val parts = HashMap<String, Array<String?>>()

    init { readGames(prefs.getString("games", null)); rebuild() }

    fun pair(link: String): Boolean {
        val m = Mail.from(link) ?: return false
        prefs.edit().clear().putString("pair", link.trim()).apply()
        synchronized(this) { parts.clear(); state = JSONObject(); sent = JSONArray(); games = emptyList(); rebuild() }
        mail = m; return true
    }
    fun forget() { prefs.edit().clear().apply(); synchronized(this) { state = JSONObject(); sent = JSONArray(); games = emptyList(); rebuild() }; mail = null }

    private fun ask(what: String) = JSONObject().put("id", UUID.randomUUID().toString()).put("at", System.currentTimeMillis() / 1000).put("do", what)

    /** Say hello, and repeat what the Legion may have missed: the mailbox forgets things after 12 hours. */
    fun hello() {
        val m = mail ?: return; val now = System.currentTimeMillis() / 1000
        val late = synchronized(this) { (0 until sent.length()).map { sent.getJSONObject(it) }.filter { now - it.getLong("at") > 11 * 3600 }.onEach { it.put("at", now) } }
        late.forEach { m.send(it) }; if (late.isNotEmpty()) keep()
        if (games.isEmpty()) m.send(ask("list"))
        m.send(ask("state"))
    }
    fun install(a: App) {
        val m = mail ?: return
        val o = ask("install").put("kind", a.kind).put("app", a.id).put("name", a.name)
        m.send(o); synchronized(this) { sent.put(o); rebuild() }; keep()
    }
    fun cancel(j: Job) {
        val m = mail ?: return
        m.send(ask("cancel").put("job", j.id))
        synchronized(this) {
            sent = JSONArray((0 until sent.length()).map { sent.getJSONObject(it) }.filter { it.getString("id") != j.id })
            state.optJSONArray("jobs")?.let { a -> state.put("jobs", JSONArray((0 until a.length()).map { a.getJSONObject(it) }.filter { it.getString("id") != j.id })) }
            rebuild()
        }; keep()
    }

    /** Returns installs that finished or failed since we last looked. */
    fun listen(stay: Boolean, opened: (HttpURLConnection) -> Unit = {}, news: (Job) -> Unit = {}) {
        val m = mail ?: return
        m.read(prefs.getString("last", "all")!!, stay, opened) { id, o ->
            if (m !== mail) return@read
            val before = jobs.associate { it.id to it.state }
            synchronized(this) {
                when (o.optString("type")) {
                    "state" -> if (o.getLong("at") >= state.optLong("at")) {
                        state = o
                        val known = o.getJSONArray("jobs").let { a -> (0 until a.length()).map { a.getJSONObject(it).getString("id") } }.toSet()
                        sent = JSONArray((0 until sent.length()).map { sent.getJSONObject(it) }.filter { it.getString("id") !in known })
                        rebuild()
                    }
                    "games" -> {
                        val p = parts.getOrPut(o.getString("v")) { arrayOfNulls(o.getInt("parts").coerceIn(1, 200)) }
                        o.getInt("part").let { if (it in p.indices) p[it] = o.getString("data") }
                        if (p.all { it != null }) { val text = p.joinToString(""); parts.clear(); readGames(text); prefs.edit().putString("games", text).apply() }
                    }
                }
            }
            keep(); prefs.edit().putString("last", id).apply()
            jobs.filter { it.state in listOf("done", "failed") && before[it.id] in listOf("sent", "waiting", "downloading") }.forEach(news)
        }
    }
    val busy get() = jobs.any { it.state in listOf("sent", "waiting", "downloading") }

    private fun keep() = synchronized(this) { prefs.edit().putString("state", state.toString()).putString("sent", sent.toString()).apply() }
    private fun readGames(text: String?) {
        games = try {
            val a = JSONArray(String(inflate(unb64(text!!))))
            (0 until a.length()).map { a.getJSONArray(it) }.map { val id = it.get(0).toString(); App("steam", id, it.getString(1), it.getInt(2) == 1, picture = picture(id)) }
        } catch (_: Exception) { return }
    }
    private fun rebuild() {
        fun app(o: JSONObject) = App(o.getString("kind"), o.getString("app"), o.getString("name"), picture = if (o.getString("kind") == "steam") picture(o.getString("app")) else "")
        val a = state.optJSONArray("jobs") ?: JSONArray()
        jobs = (0 until sent.length()).map { sent.getJSONObject(it) }.map { Job(it.getString("id"), app(it), "sent", "", 0) }.reversed() +
            (0 until a.length()).map { a.getJSONObject(it) }.map { Job(it.getString("id"), app(it), it.getString("state"), it.optString("note"), it.optInt("pct")) }.reversed()
        status = Status(state.optLong("at"), state.optInt("battery"), state.optBoolean("plugged"), state.optInt("every", 10), state.optJSONArray("quiet")?.optInt(0) ?: 0, state.optJSONArray("quiet")?.optInt(1) ?: 0, state.optBoolean("wake", true))
    }

    companion object {
        @Volatile private var one: Legion? = null
        fun get(c: Context) = one ?: synchronized(this) { one ?: Legion(c.applicationContext).also { one = it } }
    }
}

/** Apps that aren't on Steam come from Flathub. */
fun flathub(words: String): List<App> {
    val c = URL("https://flathub.org/api/v2/search").openConnection() as HttpURLConnection
    try {
        c.requestMethod = "POST"; c.connectTimeout = 15000; c.readTimeout = 15000; c.doOutput = true
        c.setRequestProperty("Content-Type", "application/json")
        c.outputStream.use { it.write(JSONObject().put("query", words).toString().toByteArray()) }
        val hits = JSONObject(c.inputStream.bufferedReader().readText()).getJSONArray("hits")
        return (0 until hits.length()).map { hits.getJSONObject(it) }.map {
            App("flatpak", it.optString("app_id").ifEmpty { it.getString("id").replace('_', '.') }, it.getString("name"), about = it.optString("summary"), picture = it.optString("icon"))
        }
    } finally { c.disconnect() }
}
