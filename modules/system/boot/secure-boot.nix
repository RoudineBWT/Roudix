{ lib, config, pkgs, ... }:
# Secure Boot + EAC Linux v2 boot path — everything here is OPT-IN (off by
# default), so machines without Secure Boot / TPM 2.0 are not affected.
# See docs/secure-boot-eac.md for the why, the limits and the safe way to
# turn it on.
#
#  * roudix.boot.secureBoot  Limine: signs it with sbctl, so the normal Roudix
#                            entry (your kernel, the Limine wallpaper, other
#                            OS entries) keeps booting with Secure Boot ON.
#                            systemd-boot: lanzaboote (signed systemd-boot +
#                            signed unified kernel images, same sbctl keys).
#  * roudix.boot.eac         adds eacnix's "NixOS EAC" entry: openSUSE's or
#                            CachyOS's signed kernel behind the vendor's signed
#                            systemd-boot (no shim, no MOK, the vendor's CA in
#                            the firmware db), measured by the TPM.
let
  cfg = config.roudix.boot;
  limine = cfg.bootloader == "limine";
  systemdBoot = cfg.bootloader == "systemd-boot";
  nvidia = config.hardware.myGpu == "nvidia";
  opensuse = cfg.eac.vendor == "opensuse";
  # The vendor's CA file name in sbctl's custom db directory (roudix-secureboot.sh knows both).
  caFiles = {
    opensuse = "opensuse-secureboot-ca.der";
    cachyos = "cachyos-eac-ca.der";
  };
  caFile = caFiles.${cfg.eac.vendor};
  # Vendors whose CA is also put in the db (never the active one: its CA is already there).
  extraCaVendors = lib.filter (v: v != cfg.eac.vendor) (lib.unique cfg.eac.extraCaVendors);
  # Out-of-tree modules each vendor signs.
  vendorKmps = {
    opensuse = [ "bcachefs" "v4l2loopback" ];
    cachyos = [ "r8125" "zfs" ];
  };
  kmpsOf = vendor: lib.filter (k: lib.elem k vendorKmps.${vendor}) cfg.eac.kmps;

  # Guided setup: shows where you are (keys, firmware mode, Secure Boot, Limine
  # signature, EAC entry) and runs the steps that can be automated. Installed on
  # every system (Limine and systemd-boot), since it is what you use BEFORE turning
  # the options on.
  # The script lives in roudix-secureboot.sh (linted by writeShellApplication).
  roudixSecureboot = pkgs.writeShellApplication {
    name = "roudix-secureboot";
    runtimeInputs = with pkgs; [ sbctl efibootmgr coreutils gnugrep systemd ];
    runtimeEnv = {
      ROUDIX_BOOTLOADER = cfg.bootloader;
      ROUDIX_SB_ENABLED = lib.boolToString cfg.secureBoot.enable;
      ROUDIX_EAC_ENABLED = lib.boolToString cfg.eac.enable;
      # Empty while eac is off: eac.vendor / eac.extraCaVendors are then never
      # evaluated, so changing them has no effect on the rebuild.
      ROUDIX_EAC_VENDOR = lib.optionalString cfg.eac.enable cfg.eac.vendor;
      ROUDIX_EAC_EXTRA_CA = lib.optionalString cfg.eac.enable (lib.concatStringsSep " " extraCaVendors);
    };
    text = builtins.readFile ./roudix-secureboot.sh;
  };

  # `eac-reboot` (eacnix) needs root, and calls systemctl by name. This is the
  # launcher-friendly version, for the menu entry and roudix-welcome: it asks
  # for the password through polkit, then restarts ONCE into the "NixOS EAC"
  # firmware entry (BootNext: the next restart is back on the normal entry).
  #
  # pkexec MUST be the setuid one in /run/wrappers/bin: /run/current-system/sw/bin
  # also has a pkexec (polkit's own package), which is not setuid and refuses to
  # run. So wrappers come first in PATH, and pkexec is called by its full path.
  # A launcher throws the output away, so a failure is shown as a notification
  # (and printed, when run from a terminal) instead of doing nothing.
  roudixEacReboot = pkgs.writeShellScriptBin "roudix-eac-reboot" ''
    export PATH=/run/wrappers/bin:/run/current-system/sw/bin:$PATH
    if [ "$(id -u)" -ne 0 ]; then
      rc=0
      out="$(/run/wrappers/bin/pkexec "$0" "$@" 2>&1)" || rc=$?
      # 126: the password dialog was dismissed, nothing to report.
      if [ "$rc" -ne 0 ] && [ "$rc" -ne 126 ]; then
        printf '%s\n' "$out" >&2
        ${pkgs.libnotify}/bin/notify-send -u critical -i dialog-error \
          "Reboot into EAC failed" "''${out:-pkexec exited with status $rc}" || true
      fi
      exit "$rc"
    fi
    exec eac-reboot "$@"
  '';

  eacRebootEntry = pkgs.makeDesktopItem {
    name = "io.roudix.eac-reboot";
    desktopName = "Reboot into EAC";
    comment = "Restart once into the “NixOS EAC” boot entry, for Easy Anti-Cheat Linux v2 games";
    exec = "roudix-eac-reboot";
    icon = "system-reboot";
    terminal = false;
    categories = [ "System" "X-Roudix" ];
    keywords = [ "eac" "easy anti-cheat" "reboot" "restart" "boot" "secure boot" ];
    extraConfig = {
      "Name[fr]" = "Redémarrer sur EAC";
      "Comment[fr]" = "Redémarre une fois sur l’entrée de démarrage « NixOS EAC », pour les jeux Easy Anti-Cheat Linux v2";
    };
  };
