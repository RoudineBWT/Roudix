{ lib, pkgs, osConfig, ... }:
let
  rc  = osConfig.roudix;
  cfg = rc.defaultApps;

  # Small-apps bundle of the desktop integration (gnome-text-editor + loupe, or
  # kate + gwenview). Shared with the compositor modules.
  integration = import ../desktop/_integration-apps.nix { inherit pkgs osConfig; };

  # ── .desktop file of each choice ───────────────────────────────────────
  # Browsers: `roudix.browsers` ids differ from the .desktop file names. An id
  # that is not listed falls back to "<id>.desktop".
  browserDesktops = {
    brave              = "brave-browser.desktop";
    brave-beta         = "brave-browser-beta.desktop";
    brave-nightly      = "brave-browser-nightly.desktop";
    ardia-nightly      = "ardia.desktop";
    vivaldi            = "vivaldi-stable.desktop";
    vivaldi-snapshot   = "vivaldi-snapshot.desktop";
    chromium           = "chromium-browser.desktop";
    ungoogled-chromium = "chromium-browser.desktop";
    google-chrome      = "google-chrome.desktop";
    microsoft-edge     = "microsoft-edge.desktop";
    firefox            = "firefox.desktop";
    librewolf          = "librewolf.desktop";
  };
  browserDesktop = id:
    if id == "zen" then "zen-${rc.zen.variant}.desktop"
    else browserDesktops.${id} or "${id}.desktop";

  browserId =
    if cfg.browser != null then cfg.browser
    else if rc.browser.default != null then rc.browser.default
    else if rc.zen.enable then "zen"
    else null;

  fileManagerDesktop = {
    nautilus     = "org.gnome.Nautilus.desktop";
    dolphin      = "org.kde.dolphin.desktop";
    nemo         = "nemo.desktop";
    thunar       = "thunar.desktop";
    pcmanfm-qt   = "pcmanfm-qt.desktop";
    luciole      = "luciole.desktop";
    dux-files    = "dev.duxlabs.files.desktop";
  }.${rc.fileManager} or null;

  videoDesktop = {
    clapper   = "com.github.rafostar.Clapper.desktop";
    mpv       = "mpv.desktop";
    celluloid = "io.github.celluloid_player.Celluloid.desktop";
    vlc       = "vlc.desktop";
  }.${rc.videoPlayer} or null;

  mailDesktop = {
    thunderbird = "thunderbird.desktop";
    betterbird  = "eu.betterbird.Betterbird.desktop";
    geary       = "org.gnome.Geary.desktop";
  }.${rc.mailClient} or null;

  torrentDesktop = {
    qbittorrent = "org.qbittorrent.qBittorrent.desktop";
    fragments   = "de.haeckerfelix.Fragments.desktop";
    deluge      = "deluge.desktop";
  }.${rc.torrentClient} or null;

  codeEditorDesktop = {
    vscode = "code.desktop";
    zed    = "dev.zed.Zed.desktop";
    neovim = "nvim.desktop";
  }.${rc.editor} or null;

  textEditorDesktop =
    if cfg.textEditor == "code-editor" && codeEditorDesktop != null then codeEditorDesktop
    else if integration.isKde then "org.kde.kate.desktop"
    else "org.gnome.TextEditor.desktop";

  imageDesktop =
    if integration.isKde then "org.kde.gwenview.desktop" else "org.gnome.Loupe.desktop";

  # ── mime types handled by each kind of app ─────────────────────────────
  browserMimes = [
    "x-scheme-handler/http" "x-scheme-handler/https" "x-scheme-handler/about"
    "x-scheme-handler/unknown" "text/html" "application/xhtml+xml"
    # No PDF viewer is installed on the compositors: the browser's one does it.
    "application/pdf"
  ];
  textMimes  = [ "text/plain" "text/markdown" ];
  imageMimes = [
    "image/png" "image/jpeg" "image/gif" "image/webp" "image/bmp"
    "image/tiff" "image/svg+xml" "image/avif"
  ];
  # Audio goes to the video player too: it is the app that opens files
  # (Spotify / YouTube Music / Sonora only play from their own catalogue).
  mediaMimes = [
    "video/mp4" "video/x-matroska" "video/webm" "video/mpeg" "video/quicktime"
    "video/x-msvideo" "video/ogg"
    "audio/mpeg" "audio/flac" "audio/ogg" "audio/x-wav" "audio/mp4" "audio/x-opus+ogg"
  ];
  mailMimes    = [ "x-scheme-handler/mailto" ];
  torrentMimes = [ "application/x-bittorrent" "x-scheme-handler/magnet" ];
  folderMimes  = [ "inode/directory" ];

  # { mime = [ desktop ]; } for one app, nothing when the app is not installed.
  assign = desktop: mimes:
    lib.optionalAttrs (desktop != null) (lib.genAttrs mimes (_: [ desktop ]));

  associations = lib.foldl' (a: b: a // b) { } [
    (assign (if browserId == null then null else browserDesktop browserId) browserMimes)
    (assign fileManagerDesktop folderMimes)
    (assign textEditorDesktop  textMimes)
    (assign imageDesktop       imageMimes)
    (assign videoDesktop       mediaMimes)
    (assign mailDesktop        mailMimes)
    (assign torrentDesktop     torrentMimes)
  ];
in
{
  # Option declared in modules/system/apps/default-apps.nix. mkDefault so a
  # user's own xdg.mimeApps.defaultApplications.<mime> in a home-manager
  # override replaces ours instead of being merged behind it.
  config = lib.mkIf cfg.enable {
    xdg.mimeApps = {
      enable = true;
      defaultApplications = lib.mapAttrs (_: lib.mkDefault) associations;
    };
  };
}
