## _rules-dms.nix — Umbriel: [[layer_rule]] for Dux Shell (DMS), the
## counterpart of the noctalia-* rules in _rules.nix. Lists merge across
## files by the module system. Only imported when shell = "dms".
##
## ⚠ Namespaces taken from the niri DMS rules (dms:bar / dms:dock): verify
## with `umbriel` layer listing in a DMS session.
{ ... }:
{
  programs.umbriel.settings.layer_rule = [
    {
      match.namespace = "^dms:(bar|dock)$";
      blur = true;
      blur_ignore_alpha = 0.5;
      blur_popups = true;
    }
  ];
}
