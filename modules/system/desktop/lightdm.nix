{ config, lib, pkgs, ... }:

# What the two X11 desktops of Roudix (Cinnamon and Xfce) share: LightDM, its
# wallpaper, the X11 keyboard layout and the keyring unlock at login.
let
  isX11Desktop = builtins.elem config.roudix.desktop.type [ "cinnamon" "xfce" ];

  defaultWallpaperPath = "/run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png";

  # ── LightDM (slick-greeter) wallpaper ─────────────────────────────────
  # slick-greeter has no settings app, it only reads `background=` from its
  # config. That config lives in the Nix store, so the path it points to is
  # a mutable file instead: by default a symlink to the Vitrail wallpaper,
  # replaced by `roudix-lightdm-wallpaper <image>` — no rebuild needed.
  lightdmBgDir = "/var/lib/roudix/lightdm";
  lightdmBg    = "${lightdmBgDir}/background.png";

  roudixLightdmWallpaper = pkgs.writeShellApplication {
    name = "roudix-lightdm-wallpaper";
    runtimeInputs = with pkgs; [ coreutils file imagemagick ];
    text = ''
      usage() {
        cat <<'EOF'
      Usage: roudix-lightdm-wallpaper <image>   set the LightDM login wallpaper
             roudix-lightdm-wallpaper --reset   restore the Roudix Vitrail default
      EOF
      }

      if [ $# -ne 1 ]; then usage >&2; exit 2; fi
      case "$1" in -h|--help) usage; exit 0 ;; esac

      # Writing to /var/lib needs root; keep the cwd so relative paths work.
      if [ "$(id -u)" -ne 0 ]; then
        exec /run/wrappers/bin/sudo "$0" "$@"
      fi

      dest="${lightdmBg}"

      if [ "$1" = "--reset" ]; then
        ln -sfn "${defaultWallpaperPath}" "$dest"
        echo "LightDM wallpaper reset to Roudix Vitrail."
        exit 0
      fi

      src="$1"
      if [ ! -f "$src" ] || [ ! -r "$src" ]; then
        echo "roudix-lightdm-wallpaper: cannot read '$src'" >&2
        exit 1
      fi
      case "$(file --brief --mime-type -- "$src")" in
        image/*) ;;
        *) echo "roudix-lightdm-wallpaper: '$src' is not an image" >&2; exit 1 ;;
      esac

      mkdir -p "$(dirname "$dest")"
      tmp="$(mktemp "$(dirname "$dest")/.background.XXXXXX")"
      trap 'rm -f "$tmp"' EXIT
      # Same normalisation as roudix-branding (8-bit RGB, no alpha, no
      # metadata): avoids the gdk-pixbuf/libpng crashes on odd PNGs. Written
      # to a temp file then moved, so the default symlink is replaced instead
      # of being followed into the read-only store.
      magick "''${src}[0]" -strip -depth 8 "PNG24:$tmp"
      chmod 0644 "$tmp"
      mv -f "$tmp" "$dest"
      trap - EXIT
      echo "LightDM wallpaper updated (visible at the next login screen)."
    '';
  };
in
{
  config = lib.mkIf isX11Desktop {
    services.xserver.enable = true;
    services.xserver.displayManager.lightdm.enable = true;
    # Mutable file (default: Vitrail) — change it with roudix-lightdm-wallpaper.
    services.xserver.displayManager.lightdm.background = lightdmBg;
    systemd.tmpfiles.rules = [
      "d /var/lib/roudix 0755 root root -"
      "d ${lightdmBgDir} 0755 root root -"
      # `L` (not `L+`): created once, never replaces a wallpaper the user set.
      "L ${lightdmBg} - - - - ${defaultWallpaperPath}"
    ];

    # X11 keyboard layout (greeter + session; Cinnamon also mirrors it in
    # dconf). Other DEs get theirs through their own compositor / greeter
    # settings, see keyboard.nix.
    services.xserver.xkb = {
      layout  = config.roudix.keyboardLayout;
      variant = config.roudix.keyboardVariant;
      options = config.roudix.keyboardOptions;
    };

    security.pam.services.lightdm.enableGnomeKeyring = true;

    # The Roudix wallpapers under /run/current-system/sw/share/backgrounds.
    environment.pathsToLink = [ "/share/backgrounds" ];

    environment.systemPackages = [ roudixLightdmWallpaper ];
  };
}
