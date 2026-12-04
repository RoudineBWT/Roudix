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
#  * roudix.boot.eac         adds eacnix's "NixOS EAC" entry: Fedora's or
#                            Bazzite's signed kernel behind Fedora's
#                            Microsoft-signed shim, or openSUSE's signed kernel
#                            behind openSUSE's signed systemd-boot (no shim, no
#                            MOK, openSUSE's CA in the firmware db), measured
#                            by the TPM.
let
  cfg = config.roudix.boot;
  limine = cfg.bootloader == "limine";
  systemdBoot = cfg.bootloader == "systemd-boot";
  nvidia = config.hardware.myGpu == "nvidia";
  opensuse = cfg.eac.vendor == "opensuse";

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
      ROUDIX_EAC_VENDOR = cfg.eac.vendor;
    };
    text = builtins.readFile ./roudix-secureboot.sh;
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
          by Fedora or Universal Blue; your normal entry and kernel are not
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
          "fedora" (nothing to enroll),
          "bazzite" (the OGC kernel; needs Universal Blue's key enrolled once
          as a MOK with `sudo eacnix-enroll-mok`), or
          "opensuse" (Tumbleweed's kernel behind its own signed systemd-boot:
          no shim, no MOK, but openSUSE's CA must be in the firmware db, which
          `roudix-secureboot enroll` does once the CA is in place: rebuild
          with this vendor first, see docs/secure-boot-eac.md). openSUSE also
          covers NVIDIA (Turing and newer) and, with `kmps`, v4l2loopback and
          bcachefs.
        '';
        type = lib.types.enum [ "fedora" "bazzite" "opensuse" ];
        default = "fedora";
      };

      kmps = lib.mkOption {
        description = ''
          With vendor = "opensuse": out-of-tree modules to load in the EAC
          entry from openSUSE's signed builds. A module built locally (the
          normal entry's v4l2loopback, say) can't load there: the kernel
          refuses modules it didn't sign.
        '';
        type = lib.types.listOf (lib.types.enum [ "bcachefs" "v4l2loopback" ]);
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
      eacnix = {
        enable = true;
        vendor = cfg.eac.vendor;
        opensuse.kmps = cfg.eac.kmps;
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

      # openSUSE's boot path starts from its own CA, which the firmware has to
      # hold in its db. sbctl enrolls what is in keys/custom/db with
      # `enroll-keys --custom` (roudix-secureboot enroll does that); this puts the
      # CA there on activation, so rebuild with this vendor BEFORE enrolling.
      systemd.tmpfiles.rules = lib.mkIf opensuse (
        [ "d /var/lib/sbctl/keys/custom/db 0700 root root -" ]
        ++ map (cert: "C+ /var/lib/sbctl/keys/custom/db/opensuse-secureboot-ca.der - - - - ${cert}")
          config.system.build.eacnix.dbCerts
      );

      # NVIDIA: Fedora ships no signed NVIDIA modules. Universal Blue does (Bazzite
      # vendor) and so does openSUSE, so the EAC entry runs their signed modules
      # and the userspace of the same version. The flavour follows
      # hardware.nvidiaOpen (open modules = Turing and newer; the proprietary
      # ones only exist for older GPUs, on Bazzite's LTS kernel).
      eacnix.nvidia = lib.mkIf (nvidia && (cfg.eac.vendor == "bazzite" || opensuse)) {
        enable = true;
        flavor = if config.hardware.nvidiaOpen then "open" else "proprietary";
      };

      assertions = [
        {
          assertion = nvidia -> cfg.eac.vendor != "fedora";
          message = "roudix.boot.eac with an NVIDIA GPU needs roudix.boot.eac.vendor = \"bazzite\" or \"opensuse\": Fedora ships no signed NVIDIA modules, so the NixOS EAC entry would have no NVIDIA driver.";
        }
        {
          assertion = (nvidia && opensuse) -> config.hardware.nvidiaOpen;
          message = "roudix.boot.eac.vendor = \"opensuse\" only has NVIDIA's open modules (Turing and newer). For an older GPU use vendor = \"bazzite\" (its LTS kernel has the proprietary ones).";
        }
        {
          assertion = cfg.eac.kmps != [ ] -> opensuse;
          message = "roudix.boot.eac.kmps only applies with roudix.boot.eac.vendor = \"opensuse\".";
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
        ++ lib.optional (nvidia && opensuse) ''
          roudix.boot.eac.vendor = "opensuse" with NVIDIA is new and untested on real
          hardware: if the EAC entry comes up without the NVIDIA driver, use
          vendor = "bazzite" (the normal entry is not affected either way).
        ''
        ++ lib.optional (nvidia && config.hardware.nvidiaLaptop) ''
          roudix.boot.eac: hybrid NVIDIA laptops (hardware.nvidiaLaptop) are not
          covered by eacnix's tests; the EAC entry may come up without the NVIDIA
          GPU (PRIME offload). The normal entry is not affected.
        '';
    })
  ]);
}
