{ config, lib, username, ... }:
{
  options.roudix.nix.trustUser = lib.mkOption {
    type = lib.types.bool;
    default = true;
    description = ''
      Add the main user to nix.settings.trusted-users.

      A trusted user can pass extra substituters and disable signature
      checks on the command line, which is root-equivalent for the Nix store.
      Convenient on a single-user gaming PC (no `--accept-flake-config`
      prompts, `nix copy` from the user account), but turn it off on a
      machine that other people use or that runs untrusted code under this
      account.
    '';
  };

  config.nix.settings.trusted-users =
    [ "root" ] ++ lib.optional config.roudix.nix.trustUser username;
}
