package org.pietersite.remote

import android.Manifest
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.text.format.DateUtils
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import coil.compose.AsyncImage
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection

val Navy = Color(0xff0a101c); val Slab = Color(0xff151e30); val Orange = Color(0xffcc3616)
val Ink = Color(0xfff2ede6); val Dim = Color(0xff97a3b8)
val Overpass = FontFamily(Font(R.font.overpass_regular), Font(R.font.overpass_bold, FontWeight.Bold), Font(R.font.overpass_black, FontWeight.Black))

/** The look: a slab of stone cut at a slant. */
class Slant(private val cut: Dp) : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val c = with(density) { cut.toPx() }
        return Outline.Generic(Path().apply { moveTo(c, 0f); lineTo(size.width, 0f); lineTo(size.width - c, size.height); lineTo(0f, size.height); close() })
    }
}

@Composable fun T(text: String, m: Modifier = Modifier, size: Int = 16, color: Color = Ink, weight: FontWeight = FontWeight.Normal, lines: Int = Int.MAX_VALUE) =
    BasicText(text, m, TextStyle(color = color, fontSize = size.sp, fontFamily = Overpass, fontWeight = weight, lineHeight = (size * 1.35).sp), maxLines = lines, overflow = TextOverflow.Ellipsis)

@Composable fun Btn(text: String, m: Modifier = Modifier, main: Boolean = true, on: Boolean = true, go: () -> Unit) =
    Box(m.heightIn(min = 52.dp).clip(Slant(14.dp)).background(if (main && on) Orange else Slab).clickable(on, role = Role.Button, onClick = go).padding(horizontal = 30.dp, vertical = 12.dp), Alignment.Center) {
        T(text, size = 17, weight = FontWeight.Bold, color = if (on) Ink else Dim)
    }

@Composable fun Field(value: String, hint: String, m: Modifier = Modifier, change: (String) -> Unit) {
    val focus = LocalFocusManager.current
    BasicTextField(value, change, m.fillMaxWidth(), singleLine = true, textStyle = TextStyle(color = Ink, fontSize = 17.sp, fontFamily = Overpass), cursorBrush = SolidColor(Orange),
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false), keyboardActions = KeyboardActions { focus.clearFocus() },
        decorationBox = { inner -> Box(Modifier.background(Slab).padding(horizontal = 16.dp, vertical = 15.dp)) { if (value.isEmpty()) T(hint, size = 17, color = Dim); inner() } })
}

class MainActivity : ComponentActivity() {
    private var link by mutableStateOf<String?>(null)
    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        enableEdgeToEdge(SystemBarStyle.dark(0), SystemBarStyle.dark(0))
        if (saved == null) link = intent?.dataString
        val legion = Legion.get(this)
        setContent {
            Box(Modifier.fillMaxSize().background(Navy).safeDrawingPadding()) {
                val l = link
                when {
                    // A link from anywhere can open this screen, so it always asks first.
                    l != null && Mail.from(l) != null -> Ask("Pair with this Legion?", "Only do this with a code you just opened on your own Legion." + if (legion.mail != null) " It replaces the one you have now." else "",
                        "Pair", { link = null }) { legion.pair(l); link = null }
                    legion.mail == null -> Pair { link = it }
                    else -> Home(legion)
                }
            }
        }
    }
    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); intent.dataString?.let { link = it } }
}

