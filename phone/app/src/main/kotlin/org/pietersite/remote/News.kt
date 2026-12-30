package org.pietersite.remote

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.concurrent.TimeUnit

/** While something is being installed, looks every 15 minutes and says when it's ready. */
class News(c: Context, p: WorkerParameters) : CoroutineWorker(c, p) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val l = Legion.get(applicationContext)
        try { l.listen(stay = false) { tell(applicationContext, it) } } catch (_: Exception) { return@withContext Result.success() }
        if (!l.busy) WorkManager.getInstance(applicationContext).cancelUniqueWork("news")
        Result.success()
    }
    companion object {
        fun watch(c: Context) {
            val r = PeriodicWorkRequestBuilder<News>(15, TimeUnit.MINUTES).setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).build()
            WorkManager.getInstance(c).enqueueUniquePeriodicWork("news", ExistingPeriodicWorkPolicy.KEEP, r)
        }
        private fun tell(c: Context, j: Job) {
            if (Build.VERSION.SDK_INT >= 33 && c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
            val m = c.getSystemService(NotificationManager::class.java)
            m.createNotificationChannel(NotificationChannel("installs", "Installs", NotificationManager.IMPORTANCE_DEFAULT))
            val open = PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
            m.notify(j.id.hashCode(), Notification.Builder(c, "installs").setSmallIcon(R.drawable.stone).setContentIntent(open).setAutoCancel(true)
                .setContentTitle(if (j.state == "done") "${j.app.name} is ready" else "${j.app.name} didn't install")
                .setContentText(if (j.state == "done") "Installed on your Legion" else j.note).build())
        }
    }
}
