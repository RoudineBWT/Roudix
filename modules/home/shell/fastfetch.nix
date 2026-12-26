{ lib, config, pkgs, dotfiles, ... }:
let
  cfg = config.roudix.fastfetch;
  primary = config.roudix.palette.dark.primary;

  # ── Logos ────────────────────────────────────────────────────────────────
  # Registries of available logos, independent from the presets.
  # To add one: drop the file in dotfiles/fastfetch/ and add an entry here;
  # the options logo.ascii / logo.png pick up the new name automatically.
  #
  # An ASCII logo carries its own colours (and padding): "color" maps the $N
  # markers of the .txt file to a colour, so a logo looks the same whatever
  # layout preset is selected. roudix-switcher keeps a copy of these colours
  # for its thumbnails (FASTFETCH_*_COLORS): update both together.
  asciiLogos = {
    # NixOS snowflake, Roudix colours: the six arms alternate primary ($1 $3 $5)
    # and light ochre ($2 $4 $6). Text taken from fastfetch's built-in logo (MIT).
    nixos = {
      source = "${dotfiles}/fastfetch/nixos-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = primary;
        "4" = "#ffc878";
        "5" = primary;
        "6" = "#ffc878";
      };
      padding.right = 3;
    };
    # $1 arms (primary), $2 tips, $3 chevrons / inner ring, $4 outer ring,
    # $5 brown ring (palette taken from roudix-logo.png).
    roudix = {
      source = "${dotfiles}/fastfetch/roudix-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = "#f2b05e";
        "4" = "#f5ebdd";
        "5" = "#5c2a12";
      };
    };
    # Roudix logo inside a braille shockwave. Same colour markers as "roudix".
    supernova = {
      source = "${dotfiles}/fastfetch/supernova-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = "#f2b05e";
        "4" = "#f5ebdd";
        "5" = "#5c2a12";
      };
    };
    # Compact emblem (half blocks), for small terminals.
    roudix-small = {
      source = "${dotfiles}/fastfetch/roudix-small-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = "#f2b05e";
        "4" = "#f5ebdd";
        "5" = "#5c2a12";
      };
      padding.right = 3;
    };
    # Chunky pixel-art emblem.
    roudix-pixel = {
      source = "${dotfiles}/fastfetch/roudix-pixel-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = "#f2b05e";
        "4" = "#f5ebdd";
        "5" = "#5c2a12";
      };
      padding.right = 3;
    };
    # Detailed emblem drawn in braille dots.
    roudix-braille = {
      source = "${dotfiles}/fastfetch/roudix-braille-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = "#f2b05e";
        "4" = "#f5ebdd";
        "5" = "#5c2a12";
      };
      padding.right = 3;
    };
    # Emblem inside a hexagon.
    roudix-badge = {
      source = "${dotfiles}/fastfetch/roudix-badge-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = "#f2b05e";
        "4" = "#f5ebdd";
        "5" = "#5c2a12";
      };
      padding.right = 3;
    };
    # Emblem with two orbits.
    roudix-orbit = {
      source = "${dotfiles}/fastfetch/roudix-orbit-ascii.txt";
      color = {
        "1" = primary;
        "2" = "#ffc878";
        "3" = "#f2b05e";
        "4" = "#f5ebdd";
        "5" = "#5c2a12";
      };
      padding.right = 3;
    };
    # Red panda head, multi-colour.
    panda-head = {
      source = "${dotfiles}/fastfetch/panda-head.txt";
      color = {
        "1" = "38;2;47;3;1";
        "2" = "38;2;149;26;8";
        "3" = "38;2;195;55;20";
        "4" = "38;2;244;95;32";
        "5" = "38;2;248;160;97";
        "6" = "38;2;252;216;159";
        "7" = "38;2;252;231;180";
      };
      padding.right = 3;
    };
    # Butterfly (host nixie), Roudix colours: $1 upper wings (primary),
    # $2 lower wings, $3 wing spots, $4 body (same palette as "roudix").
    butterfly = {
      source = "${dotfiles}/fastfetch/butterfly.txt";
      color = {
        "1" = primary;
        "2" = "#f2b05e";
        "3" = "#f5ebdd";
        "4" = "#ffc878";
      };
      padding.right = 3;
    };
  };
  pngLogos = {
    # Official NixOS snowflake (NixOS/nixos-artwork, CC BY 4.0), recoloured.
    nixos = "${dotfiles}/fastfetch/nixos-logo.png";
    roudix = "${dotfiles}/fastfetch/roudix-logo.png";
    supernova = "${dotfiles}/fastfetch/supernova-logo.png"; # Roudix logo + shockwave
    roudix-badge = "${dotfiles}/fastfetch/roudix-badge.png";
    roudix-orbit = "${dotfiles}/fastfetch/roudix-orbit.png";
    roudix-outline = "${dotfiles}/fastfetch/roudix-outline.png";
    roudix-pixel = "${dotfiles}/fastfetch/roudix-pixel.png";
    panda-hoodie = "${dotfiles}/fastfetch/panda-hoodie.png"; # panda with the Roudix hoodie
    panda-head = "${dotfiles}/fastfetch/panda-head.png"; # head only
    panda-ascii = "${dotfiles}/fastfetch/panda-ascii.png"; # head, ASCII-art style
  };

  # Pixel size [ width height ] of each PNG logo, to work out its height in the
  # terminal. Add an entry along with each new PNG logo.
  pngSizes = {
    nixos = [ 1024 1024 ];
    roudix = [ 680 680 ];
    supernova = [ 680 680 ];
    roudix-badge = [ 680 680 ];
    roudix-orbit = [ 680 680 ];
    roudix-outline = [ 680 680 ];
    roudix-pixel = [ 680 680 ];
    panda-hoodie = [ 481 512 ];
    panda-head = [ 512 374 ];
    panda-ascii = [ 512 368 ];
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
  # footer) so it can place them where it wants. The logo (and its colours) is
  # chosen separately, see asciiLogos above.
  # To add a preset: add an entry here, the option roudix.fastfetch.preset
  # picks up the new name automatically.
  presets = rec {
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

    # Same layout as "roudix", with a Packages line showing nix + flatpak counts.
    panda-head =
      args:
      let
        base = roudix args;
      in
      base
      // {
        modules = map (
          m: if m.type == "packages" then m // { format = "{nix-system} (nix), {flatpak-system} (flatpak)"; } else m
        ) base.modules;
      };

    # Short and quiet: icons only, no section titles.
    minimal =
      { primary, extras }:
      let
        line = type: key: { inherit type key; keyColor = primary; };
      in
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            { type = "break"; }
            { type = "title"; color = { user = primary; at = "#f5ebdd"; host = "#f2b05e"; }; }
            { type = "break"; }
            (line "os" "")
            (line "kernel" "")
            (line "wm" "")
            (line "shell" "")
            (line "memory" "")
            (line "uptime" "󰔟")
          ]
          ++ extras.osAge
          ++ extras.challenge
          ++ extras.footer
          ++ [
            { type = "break"; }
            { type = "colors"; symbol = "circle"; }
          ];
      };

    # Tree layout: one colour per group (system, hardware, software).
    tree =
      { primary, extras }:
      let
        head = key: color: { type = "custom"; inherit key; keyColor = color; format = ""; };
        item = color: type: name: { inherit type; key = "├─ ${name}"; keyColor = color; };
        end = color: type: name: { inherit type; key = "└─ ${name}"; keyColor = color; };
        sys = primary;
        hw = "#f2b05e";
        sw = "#f5ebdd";
      in
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            { type = "break"; }
            (head " System" sys)
            (item sys "os" "OS")
            (item sys "kernel" "Kernel")
            (end sys "uptime" "Uptime")
            { type = "break"; }
            (head " Hardware" hw)
            (item hw "cpu" "CPU")
            (item hw "gpu" "GPU")
            (item hw "memory" "Memory")
            (end hw "disk" "Disk" // { folders = "/"; })
            { type = "break"; }
            (head " Software" sw)
            (item sw "wm" "Desktop")
            (item sw "terminal" "Terminal")
            (item sw "shell" "Shell")
            (end sw "packages" "Packages")
          ]
          ++ extras.osAge
          ++ extras.challenge
          ++ extras.footer
          ++ [ { type = "break"; } ];
      };

    # One line per topic, no titles: fits a small or split terminal.
    compact =
      { primary, extras }:
      let
        line = type: key: { inherit type key; keyColor = primary; };
      in
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            (line "os" "os ")
            (line "kernel" "ker")
            (line "wm" "wm ")
            (line "memory" "mem")
            (line "uptime" "up ")
          ]
          ++ extras.osAge
          ++ extras.challenge
          ++ extras.footer;
      };

    # Hardware sheet.
    specs =
      { primary, extras }:
      let
        line = type: key: { inherit type key; keyColor = primary; };
      in
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            { type = "break"; }
            { type = "custom"; format = "─────────── Machine ──────────"; }
            (line "host" "󰌢 Host")
            (line "board" " Board")
            (line "bios" " BIOS")
            { type = "custom"; format = "────────── Components ────────"; }
            (line "cpu" " CPU")
            (line "gpu" "󰍛 GPU")
            (line "memory" " Memory")
            (line "swap" "󰓡 Swap")
            (line "disk" "󱥎 Disk" // { folders = "/"; })
            { type = "custom"; format = "─────────── Screen ───────────"; }
            (line "display" "󰍹 Display")
          ]
          ++ extras.osAge
          ++ extras.challenge
          ++ extras.footer
          ++ [ { type = "break"; } ];
      };

    # NixOS-oriented: generation, Nix version, packages.
    nix =
      { primary, extras }:
      let
        line = type: key: { inherit type key; keyColor = primary; };
        cmd = key: text: { type = "command"; inherit key text; keyColor = primary; };
      in
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            { type = "break"; }
            { type = "custom"; format = "──────────── NixOS ───────────"; }
            (line "os" " OS")
            (line "kernel" " Kernel")
            (cmd "󰜉 Generation" "readlink /nix/var/nix/profiles/system | cut -d- -f2")
            (cmd " Nix" "nix --version | awk '{print $NF}'")
            (cmd "󰚰 Last build" "date -d @$(stat -c %Y /nix/var/nix/profiles/system) '+%Y-%m-%d %H:%M'")
            (line "packages" "󰏖 Packages")
            { type = "custom"; format = "─────────── Session ──────────"; }
            (line "wm" " Desktop")
            (line "terminal" " Terminal")
            (line "shell" " Shell")
            (line "uptime" "󰔟 Uptime")
          ]
          ++ extras.osAge
          ++ extras.challenge
          ++ extras.footer
          ++ [ { type = "break"; } ];
      };

    # Usage bars for memory, swap and disk.
    bars =
      { primary, extras }:
      let
        line = type: key: { inherit type key; keyColor = primary; };
        bar = type: key: line type key // { format = "{percentage-bar} {used} / {total}"; };
      in
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            { type = "break"; }
            (line "os" " OS")
            (line "kernel" " Kernel")
            (line "cpu" " CPU")
            (line "gpu" "󰍛 GPU")
            { type = "break"; }
            (bar "memory" " Memory")
            (bar "swap" "󰓡 Swap  ")
            (line "disk" "󱥎 Disk  " // { folders = "/"; format = "{size-percentage-bar} {size-used} / {size-total}"; })
          ]
          ++ extras.osAge
          ++ extras.challenge
          ++ extras.footer
          ++ [ { type = "break"; } ];
      };

    # Framed blocks with the keys inside the frame.
    boxed =
      { primary, extras }:
      let
        rule = left: title: right: {
          type = "custom";
          format = "{#${primary}}${left}${title}${right}{#}";
        };
        row = type: icon: name: {
          inherit type;
          key = "│ ${icon} ${name}";
          keyColor = primary;
        };
      in
      {
        display = {
          separator = "  ";
          color = primary;
        };
        modules =
          [
            { type = "break"; }
            (rule "╭───────────" " System " "───────────╮")
            (row "os" "" "OS")
            (row "kernel" "" "Kernel")
            (row "uptime" "󰔟" "Uptime")
            (rule "├──────────" " Hardware " "──────────┤")
            (row "cpu" "" "CPU")
            (row "gpu" "󰍛" "GPU")
            (row "memory" "" "Memory")
            (row "disk" "󱥎" "Disk" // { folders = "/"; })
            (rule "├──────────" " Software " "──────────┤")
            (row "wm" "" "Desktop")
            (row "terminal" "" "Terminal")
            (row "shell" "" "Shell")
            (row "packages" "" "Packages")
            (rule "╰──────────────" "" "────────────────╯")
          ]
          ++ extras.osAge
          ++ extras.challenge
          ++ extras.footer
          ++ [ { type = "break"; } ];
      };
  };

  selected = presets.${cfg.preset} { inherit primary extras; };

  # ── Fit the logo to the preset ───────────────────────────────────────────
  # Each module prints one line: the shorter of the logo and the modules is
  # centred against the other.
  rows = builtins.length selected.modules;

  # Automatic PNG width: follows the preset height, between 30 and 44 columns.
  pngWidth =
    if cfg.logo.width != null then
      cfg.logo.width
    else
      lib.max 30 (lib.min 44 (2 * rows));

  # Whole fastfetch settings for one logo (name from asciiLogos or pngLogos,
  # depending on logo.type).
  settingsFor =
    name:
    let
      isPng = cfg.logo.type == "png";
      asciiLogo = asciiLogos.${name};
      pngSize = pngSizes.${name};

      # roudix-orbit as an image: the terminal itself plays the GIF (kitty,
      # ghostty >= 1.4), so the shell is never blocked. Needs the "kitty"
      # protocol: "kitty-direct" only shows a still picture.
      animated =
        isPng
        && name == "roudix-orbit"
        && cfg.logo.animation.enable
        && lib.elem cfg.logo.imageProtocol [ "kitty" "kitty-direct" ];

      logoRows =
        if isPng then
          # a terminal cell is about twice as tall as it is wide
          (pngWidth * builtins.elemAt pngSize 1) / (2 * builtins.elemAt pngSize 0)
        else
          let
            lines = lib.splitString "\n" (builtins.readFile asciiLogo.source);
            # ignore the empty lines at the end of the file
            trim = l: if l != [ ] && lib.last l == "" then trim (lib.init l) else l;
          in
          builtins.length (trim lines);

      logoTop = lib.max 0 ((rows - logoRows) / 2);
      modulesTop = lib.max 0 ((logoRows - rows) / 2);
    in
    {
      "$schema" = "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json";

      logo =
        if isPng then
          {
            type = if animated then "kitty" else cfg.logo.imageProtocol;
            source =
              if animated then "${dotfiles}/fastfetch/roudix-orbit-animated.gif" else pngLogos.${name};
            padding = { top = lib.max 1 logoTop; left = 3; };
            width = pngWidth;
          }
          // lib.optionalAttrs animated { animationFrame = 0; } # 0 = play
        else
          {
            type = "auto";
            source = asciiLogo.source;
            inherit (asciiLogo) color;
            padding = (asciiLogo.padding or { }) // { top = logoTop; };
          };
      inherit (selected) display;
      modules = lib.replicate modulesTop { type = "break"; } ++ selected.modules;
    };

  # ── Random logo ──────────────────────────────────────────────────────────
  logoNames = lib.attrNames (if cfg.logo.type == "png" then pngLogos else asciiLogos);

  # Default pool: every logo of the current type, except the NixOS snowflake
  # and host nixie's butterfly.
  randomPool =
    if cfg.logo.random.pool != [ ] then
      cfg.logo.random.pool
    else
      lib.subtractLists [ "nixos" "butterfly" ] logoNames;

  # One config file per logo of the pool, built ahead of time.
  randomConfigs = map (
    name: pkgs.writeText "fastfetch-${name}.jsonc" (builtins.toJSON (settingsFor name))
  ) randomPool;

  # ── Wrapper: random logo and/or animation ────────────────────────────────
  isRandom = cfg.logo.random.enable;
  # Only roudix-orbit is animated: its planets move, the rest stays still.
  canAnimate = cfg.logo.animation.enable && cfg.logo.type == "ascii";
  needsWrapper = isRandom || (canAnimate && cfg.logo.ascii == "roudix-orbit");

  fastfetchBin = lib.getExe pkgs.fastfetch;

  # Frames of roudix-orbit (scripts/fastfetch-orbit-frames.py), with the $N
  # markers turned into escape codes, ready to be printed by the wrapper.
  esc = builtins.fromJSON ''"\u001b"'';
  ansi =
    hex:
    let
      channel = i: toString (lib.fromHexString (builtins.substring i 2 hex));
    in
    "${esc}[38;2;${channel 1};${channel 3};${channel 5}m";
  orbitColors = asciiLogos.roudix-orbit.color;
  orbitFrames =
    map
      (
        frame:
        lib.replaceStrings (map (n: "$" + n) (lib.attrNames orbitColors)) (
          map ansi (lib.attrValues orbitColors)
        ) (lib.removeSuffix "\n" frame)
        + "${esc}[0m\n"
      )
      (lib.splitString "\n@@\n" (builtins.readFile "${dotfiles}/fastfetch/roudix-orbit-frames.txt"));
  orbitFrameFiles = lib.imap0 (i: pkgs.writeText "roudix-orbit-${toString i}") orbitFrames;
  orbitRows = builtins.length (lib.splitString "\n" (builtins.head orbitFrames)) - 1;
  orbitTop = if canAnimate then (settingsFor "roudix-orbit").logo.padding.top else 0;

  # 12 frames per second; 0 = no time limit.
  ticks = toString (cfg.logo.animation.seconds * 12);

  # An explicit -c / --config wins. The animation only plays for a bare
  # "fastfetch" in a terminal: the normal output is printed first, then the
  # logo is redrawn in place until a key is pressed (or for animation.seconds).
  # The key is only detected, never read, so it reaches the shell.
  wrapperScript = pkgs.writeShellScript "fastfetch" ''
    for arg in "$@"; do
      case "$arg" in
        -c*|--config|--config=*) exec ${fastfetchBin} "$@" ;;
      esac
    done

    config_args=()
    animate=${if canAnimate then "1" else "0"}
    ${lib.optionalString isRandom ''
      configs=( ${lib.escapeShellArgs randomConfigs} )
      config="''${configs[RANDOM % ''${#configs[@]}]}"
      config_args=( --config "$config" )
      [[ $config == *-fastfetch-roudix-orbit.jsonc ]] || animate=0
    ''}

    if [[ $animate != 1 || $# -ne 0 || ! -t 0 || ! -t 1 ]]; then
      exec ${fastfetchBin} "''${config_args[@]}" "$@"
    fi

    # "x" keeps the trailing newlines of the captured output.
    out=$(${fastfetchBin} "''${config_args[@]}" --pipe false; printf x)
    out=''${out%x}
    printf '%s' "$out"

    # Lines the cursor went down: newlines, minus "cursor up", plus "cursor down".
    newlines=''${out//[!$'\n']/}
    height=''${#newlines}
    rest=$out
    move=$'\e\\[([0-9]+)([AB])'
    while [[ $rest =~ $move ]]; do
      if [[ ''${BASH_REMATCH[2]} == A ]]; then
        (( height -= BASH_REMATCH[1] ))
      else
        (( height += BASH_REMATCH[1] ))
      fi
      rest=''${rest#*"''${BASH_REMATCH[0]}"}
    done

    # No animation if the top of the logo has scrolled off, or would wrap.
    read -r term_rows term_cols < <(${pkgs.coreutils}/bin/stty size)
    up=$(( height - ${toString orbitTop} ))
    down=$(( up - ${toString orbitRows} ))
    (( up < term_rows && down >= 0 && term_cols >= 40 )) || exit 0

    frames=()
    for file in ${lib.escapeShellArgs orbitFrameFiles}; do
      IFS= read -r -d "" frame < "$file"
      frames+=( "$frame" )
    done

    saved=$(${pkgs.coreutils}/bin/stty -g)
    trap '${pkgs.coreutils}/bin/stty "$saved"; printf "\033[?25h\033[?7h"' EXIT
    stop=0
    trap 'stop=1' INT TERM WINCH # Ctrl+C or a resize also stop it
    ${pkgs.coreutils}/bin/stty -echo -icanon
    printf '\033[?25l\033[?7l'

    draw() {
      printf '\033[%dA\r%s' "$up" "$1"
      (( down == 0 )) || printf '\033[%dB' "$down"
      printf '\r'
    }
    for (( i = 1; (${ticks} == 0 || i <= ${ticks}) && stop == 0; i++ )); do
      read -t 0 && break # input waiting: hand the terminal back to the shell
      ${pkgs.coreutils}/bin/sleep 0.083
      draw "''${frames[i % ''${#frames[@]}]}"
    done
    draw "''${frames[0]}"
  '';

  wrappedPackage = pkgs.symlinkJoin {
    name = "fastfetch-roudix";
    paths = [ pkgs.fastfetch ];
    postBuild = ''
      rm $out/bin/fastfetch
      ln -s ${wrapperScript} $out/bin/fastfetch
    '';
    meta.mainProgram = "fastfetch";
  };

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
          "ascii": text logo, drawn with the colours of the chosen logo (logo.ascii);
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
      random = {
        enable = lib.mkOption {
          type = lib.types.bool;
          default = false;
          description = ''
            Pick a different logo at random each time fastfetch runs (logo.type
            still decides between ASCII and PNG; logo.ascii / logo.png are ignored).
          '';
        };
        pool = lib.mkOption {
          type = lib.types.listOf lib.types.str;
          default = [ ];
          example = [ "roudix" "roudix-badge" "panda-head" ];
          description = ''
            Logos to draw from. Empty: every logo of the current type except
            "nixos" and "butterfly".
          '';
        };
      };
      animation = {
        enable = lib.mkOption {
          type = lib.types.bool;
          default = true;
          description = "Move the planets of the \"roudix-orbit\" ASCII logo (the other logos stay still).";
        };
        seconds = lib.mkOption {
          type = lib.types.ints.unsigned;
          default = 0;
          description = "Time limit of the animation in seconds. 0: it runs until a key is pressed.";
        };
      };
      imageProtocol = lib.mkOption {
        type = lib.types.enum [ "kitty-direct" "kitty" "sixel" "iterm" "chafa" "auto" ];
        default = "kitty-direct";
        description = "Fastfetch logo type used for the png logo (kitty-direct works on kitty and ghostty).";
      };
      width = lib.mkOption {
        type = lib.types.nullOr lib.types.ints.positive;
        default = null;
        description = "PNG logo width in terminal columns (null: follows the preset height).";
      };
    };
  };

  config = {
    assertions = [
      {
        assertion = lib.all (n: lib.elem n logoNames) cfg.logo.random.pool;
        message = "roudix.fastfetch.logo.random.pool: unknown ${cfg.logo.type} logo. Available: ${lib.concatStringsSep ", " logoNames}.";
      }
    ];

    # ── Fastfetch ────────────────────────────────────────────────────────────
    # useNix = false: only install Fastfetch and keep the user's own config.
    # useNix = true : install Fastfetch and apply the Roudix configuration.
    programs.fastfetch = {
      enable = true;

      package = lib.mkIf (cfg.useNix && needsWrapper) wrappedPackage;

      settings = lib.mkIf cfg.useNix (
        settingsFor (if cfg.logo.type == "png" then cfg.logo.png else cfg.logo.ascii)
      );
    };

    # Roudix branding file used by the Nix-managed Fastfetch configuration.
    xdg.configFile."fastfetch/roudix-ascii.txt" = lib.mkIf cfg.useNix {
      source = asciiLogos.roudix.source;
    };

    # Runs Fastfetch in every interactive Fish shell.
    xdg.configFile."fish/conf.d/fastfetch.fish" = {
      text = ''
        fastfetch
      '';
    };
  };
}