in
{
  options.roudix.boot = {
    secureBoot = {
      enable = lib.mkOption {
        description = ''
          Boot with UEFI Secure Boot enabled. With Limine, the Limine binary
          is signed with sbctl; with systemd-boot, lanzaboote signs
          systemd-boot and every kernel (unified kernel images). Needs the keys
          created and enrolled BEFORE the first rebuild with this on — follow docs/secure-boot-eac.md, in this
          order: `sbctl create-keys`, firmware Setup Mode,
          `sbctl enroll-keys -m -f`, rebuild, check `sbctl verify`, and only
          then enable Secure Boot in the firmware. `roudix-secureboot` (installed
          on every system) does these steps and tells you the next one.
        '';
        type = lib.types.bool;
        default = false;
      };

      autoGenerateKeys = lib.mkOption {
        description = ''
          Generate the sbctl keys in /var/lib/sbctl at install time when none
          exist yet (same as running `sbctl create-keys`). Enrolling them in
          the firmware stays manual (`sbctl enroll-keys -m -f`).
        '';
        type = lib.types.bool;
        default = false;
      };
    };

    eac = {
      enable = lib.mkOption {
        description = ''
          Add a separate "NixOS EAC" boot entry meant for Easy Anti-Cheat
          Linux v2 games (eacnix). It boots NixOS userspace on a kernel signed
          by openSUSE or CachyOS; your normal entry and kernel are not
          touched. Needs UEFI, Secure Boot ON in the firmware and a TPM 2.0.
          Whether EAC accepts this setup is not confirmed by Epic yet.

          With Limine, the "eac" specialisation also shows in Limine's menu.
          Do NOT boot it from there (that runs the vendor kernel behind
          Limine, which EAC rejects): use `sudo eac-reboot` or the
          "NixOS EAC" firmware entry.
        '';
        type = lib.types.bool;
        default = false;
      };

      vendor = lib.mkOption {
        description = ''
          Whose signed kernel the EAC entry boots:
          "opensuse" (Tumbleweed's kernel behind its own signed systemd-boot:
          no shim, no MOK, but openSUSE's CA must be in the firmware db, which
          `roudix-secureboot enroll` does once the CA is in place: rebuild
          with this vendor first, see docs/secure-boot-eac.md), or
          "cachyos" (CachyOS's linux-cachyos-eac behind CachyOS's signed
          systemd-boot, the same way with the CachyOS EAC CA; CachyOS says
          Epic accepts its key, check Epic's list yourself). Both cover
          NVIDIA (open modules, Turing and newer; CachyOS also has the
          proprietary 580 branch for older GPUs) and signed out-of-tree
          modules (`kmps`).
        '';
        type = lib.types.enum [ "opensuse" "cachyos" ];
        default = "opensuse";
      };

      extraCaVendors = lib.mkOption {
        description = ''
          Also put the OTHER vendor's Secure Boot CA in the firmware db (next
          to the one of `vendor`), so that trying the other vendor later only
          needs a rebuild: no new trip through the firmware's Setup Mode.
          The CA is only a certificate in sbctl's `keys/custom/db`; it does
          not install or boot that vendor's kernel. Set it BEFORE
          `roudix-secureboot enroll`: a CA added after the keys are enrolled
          only reaches the firmware with another Setup Mode + enroll.
          Each extra CA makes the firmware trust that vendor's signed binaries,
          so only list a vendor you may actually boot.
        '';
        type = lib.types.listOf (lib.types.enum [ "opensuse" "cachyos" ]);
        default = [ ];
        example = [ "cachyos" ];
      };

      kmps = lib.mkOption {
        description = ''
          Out-of-tree modules to load in the EAC entry from the vendor's
          signed builds: openSUSE's `bcachefs` and `v4l2loopback`, CachyOS's
          `r8125` and `zfs` (only the kernel module; the userspace tools come
          from NixOS's zfs). A module built locally (the normal entry's
          v4l2loopback, say) can't load there: the kernel refuses modules it
          didn't sign.
        '';
        type = lib.types.listOf (lib.types.enum [ "bcachefs" "v4l2loopback" "r8125" "zfs" ]);
        default = [ ];
        example = [ "v4l2loopback" ];
      };

      addToBootOrder = lib.mkOption {
        description = ''
          List "NixOS EAC" in the firmware boot menu (appended behind another
          OS entry; your default stays first). Without it, reach the entry
          with `sudo eac-reboot` (one-shot).
        '';
        type = lib.types.bool;
        default = false;
      };

      generations = lib.mkOption {
        description = "EAC generations kept on the ESP, for rollback.";
        type = lib.types.ints.positive;
        default = 3;
      };
    };
  };

  config = lib.mkIf cfg.enable (lib.mkMerge [

    # ── roudix-secureboot (Limine and systemd-boot) ───────────────────────
    {
      environment.systemPackages = [ roudixSecureboot ];
    }

    # ── Secure Boot (Limine signed with sbctl / systemd-boot via lanzaboote) ──
    (lib.mkIf cfg.secureBoot.enable {
      assertions = [
        {
          assertion = !(systemdBoot && cfg.eac.enable);
          message = "roudix.boot.eac with Secure Boot is only supported on Limine for now: lanzaboote replaces systemd-boot's installer, which eacnix hooks into. Use bootloader = \"limine\" or turn eac off.";
        }
      ];

      boot.loader.limine.secureBoot = lib.mkIf limine {
        enable = true;
        autoGenerateKeys = cfg.secureBoot.autoGenerateKeys;
      };

      environment.systemPackages = [ pkgs.sbctl ];
    })

    # systemd-boot: lanzaboote takes over the install (it replaces
    # systemd-boot's own installer; configurationLimit set in boot.nix still
    # applies). Keys live in /var/lib/sbctl, same as the Limine path.
    (lib.mkIf (cfg.secureBoot.enable && systemdBoot) {
      boot.loader.systemd-boot.enable = lib.mkForce false;
      boot.lanzaboote = {
        enable = true;
        pkiBundle = "/var/lib/sbctl";
        autoGenerateKeys.enable = cfg.secureBoot.autoGenerateKeys;
      };
    })

    # ── EAC Linux v2 boot entry (eacnix) ──────────────────────────────────
    (lib.mkIf cfg.eac.enable {
      # `sudo eac-reboot` from a terminal, or the "Reboot into EAC" menu entry /
      # the button on roudix-welcome's EAC page (they run roudix-eac-reboot).
      environment.systemPackages = [ roudixEacReboot eacRebootEntry ];

      eacnix = {
        enable = true;
        vendor = cfg.eac.vendor;
        opensuse.kmps = kmpsOf "opensuse";
        cachyos.kmps = kmpsOf "cachyos";
        boot = {
          generations = cfg.eac.generations;
          addToBootOrder = cfg.eac.addToBootOrder;
          # eacnix hooks systemd-boot's installer by itself; for Limine we do
          # it below, since nixpkgs' Limine module has its own hook.
          install = !limine;
        };
      };

      # Limine: install/refresh the EAC boot path right after Limine's own
      # install. A failure (full ESP, usually) only warns: the previous EAC
      # entries keep working and the switch is not failed over a secondary path.
      boot.loader.limine.extraInstallCommands = lib.mkIf limine (lib.mkAfter ''
        if ! ${config.system.build.eacnix.installCommand}; then
          echo "warning: eacnix: the eac boot path was not updated (see above)." >&2
        fi
      '');

      # The vendor's boot path starts from its own CA, which the firmware has to
      # hold in its db. sbctl enrolls what is in keys/custom/db with
      # `enroll-keys --custom` (roudix-secureboot enroll does that); this puts the
      # CA there on activation, so rebuild with this vendor BEFORE enrolling.
      systemd.tmpfiles.rules =
        [ "d /var/lib/sbctl/keys/custom/db 0700 root root -" ]
        ++ map (cert: "C+ /var/lib/sbctl/keys/custom/db/${caFile} - - - - ${cert}")
          config.system.build.eacnix.dbCerts
        ++ map (v: "C+ /var/lib/sbctl/keys/custom/db/${caFiles.${v}} - - - - ${config.system.build.eacnix.vendorCaCerts.${v}}")
          extraCaVendors;

      # NVIDIA: both vendors ship signed NVIDIA modules, so the EAC entry runs
      # them with the userspace of the same version. The flavour follows
      # hardware.nvidiaOpen (open modules = Turing and newer; the proprietary
      # ones only exist for older GPUs, from CachyOS).
      eacnix.nvidia = lib.mkIf nvidia {
        enable = true;
        flavor = if config.hardware.nvidiaOpen then "open" else "proprietary";
      };

      assertions = [
        {
          assertion = (nvidia && opensuse) -> config.hardware.nvidiaOpen;
          message = "roudix.boot.eac.vendor = \"opensuse\" only has NVIDIA's open modules (Turing and newer). For an older GPU use vendor = \"cachyos\" (it has the proprietary 580 branch).";
        }
        {
          assertion = lib.all (k: lib.elem k vendorKmps.${cfg.eac.vendor}) cfg.eac.kmps;
          message = "roudix.boot.eac.kmps has modules the vendor \"${cfg.eac.vendor}\" doesn't sign (openSUSE: ${toString vendorKmps.opensuse}; CachyOS: ${toString vendorKmps.cachyos}).";
        }
        {
          assertion = cfg.eac.addToBootOrder -> config.boot.loader.efi.canTouchEfiVariables;
          message = "roudix.boot.eac.addToBootOrder needs boot.loader.efi.canTouchEfiVariables (without it the firmware entry is never created).";
        }
      ];

      warnings =
        lib.optional (!cfg.secureBoot.enable) ''
          roudix.boot.eac.enable is on but roudix.boot.secureBoot.enable is off.
          EAC Linux v2 needs Secure Boot ON in the firmware, and an unsigned
          Limine cannot boot with Secure Boot on. Enable roudix.boot.secureBoot
          (docs/secure-boot-eac.md) or the normal entry stops booting the day
          you turn Secure Boot on.
        ''
        ++ lib.optional nvidia ''
          roudix.boot.eac with NVIDIA is new and untested on real hardware: if
          the EAC entry comes up without the NVIDIA driver, try the other
          vendor (the normal entry is not affected either way).
        ''
        ++ lib.optional (nvidia && config.hardware.nvidiaLaptop) ''
          roudix.boot.eac: hybrid NVIDIA laptops (hardware.nvidiaLaptop) are not
          covered by eacnix's tests; the EAC entry may come up without the NVIDIA
          GPU (PRIME offload). The normal entry is not affected.
        '';
    })
  ]);
}
