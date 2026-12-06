{ lib, config, dotfiles, ... }:
let
  cfg = config.roudix.fastfetch;
  primary = config.roudix.palette.dark.primary;

  # ── Logos ────────────────────────────────────────────────────────────────
  # Registries of available logos, independent from the presets.
  # To add one: drop the file in dotfiles/fastfetch/ and add an entry here;
  # the options logo.ascii / logo.png pick up the new name automatically.
  asciiLogos = {
    roudix = "${dotfiles}/fastfetch/roudix-ascii.txt";
  };
  pngLogos = {
    roudix = "${dotfiles}/fastfetch/roudix-logo.png";
  };

  logo =
    if cfg.logo.type == "png" then
      {
        type = cfg.logo.imageProtocol;
        source = pngLogos.${cfg.logo.png};
        padding = { top = 1; left = 3; };
        width = cfg.logo.width;
      }
    else
      {
        type = "auto";
        source = asciiLogos.${cfg.logo.ascii};
        width = cfg.logo.width;
        color."1" = primary;
      };

  # ── Modules ──────────────────────────────────────────────────────────────
  # Days since the root filesystem was created.
  osAgeModule = {
    type = "command";
    key = "󱎫 OS Age";
    keyColor = primary;
    text = "b=$(stat -c %W /); n=$(date +%s); echo $(( (n - b) / 86400 )) days";
  };

  # 730-day challenge (2 years) with a progress bar.
  challengeModules = [
    {
      type = "custom";
      format = "─────────── Challenge ───────────";
    }
    {
      type = "command";
      key = "󰔸 Challenge";
      keyColor = primary;
      text = ''
        start=$(stat -c %W /)
        end=$((start + 63072000))
        now=$(date +%s)
        elapsed=$((now - start))
        total=$((end - start))
        pct=$((elapsed * 100 / total))
        days_done=$((elapsed / 86400))
        days_left=$(((end - now) / 86400))
        filled=$((pct * 20 / 100))
        empty=$((20 - filled))
        bar=$(printf '█%.0s' $(seq 1 "$filled" 2>/dev/null))$(printf '░%.0s' $(seq 1 "$empty" 2>/dev/null))
        echo "[$bar] $pct% — $days_done days / 730 days ($days_left remaining)"
      '';
    }
  ];

  footerModules = [
    {
      type = "custom";
      format = "───────────────────────────────";
    }
    {
      type = "custom";
      key = "  ";
      format = "  {#${primary}}${cfg.footer.text}{#}";
      newline = true;
    }
  ];

  # Optional blocks, already filtered by the user's options (empty list = hidden).
  extras = {
    osAge = lib.optional (cfg.tracker == "osAge") osAgeModule;
    challenge = lib.optionals (cfg.tracker == "challenge") challengeModules;
    footer = lib.optionals cfg.footer.enable footerModules;
  };

  # ── Presets ──────────────────────────────────────────────────────────────
  # A preset is the whole fastfetch layout (modules + display). Each one is a
  # function receiving the colour and the optional blocks (osAge / challenge /
  # footer) so it can place them where it wants. The logo is chosen separately.
  # To add a preset: add an entry here, the option roudix.fastfetch.preset
  # picks up the new name automatically.
  presets = {
    roudix =
      { primary, extras }:
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            { type = "break"; }

            {
              type = "custom";
              format = "─────────── System ───────────";
            }
            {
              type = "os";
              key = " OS";
              keyColor = primary;
            }
            {
              type = "kernel";
              key = " Kernel";
              keyColor = primary;
            }
            {
              type = "uptime";
              key = "󰔟 Uptime";
              keyColor = primary;
            }
          ]
          ++ extras.osAge
          ++ [
            {
              type = "custom";
              format = "────────── Hardware ──────────";
            }
            {
              type = "cpu";
              key = " CPU";
              format = "{name} @ {freq-max}";
              showPeCoreCount = true;
              keyColor = primary;
            }
            {
              type = "cpu";
              key = " Topology";
              format = "{cores-physical} cores, {cores-logical} threads";
              showPeCoreCount = true;
              keyColor = primary;
            }
            {
              type = "gpu";
              key = "󰍛 GPU";
              keyColor = primary;
            }
            {
              type = "memory";
              key = " Memory";
              keyColor = primary;
            }
            {
              type = "disk";
              key = "󱥎 Storage (/)";
              folders = "/";
              format = "{size-used} / {size-total} ({size-percentage})";
              keyColor = primary;
            }

            {
              type = "custom";
              format = "────────── Software ─────────";
            }
            {
              type = "wm";
              key = " Desktop";
              format = "{process-name} ({protocol-name})";
              keyColor = primary;
            }
            {
              type = "terminal";
              key = " Terminal";
              keyColor = primary;
            }
            {
              type = "shell";
              key = " Shell";
              keyColor = primary;
            }
            {
              type = "packages";
              key = " Packages";
              keyColor = primary;
            }
          ]
          ++ extras.challenge
          ++ extras.footer
          ++ [ { type = "break"; } ];
      };
  };

  selected = presets.${cfg.preset} { inherit primary extras; };
