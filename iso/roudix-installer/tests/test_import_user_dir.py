"""/etc/roudix-user in backups: saved from outside the checkout, never restored into it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from roudix_installer import import_local as il  # noqa: E402


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_round_trip(tmp_path):
    cfg, user = tmp_path / "cfg", tmp_path / "user"
    write(cfg / "hosts/roudix/local.nix", "{ }")
    for rel in ("flake.nix", "flake.lock", "modules/a.nix", "home/h.nix"):
        write(user / rel, rel)
    archive = tmp_path / "b.tar.gz"
    rels = il.make_archive(cfg, archive, user_dir=user)
    assert "roudix-user/modules/a.nix" in rels and "roudix-user/home/h.nix" in rels

    snap = il.extract_archive(archive, tmp_path / "snap")
    assert sorted(il.collect(snap, "*")) == sorted(rels)

    # without a user_dir nothing of roudix-user/ is written anywhere
    il.restore(snap, rels, tmp_path / "new")
    assert not (tmp_path / "new/roudix-user").exists()

    write(tmp_path / "etc/flake.nix", "old")
    il.restore(snap, rels, tmp_path / "new2", user_dir=tmp_path / "etc")
    assert (tmp_path / "etc/modules/a.nix").read_text() == "modules/a.nix"
    assert (tmp_path / "etc/flake.nix.installer.bak").read_text() == "old"
    assert not (tmp_path / "new2/roudix-user").exists()


def test_symlink_out_of_user_dir_is_skipped(tmp_path):
    write(tmp_path / "secret.nix", "x")
    user = tmp_path / "user"
    (user / "modules").mkdir(parents=True)
    (user / "modules/leak.nix").symlink_to(tmp_path / "secret.nix")
    assert il.collect(tmp_path / "cfg", "*", user) == []
