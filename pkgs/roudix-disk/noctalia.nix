# roudix-disk drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/common.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, gettext, makeWrapper, util-linux, parted, e2fsprogs, btrfs-progs
, systemd, coreutils, libnotify, roudix-ui-host }:

stdenv.mkDerivation {
  pname = "roudix-disk-noctalia";
  version = "1.0.0";
  src = ./.;

  nativeBuildInputs = [ gettext makeWrapper ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    install -Dm644 roudix-disk.svg $out/share/icons/hicolor/scalable/apps/io.roudix.disk.svg

    # The core is everything above the GUI marker of the GTK app: one source for
    # the disk logic and the root helper. Fails the build if the marker moves.
    grep -q '^# ═══ GUI' roudix-disk.py
    mkdir -p $out/lib/roudix-disk $out/bin
    sed '/^# ═══ GUI/,$d' roudix-disk.py > $out/lib/roudix-disk/roudix_disk_core.py
    install -Dm644 ${../roudix-ui/roudix_ui.py} $out/lib/roudix-disk/roudix_ui.py

    { echo '#!${python3}/bin/python3'; tail -n +2 roudix-disk-noctalia.py; } > $out/bin/roudix-disk-noctalia
    chmod +x $out/bin/roudix-disk-noctalia
    # pkexec has to run the wrapper, which sets PATH for parted/mkfs/...
    substituteInPlace $out/bin/roudix-disk-noctalia \
      --replace-fail 'SELF = "@self@"' "SELF = \"$out/bin/roudix-disk-noctalia\""

    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-disk.mo" "$po"
    done

    wrapProgram $out/bin/roudix-disk-noctalia \
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host} \
      --suffix XDG_DATA_DIRS : $out/share \
      --prefix PATH : ${lib.makeBinPath [ util-linux parted e2fsprogs btrfs-progs systemd coreutils libnotify ]}
    runHook postInstall
  '';

  meta = {
    description = "Roudix Disks with the Noctalia toolkit";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-disk-noctalia";
  };
}