in
{
  options.roudix.fastfetch = {
    useNix = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        true : use the Nix-managed Fastfetch configuration (all the options below apply).
        false: only install Fastfetch and keep your own ~/.config/fastfetch/config.jsonc.
      '';
    };

    preset = lib.mkOption {
      type = lib.types.enum (lib.attrNames presets);
      default = "roudix";
      description = "Fastfetch layout preset (modules and style). The logo is chosen with logo.*.";
    };

    tracker = lib.mkOption {
      type = lib.types.enum [ "osAge" "challenge" "none" ];
      default = "challenge";
      description = ''
        Extra line about how long the system has been installed:
          "osAge"     : number of days since the install ("OS Age" line, under Uptime);
          "challenge" : 730-day challenge with a progress bar (own "Challenge" section);
          "none"      : nothing.
      '';
    };

    footer = {
      enable = lib.mkOption {
        type = lib.types.bool;
        default = true;
        description = "Show the separator and the text line below the modules.";
      };
      text = lib.mkOption {
        type = lib.types.str;
        default = "Romeo, Oscar, Uniform, Delta, India, X-ray!";
        description = "Text displayed in the footer (when footer.enable = true).";
      };
    };

    logo = {
      type = lib.mkOption {
        type = lib.types.enum [ "ascii" "png" ];
        default = "ascii";
        description = ''
          "ascii": text logo, coloured with the Roudix primary colour;
          "png"  : image logo (needs a terminal that supports images, see imageProtocol).
        '';
      };
      ascii = lib.mkOption {
        type = lib.types.enum (lib.attrNames asciiLogos);
        default = "roudix";
        description = "Which ASCII logo to use (when logo.type = \"ascii\").";
      };
      png = lib.mkOption {
        type = lib.types.enum (lib.attrNames pngLogos);
        default = "roudix";
        description = "Which PNG logo to use (when logo.type = \"png\").";
      };
      imageProtocol = lib.mkOption {
        type = lib.types.enum [ "kitty-direct" "kitty" "sixel" "iterm" "chafa" "auto" ];
        default = "kitty-direct";
        description = "Fastfetch logo type used for the png logo (kitty-direct works on kitty and ghostty).";
      };
      width = lib.mkOption {
        type = lib.types.ints.positive;
        default = 38;
        description = "Logo width in terminal columns.";
      };
    };
  };

  config = {
    # ── Fastfetch ────────────────────────────────────────────────────────────
    # useNix = false: only install Fastfetch and keep the user's own config.
    # useNix = true : install Fastfetch and apply the Roudix configuration.
    programs.fastfetch = {
      enable = true;

      settings = lib.mkIf cfg.useNix {
        "$schema" = "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json";

        inherit logo;
        inherit (selected) display modules;
      };
    };

    # Roudix branding file used by the Nix-managed Fastfetch configuration.
    xdg.configFile."fastfetch/roudix-ascii.txt" = lib.mkIf cfg.useNix {
      source = asciiLogos.roudix;
    };

    # Runs Fastfetch in every interactive Fish shell.
    xdg.configFile."fish/conf.d/fastfetch.fish" = {
      text = ''
        fastfetch
      '';
    };
  };
}
