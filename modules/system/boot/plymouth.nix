{ lib, config, pkgs, ... }:
let
  cfg = config.roudix.boot.plymouth;
  roudixPlymouth = pkgs.callPackage ../../../pkgs/roudix-plymouth { };
in
{
  options.roudix.boot.plymouth = {
    enable = lib.mkOption {
      description = ''
        Roudix boot splash (Plymouth): the Roudix logo on the boot-menu brown,
        with a progress bar and a disk-encryption (LUKS) password prompt.
      '';
      type = lib.types.bool;
      default = true;
    };

    theme = lib.mkOption {
      description = ''
        Which splash to show:
          roudix           logo with a gentle pulse (default)
          roudix-spin      logo turning slowly
          roudix-gradient  warm gradient background, glow pulsing behind the logo
          roudix-ember     embers rising, progress ring, logo in a growing
                           glow (the showy one)
          roudix-panda     Pandoudix, the mascot (waves on boot, sleeps on
                           shutdown, teary when a message shows up)
          roudix-dots      logo with five bouncing dots, no progress bar
          roudix-orbit     logo inside a ring of dots, a comet runs around it
          roudix-sonar     rings spreading from the logo like a sonar ping,
                           thin progress bar
          roudix-supernova a star ignites into the logo, then a shock wave and
                           sparks, thin progress bar
          roudix-light     light theme: cream background, orange progress
                           line along the bottom of the screen
      '';
      type = lib.types.enum [
        "roudix" "roudix-spin" "roudix-gradient" "roudix-ember" "roudix-panda"
        "roudix-dots" "roudix-orbit" "roudix-sonar" "roudix-light" "roudix-supernova"
      ];
      default = "roudix";
    };

    shutdownDelay = lib.mkOption {
      description = ''
        Seconds the splash keeps animating before power-off / reboot. A fast
        shutdown otherwise stops Plymouth almost at once, leaving a frozen
        frame on screen. 0 disables the delay.
      '';
      type = lib.types.ints.unsigned;
      default = 10;
    };

    quiet = lib.mkOption {
      description = ''
        Hide kernel / initrd messages during boot so the splash is not drawn
        over by text (adds "quiet" and lowers the console log level). Turn it
        off to debug a boot problem; the splash itself can be skipped by
        removing "splash" from the kernel command line in the boot menu.
      '';
      type = lib.types.bool;
      default = true;
    };
  };

  config = lib.mkIf (config.roudix.boot.enable && cfg.enable) {
    boot.plymouth = {
      enable = true;
      theme = cfg.theme;
      themePackages = [ roudixPlymouth ];
    };

    # Appended after the upstream "plymouth show-splash": systemd waits for these
    # units before it powers off, so the animation has time to play.
    systemd.services = lib.mkIf (cfg.shutdownDelay > 0) (lib.genAttrs
      [ "plymouth-poweroff" "plymouth-reboot" "plymouth-halt" ]
      (_: {
        serviceConfig.ExecStartPost = [
          "${pkgs.coreutils}/bin/sleep ${toString cfg.shutdownDelay}"
        ];
      }));

    boot.consoleLogLevel = lib.mkIf cfg.quiet (lib.mkDefault 0);
    boot.kernelParams = lib.mkIf cfg.quiet [ "quiet" "udev.log_level=3" ];
  };
}