@Composable fun Ask(title: String, text: String, yes: String, no: () -> Unit, go: () -> Unit) {
    BackHandler(onBack = no)
    Column(Modifier.fillMaxSize().padding(24.dp), Arrangement.Center) {
        T(title, size = 28, weight = FontWeight.Black); Spacer(Modifier.height(10.dp)); T(text, color = Dim); Spacer(Modifier.height(28.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) { Btn(yes, go = go); Btn("Cancel", main = false, go = no) }
    }
}

@Composable fun Pair(got: (String) -> Unit) {
    var typed by rememberSaveable { mutableStateOf("") }; var wrong by remember { mutableStateOf(false) }
    fun use(s: String) { if (Mail.from(s) != null) got(s) else wrong = true }
    val scan = rememberLauncherForActivityResult(ScanContract()) { r -> r.contents?.let { use(it) } }
    Column(Modifier.fillMaxSize().padding(24.dp), Arrangement.Center) {
        Image(painterResource(R.drawable.stone), null, Modifier.size(96.dp)); Spacer(Modifier.height(20.dp))
        T("Connect your Legion", size = 30, weight = FontWeight.Black); Spacer(Modifier.height(10.dp))
        T("On the Legion's desktop, open Pair Phone. Then scan the code it shows.", color = Dim); Spacer(Modifier.height(28.dp))
        Btn("Scan the code") { wrong = false; scan.launch(ScanOptions().setDesiredBarcodeFormats(ScanOptions.QR_CODE).setBeepEnabled(false).setPrompt("")) }
        Spacer(Modifier.height(36.dp)); T("Or paste the link from under the code", size = 14, color = Dim); Spacer(Modifier.height(8.dp))
        Field(typed, "pietersite://pair") { typed = it; wrong = false; if (Mail.from(it) != null) got(it) }
        if (wrong) { Spacer(Modifier.height(12.dp)); T("That isn't a Pietersite code.", color = Orange, weight = FontWeight.Bold) }
    }
}

@Composable fun Home(legion: Legion) {
    val scope = rememberCoroutineScope(); val owner = LocalLifecycleOwner.current; val c = androidx.compose.ui.platform.LocalContext.current
    var opened by remember { mutableLongStateOf(0L) }; var trouble by remember { mutableStateOf<String?>(null) }
    var apps by rememberSaveable { mutableStateOf(false) }; var words by rememberSaveable { mutableStateOf("") }
    var pick by remember { mutableStateOf<App?>(null) }; var forget by remember { mutableStateOf(false) }
    val allow = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {}
    fun online(what: () -> Unit) = scope.launch {
        try { withContext(Dispatchers.IO) { what() }; trouble = null }
        catch (e: CancellationException) { throw e }
        catch (e: Exception) { trouble = "Couldn't reach the internet. Nothing was sent." }
    }
    LaunchedEffect(legion.mail) {
        owner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            opened = System.currentTimeMillis() / 1000
            launch { try { withContext(Dispatchers.IO) { legion.hello() } } catch (e: CancellationException) { throw e } catch (_: Exception) {} }
            if (legion.busy) News.watch(c)
            while (true) {
                var line: HttpURLConnection? = null
                val closer = launch { try { awaitCancellation() } finally { Thread { line?.disconnect() }.start() } }
                try { runInterruptible(Dispatchers.IO) { legion.listen(stay = true, { line = it }) }; trouble = null }
                catch (e: CancellationException) { throw e } catch (_: Exception) {}
                closer.cancel(); delay(3000)
            }
        }
    }
    val p = pick
    if (forget) return Ask("Disconnect this Legion?", "To stop it listening to this phone as well, run pietersite-remote unpair on it.", "Disconnect", { forget = false }) { forget = false; legion.forget() }
    if (p != null) return Confirm(p, legion.status.every, { pick = null }) {
        pick = null; words = ""
        if (Build.VERSION.SDK_INT >= 33) allow.launch(Manifest.permission.POST_NOTIFICATIONS)
        online { legion.install(p); News.watch(c) }
    }

    var hits by remember { mutableStateOf(emptyList<App>()) }; var looking by remember { mutableStateOf(false) }
    LaunchedEffect(apps, words) {
        hits = emptyList(); if (!apps || words.isBlank()) { looking = false; return@LaunchedEffect }
        looking = true; delay(400)
        try { hits = withContext(Dispatchers.IO) { flathub(words.trim()) }; trouble = null } catch (e: CancellationException) { throw e } catch (_: Exception) { trouble = "Couldn't reach Flathub." }
        looking = false
    }
    val shown = if (apps) hits else legion.games.filter { it.name.contains(words.trim(), true) }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(20.dp, 16.dp, 20.dp, 40.dp)) {
        item {
            val s = legion.status; val awake = s.at >= opened - 1 && opened > 0
            Row(verticalAlignment = Alignment.CenterVertically) {
                Image(painterResource(R.drawable.stone), null, Modifier.size(44.dp)); Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    T("Your Legion", size = 22, weight = FontWeight.Black)
                    T(when {
                        awake -> "Awake, battery ${s.battery}%" + if (s.plugged) ", charging" else ""
                        s.at == 0L -> "Hasn't answered yet"
                        else -> "Asleep or off. Last heard from " + DateUtils.getRelativeTimeSpanString(s.at * 1000).toString().replaceFirstChar { it.lowercase() }
                    }, size = 14, color = Dim)
                }
                Box(Modifier.size(48.dp).clickable(role = Role.Button) { forget = true }.semantics { contentDescription = "Disconnect" }, Alignment.Center) { T("✕", color = Dim, size = 18) }
            }
            trouble?.let { Spacer(Modifier.height(12.dp)); T(it, color = Orange, weight = FontWeight.Bold) }
            Spacer(Modifier.height(20.dp))
        }
        items(legion.jobs.take(6), key = { "job" + it.id }) { j -> JobRow(j, legion.status.every) { online { legion.cancel(j) } } }
        item {
            if (legion.jobs.isNotEmpty()) Spacer(Modifier.height(20.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                Btn("Steam", Modifier.weight(1f), main = !apps) { apps = false }; Btn("Other apps", Modifier.weight(1f), main = apps) { apps = true }
            }
            Spacer(Modifier.height(12.dp))
            Field(words, if (apps) "Search Flathub" else "Search your games") { words = it }
            Spacer(Modifier.height(8.dp))
            if (shown.isEmpty()) T(when {
                looking -> "Searching"
                apps && words.isBlank() -> "Apps, emulators and games that aren't on Steam. They come from Flathub and are added to Steam once installed."
                apps || words.isNotBlank() -> "Nothing by that name."
                else -> "Your games show up here once the Legion is awake with Steam open."
            }, Modifier.padding(vertical = 16.dp), color = Dim)
        }
        items(shown, key = { it.kind + it.id }) { a -> AppRow(a) { pick = a } }
    }
}

