{ lib, config, pkgs, ... }:
let
  cfg = config.roudix.boot.hibernation;
  sf = cfg.swapFile;
  swap = import ./hibernation-swap.nix;
  resumeDevice = swap.resumeDevice config.swapDevices;
  # An explicit boot.resumeDevice (set by hand or by the installer) means the
  # user already made a choice: never mask hibernation behind their back.
  resumeDeclared = config.boot.resumeDevice != "";
in
{
  options.roudix.boot.hibernation.enable = lib.mkOption {
    description = ''
      Enable system hibernation (S4 / suspend-to-disk).

      Off by default: nixos-generate-config fills swapDevices but never
      boot.resumeDevice, so without it the kernel has no resume= and a
      "hibernate" ends in a cold boot with the session lost. NVIDIA Blackwell
      (RTX 5000) with the proprietary 580+ driver also fails to survive S4.

      While this is off (and boot.resumeDevice is not set by hand), the
      hibernate / hybrid-sleep / suspend-then-hibernate targets are masked, so
      the action fails cleanly instead of losing the session. S3 suspend is
      unaffected.

      When on, boot.resumeDevice defaults to the first on-disk swap device
      (zram excluded). Override with:
        boot.resumeDevice = "/dev/disk/by-uuid/<swap UUID>";
    '';
    type = lib.types.bool;
    default = false;
  };

  # ── Already-installed systems: a swap FILE instead of a partition ──────────
  # The installer's Hibernation switch makes a swap partition, which an existing install
  # does not have (and nobody repartitions for this). A swap file works too, with one extra
  # step: the kernel needs the file's physical offset (resume_offset=), which only exists once
  # the file has been created. So it takes two rebuilds:
  #   1. roudix.boot.hibernation.enable = true;
  #      roudix.boot.hibernation.swapFile.enable = true;
  #      roudix.boot.hibernation.swapFile.size = 16;     # GiB, at least your RAM
  #      -> rebuild (the file is created at activation)
  #   2. sudo roudix-hibernation offset                  # prints the number
  #      roudix.boot.hibernation.swapFile.resumeOffset = <that number>;
  #      -> rebuild, reboot, then `systemctl hibernate`
  # zram stays the first swap in use (priority 100); the file only takes the overflow and
  # the hibernation image.
  options.roudix.boot.hibernation.swapFile = {
    enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Hold the hibernation image in a swap file (for systems installed without a swap partition). Needs roudix.boot.hibernation.enable.";
    };
    size = lib.mkOption {
      type = lib.types.ints.positive;
      default = 16;
      description = "Swap file size in GiB. Should be at least as big as your RAM.";
    };
    path = lib.mkOption {
      type = lib.types.str;
      default = "/var/lib/swapfile";
      description = "Where the swap file lives. On btrfs NixOS creates it with `btrfs filesystem mkswapfile` (no copy-on-write, no compression).";
    };
    resumeOffset = lib.mkOption {
      type = lib.types.nullOr lib.types.ints.unsigned;
      default = null;
      description = "Physical offset of the swap file, from `sudo roudix-hibernation offset`. Null until the file exists.";
    };
  };

  config = lib.mkMerge [
    (lib.mkIf (cfg.enable && sf.enable) {
      swapDevices = [
        { device = sf.path; size = sf.size * 1024; }
      ];
      # The device that HOLDS the file (the root filesystem), not the file itself.
      boot.resumeDevice = lib.mkDefault config.fileSystems."/".device;
      boot.kernelParams = lib.optional (sf.resumeOffset != null) "resume_offset=${toString sf.resumeOffset}";
      environment.systemPackages = [
        (pkgs.writeShellApplication {
          name = "roudix-hibernation";
          runtimeInputs = [ pkgs.coreutils pkgs.gawk pkgs.e2fsprogs pkgs.btrfs-progs ];
          text = ''
            path=${lib.escapeShellArg sf.path}
            case "''${1:-offset}" in
              offset)
                [ -f "$path" ] || { echo "$path does not exist yet: rebuild first (swapFile.enable = true)." >&2; exit 1; }
                if [ "$(stat -f -c %T "$path")" = btrfs ]; then
                  btrfs inspect-internal map-swapfile -r "$path"
                else
                  filefrag -v "$path" | awk '$1 == "0:" { gsub(/\./, "", $4); print $4; exit }'
                fi
                ;;
              status)
                echo "resume device : $(cat /sys/power/resume)"
                echo "resume_offset : $(cat /sys/power/resume_offset)"
                echo "kernel cmdline: $(tr ' ' '\n' < /proc/cmdline | grep -E '^resume' | tr '\n' ' ')"
                swapon --show
                ;;
              *) echo "usage: roudix-hibernation [offset|status]" >&2; exit 2 ;;
            esac
          '';
        })
      ];
    })

    (lib.mkIf (cfg.enable && sf.enable && sf.resumeOffset == null) {
      warnings = [
        ''
          roudix.boot.hibernation.swapFile is on but resumeOffset is not set: hibernation
          cannot resume yet. After this rebuild, run `sudo roudix-hibernation offset`, put
          the number in roudix.boot.hibernation.swapFile.resumeOffset and rebuild again.
        ''
      ];
    })

    (lib.mkIf (!cfg.enable && !resumeDeclared) {
      systemd.targets.hibernate.enable = false;
      systemd.targets.hybrid-sleep.enable = false;
      systemd.targets.suspend-then-hibernate.enable = false;
    })

    (lib.mkIf (cfg.enable && resumeDevice != null) {
      boot.resumeDevice = lib.mkDefault resumeDevice;
    })

    (lib.mkIf (cfg.enable && swap.noDiskSwap config.swapDevices && !resumeDeclared) {
      warnings = [
        ''
          roudix.boot.hibernation.enable is on but no usable on-disk swap was
          found (zram does not count). Declare a swap partition at least as
          large as your RAM in swapDevices, or turn the option off.
        ''
      ];
    })

    (lib.mkIf (cfg.enable && swap.onlySwapFile config.swapDevices && !resumeDeclared) {
      warnings = [
        ''
          roudix.boot.hibernation.enable is on but the only on-disk swap is a
          file. A file cannot carry boot.resumeDevice alone: set
          boot.resumeDevice to the device holding the file and add
          resume_offset=<offset> to boot.kernelParams, or use a swap partition.
        ''
      ];
    })
  ];
}
