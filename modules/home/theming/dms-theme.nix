# Roudix palette for Dux Shell (DMS).
#
# Source of truth stays assets/palette/Roudix.json. DMS needs more Material
# roles than Noctalia, so assets/dms/roudix-theme.json is derived from it by
# scripts/gen-dms-theme.py (CI-checkable with --check).
#
# What this does, only when roudix.desktop.shell = "dms":
#   1. copies the theme to <dms config dir>/roudix-theme.json at every
#      activation (always up to date, never a read-only link);
#   2. ONCE, selects it in DMS settings.json (currentThemeName = "custom",
#      customThemeFile = that path). A stamp file records it, so choosing
#      another theme in DMS Settings -> Theme & Colors is never overridden.
#      Delete <dms config dir>/.roudix-theme-seeded to re-apply.
#
# Same philosophy as the Noctalia branding defaults: Roudix sets the default,
# the GUI owns the choice afterwards. Dark/light follows DMS's own toggle,
# the theme file carries both variants.
{ lib, pkgs, osConfig, ... }:

let
  shellType = osConfig.roudix.desktop.shell or "noctalia";
  themeFile = ../../../assets/dms/roudix-theme.json;
  jq = "${pkgs.jq}/bin/jq";
in
{
  config = lib.mkIf (shellType == "dms") {
    home.activation.roudixDmsTheme = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      # Dux Shell 2.0 renamed ~/.config/DankMaterialShell -> ~/.config/dms and
      # migrates on first launch: never create the new dir while only the old
      # one exists (same rule as the wallpaper seeding in common.nix).
      cfg_root="''${XDG_CONFIG_HOME:-$HOME/.config}"
      if [ -d "$cfg_root/DankMaterialShell" ] && [ ! -e "$cfg_root/dms" ]; then
        dms_cfg="$cfg_root/DankMaterialShell"
      else
        dms_cfg="$cfg_root/dms"
      fi
      mkdir -p "$dms_cfg"

      theme="$dms_cfg/roudix-theme.json"
      install -m 0644 ${themeFile} "$theme"

      stamp="$dms_cfg/.roudix-theme-seeded"
      settings="$dms_cfg/settings.json"
      if [ ! -e "$stamp" ]; then
        [ -s "$settings" ] || echo '{}' > "$settings"
        # settings.json may be a read-only HM link if the user manages it
        # declaratively: then leave it alone.
        if [ -w "$settings" ] && tmp="$(mktemp)" \
           && ${jq} --arg f "$theme" \
                '.currentThemeName = "custom" | .customThemeFile = $f' \
                "$settings" > "$tmp"; then
          mv "$tmp" "$settings"
          touch "$stamp"
        fi
      fi
    '';
  };
}
