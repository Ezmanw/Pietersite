// One panel along the bottom, tall enough for thumbs.
var p = new Panel;
p.location = "bottom"; p.height = 52; p.floating = false;
var menu = p.addWidget("org.kde.plasma.kickoff");
menu.currentConfigGroup = ["General"]; menu.writeConfig("icon", "pietersite");
var tasks = p.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", ["applications:pietersite-game-mode.desktop", "applications:steam.desktop", "applications:org.kde.dolphin.desktop", "applications:firefox-esr.desktop", "applications:org.kde.discover.desktop"]);
p.addWidget("org.kde.plasma.marginsseparator");
p.addWidget("org.kde.plasma.systemtray");
p.addWidget("org.kde.plasma.digitalclock");
var ds = desktopsForActivity(currentActivity());
for (var i = 0; i < ds.length; i++) {
  ds[i].wallpaperPlugin = "org.kde.image";
  ds[i].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
  ds[i].writeConfig("Image", "file:///usr/share/wallpapers/Pietersite/");
}
