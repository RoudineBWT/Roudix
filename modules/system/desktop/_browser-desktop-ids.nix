# roudix.browsers id -> .desktop file name(s), for the pinned apps of the
# panels (Cinnamon, Xfce). Same table as gnome.nix (kept in sync by hand).
{
  "brave"                = [ "brave-browser.desktop" ];
  "brave-beta"           = [ "brave-browser-beta.desktop" ];
  "brave-nightly"        = [ "brave-browser-nightly.desktop" ];
  "brave-origin"         = [ "brave-origin.desktop" ];
  "brave-origin-beta"    = [ "brave-origin-beta.desktop" ];
  "brave-origin-nightly" = [ "brave-origin-nightly.desktop" ];
  "helium"               = [ "helium.desktop" "helium-browser.desktop" ];
  "ardia"                = [ "ardia.desktop" ];
  "ardia-nightly"        = [ "ardia.desktop" ];
  "vivaldi"              = [ "vivaldi-stable.desktop" ];
  "vivaldi-snapshot"     = [ "vivaldi-snapshot.desktop" ];
  "chromium"             = [ "chromium-browser.desktop" ];
  "ungoogled-chromium"   = [ "chromium-browser.desktop" ];
  "firefox"              = [ "firefox.desktop" ];
  "librewolf"            = [ "librewolf.desktop" ];
  "google-chrome"        = [ "google-chrome.desktop" ];
  "microsoft-edge"       = [ "microsoft-edge.desktop" ];
}
