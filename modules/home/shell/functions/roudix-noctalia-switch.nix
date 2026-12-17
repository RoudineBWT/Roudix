# roudix-noctalia-switch <template>: picks roudix.noctalia.template in
# modules/home/local.nix (a Home Manager option) and rebuilds. The list of templates is read from the folders in
# modules/home/desktop/noctalia/templates/ (+ "none"), so adding a template
# folder adds it here too, nothing to register.
{ lib, ... }:
let
  dirsIn = dir: lib.optionals (builtins.pathExists dir)
    (builtins.attrNames (lib.filterAttrs (_: t: t == "directory") (builtins.readDir dir)));
  # Roudix's templates, then yours (modules/home/noctalia-templates/)
  names = lib.sort builtins.lessThan
    (lib.unique (dirsIn ../../desktop/noctalia/templates ++ dirsIn ../../noctalia-templates))
    ++ [ "none" ];

  spaced = lib.concatStringsSep " " names;   # fish: contains $t a b c
  piped  = lib.concatStringsSep "|" names;   # bash: case pattern / usage
  comma  = lib.concatStringsSep ", " names;  # messages

  describe = ''
    echo "  roudix   — Roudix bar, dock and panels (default)"
    echo "  lysec    — Ly-sec's setup, adapted (enables a few Noctalia plugins)"
    echo "  minimal  — a small bar, Noctalia defaults for the rest"
    echo "  none     — no template, only roudix.noctalia.settings"
    echo "  yours    — folders of modules/home/noctalia-templates/ (${comma})"
  '';
in
{
  fish = ''
    set tpl $argv[1]
    set config_file "$NH_FLAKE/modules/home/local.nix"

    if test -z "$tpl"
      echo "Usage: roudix-noctalia-switch [${piped}]"
      echo ""
      echo "Available Noctalia templates:"
      ${describe}
      return 1
    end

    if not contains $tpl ${spaced}
      echo "Unknown template: $tpl"
      echo "Available: ${comma}"
      return 1
    end

    echo "Switching Noctalia template to: $tpl"
    if grep -q '^[[:space:]]*roudix\.noctalia\.template' $config_file
      sed -i "s/^\([[:space:]]*\)roudix\.noctalia\.template = \"[^\"]*\"/\1roudix.noctalia.template = \"$tpl\"/" $config_file
    else
      set n (grep -n '^}' "$config_file" | tail -n 1 | cut -d: -f1)
      sed -i "$n i\\  roudix.noctalia.template = \"$tpl\";" "$config_file"
    end

    echo "Rebuilding configuration..."
    nh os switch --accept-flake-config path:$NH_FLAKE
  '';

  bash = ''
    roudix-noctalia-switch() {
      local tpl="$1"
      local config_file="$NH_FLAKE/modules/home/local.nix"

      if [[ -z "$tpl" ]]; then
        echo "Usage: roudix-noctalia-switch [${piped}]"
        echo ""
        echo "Available Noctalia templates:"
        ${describe}
        return 1
      fi

      case "$tpl" in
        ${piped}) ;;
        *)
          echo "Unknown template: $tpl"
          echo "Available: ${comma}"
          return 1
          ;;
      esac

      echo "Switching Noctalia template to: $tpl"
      if grep -q '^[[:space:]]*roudix\.noctalia\.template' "$config_file"; then
        sed -i "s/^\([[:space:]]*\)roudix\.noctalia\.template = \"[^\"]*\"/\1roudix.noctalia.template = \"$tpl\"/" "$config_file"
      else
        local n=$(grep -n '^}' "$config_file" | tail -n 1 | cut -d: -f1)
        sed -i "$n i\\  roudix.noctalia.template = \"$tpl\";" "$config_file"
      fi

      echo "Rebuilding configuration..."
      nh os switch --accept-flake-config path:"$NH_FLAKE"
    }
  '';
}
