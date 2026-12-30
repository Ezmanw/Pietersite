package org.pietersite.remote

import android.net.Uri
import android.util.Base64
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.SecureRandom
import java.util.zip.Deflater
import java.util.zip.Inflater
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

private const val FLAGS = Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP
fun b64(b: ByteArray): String = Base64.encodeToString(b, FLAGS)
fun unb64(s: String): ByteArray = Base64.decode(s, FLAGS)

fun deflate(b: ByteArray): ByteArray {
    val z = Deflater(9).apply { setInput(b); finish() }
    val out = ByteArrayOutputStream(); val buf = ByteArray(4096)
    while (!z.finished()) out.write(buf, 0, z.deflate(buf))
    z.end(); return out.toByteArray()
}

fun inflate(b: ByteArray, limit: Int = 4 shl 20): ByteArray {
    val z = Inflater().apply { setInput(b) }
    val out = ByteArrayOutputStream(); val buf = ByteArray(8192)
    try {
        while (!z.finished()) {
            val n = z.inflate(buf)
            if (n == 0 && (z.needsInput() || z.needsDictionary())) throw IOException("cut short")
            out.write(buf, 0, n)
            if (out.size() > limit) throw IOException("too big")
        }
    } finally { z.end() }
    return out.toByteArray()
}

/** The same mailbox and encryption as remote.py on the Legion: "in" goes to it, "out" comes from it. */
class Mail(val server: String, val topic: String, val key: String) {
    private fun cipher(mode: Int, nonce: ByteArray, way: String) = Cipher.getInstance("AES/GCM/NoPadding").apply {
        init(mode, SecretKeySpec(unb64(key), "AES"), GCMParameterSpec(128, nonce)); updateAAD("pr1:$way".toByteArray())
    }
    private fun seal(o: JSONObject): String {
        val n = ByteArray(12).also { SecureRandom().nextBytes(it) }
        return b64(n + cipher(Cipher.ENCRYPT_MODE, n, "in").doFinal(deflate(o.toString().toByteArray())))
    }
    private fun unseal(s: String): JSONObject {
        val raw = unb64(s)
        return JSONObject(String(inflate(cipher(Cipher.DECRYPT_MODE, raw.copyOf(12), "out").doFinal(raw, 12, raw.size - 12))))
    }

    fun send(o: JSONObject) {
        val c = URL("$server/$topic-in").openConnection() as HttpURLConnection
        try {
            c.requestMethod = "POST"; c.connectTimeout = 15000; c.readTimeout = 15000; c.doOutput = true
            c.outputStream.use { it.write(seal(o).toByteArray()) }
            if (c.responseCode != 200) throw IOException("The mailbox answered ${c.responseCode}")
        } finally { c.disconnect() }
    }

    /** Reads messages after [since]. With [stay] it holds the line open until it drops or [opened]'s connection is closed. */
    fun read(since: String, stay: Boolean, opened: (HttpURLConnection) -> Unit = {}, each: (id: String, JSONObject) -> Unit) {
        val c = URL("$server/$topic-out/json?since=$since" + if (stay) "" else "&poll=1").openConnection() as HttpURLConnection
        opened(c)
        try {
            c.connectTimeout = 15000; c.readTimeout = 60000          // ntfy says something every 45 seconds
            if (c.responseCode != 200) throw IOException("The mailbox answered ${c.responseCode}")
            c.inputStream.bufferedReader().forEachLine { line ->
                val e = JSONObject(line)
                if (e.optString("event") == "message") {
                    // Anything we can't open isn't from the Legion.
                    val m = try { unseal(e.getString("message")) } catch (_: Exception) { null }
                    if (m != null) each(e.getString("id"), m)
                }
            }
        } finally { c.disconnect() }
    }

    companion object {
        /** From the code on the Legion's screen, or null if it's something else. */
        fun from(text: String?): Mail? = try {
            val u = Uri.parse(text!!.trim())
            val m = Mail(u.getQueryParameter("s")!!.trimEnd('/'), u.getQueryParameter("t")!!, u.getQueryParameter("k")!!)
            m.takeIf { u.scheme == "pietersite" && u.host == "pair" && it.server.startsWith("http") && it.topic.matches(Regex("\\w{4,64}")) && unb64(it.key).size == 32 }
        } catch (_: Exception) { null }
    }
}