@Composable fun Picture(a: App, m: Modifier) = Box(m.background(Slab)) {
    if (a.picture.isNotEmpty()) AsyncImage(a.picture, null, Modifier.fillMaxSize(), contentScale = if (a.kind == "steam") ContentScale.Crop else ContentScale.Fit)
}

@Composable fun AppRow(a: App, go: () -> Unit) =
    Row(Modifier.fillMaxWidth().clickable(!a.installed, role = Role.Button, onClick = go).padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (a.kind == "steam") Picture(a, Modifier.size(107.dp, 50.dp).clip(Slant(8.dp))) else Picture(a, Modifier.size(50.dp))
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            T(a.name, lines = 2, color = if (a.installed) Dim else Ink, weight = FontWeight.Bold)
            if (a.installed) T("Installed", size = 13, color = Dim) else if (a.about.isNotEmpty()) T(a.about, size = 13, color = Dim, lines = 1)
        }
    }

@Composable fun JobRow(j: Job, every: Int, cancel: () -> Unit) = Column(Modifier.fillMaxWidth().padding(bottom = 8.dp).background(Slab)) {
    Row(Modifier.padding(16.dp, 10.dp, 6.dp, 10.dp).heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            T(j.app.name, weight = FontWeight.Bold, lines = 1)
            T(when (j.state) {
                "sent" -> "Sent. Starts within $every minutes if the Legion is asleep"
                "waiting" -> j.note.ifEmpty { "The Legion has it and is about to start" }
                "downloading" -> if (j.percent > 0) "Downloading, ${j.percent}%" else "Downloading"
                "done" -> if (j.note.isEmpty()) "Installed" else j.note
                else -> j.note.ifEmpty { "Didn't install" }
            }, size = 14, color = if (j.state == "failed") Color(0xffff8a6b) else Dim)
        }
        if (j.state == "sent" || j.state == "waiting") Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = cancel).padding(horizontal = 12.dp), Alignment.Center) { T("Cancel", size = 14, weight = FontWeight.Bold) }
    }
    if (j.state == "downloading") Box(Modifier.fillMaxWidth(maxOf(.02f, j.percent / 100f)).height(3.dp).background(Orange))
}

@Composable fun Confirm(a: App, every: Int, no: () -> Unit, go: () -> Unit) {
    BackHandler(onBack = no)
    Column(Modifier.fillMaxSize().padding(24.dp), Arrangement.Center) {
        if (a.kind == "steam") Picture(a, Modifier.fillMaxWidth().aspectRatio(460f / 215f).clip(Slant(22.dp))) else Picture(a, Modifier.size(110.dp))
        Spacer(Modifier.height(24.dp)); T(a.name, size = 28, weight = FontWeight.Black)
        if (a.about.isNotEmpty()) { Spacer(Modifier.height(6.dp)); T(a.about, color = Dim) }
        Spacer(Modifier.height(10.dp)); T("It starts right away if the Legion is awake, or within $every minutes if it's asleep.", color = Dim)
        Spacer(Modifier.height(28.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) { Btn("Install", go = go); Btn("Cancel", main = false, go = no) }
    }
}
