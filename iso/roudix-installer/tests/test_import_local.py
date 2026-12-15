"""
Tests of the import of a previous Roudix's local.nix / *-custom.nix (import_local.py,
the runner steps and the TUI question). No GTK, no root, no network.

    python3 -m unittest discover -s iso/roudix-installer/tests -v
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ["ROUDIX_NO_GEOIP"] = "1"

from roudix_installer import i18n, import_local, tui  # noqa: E402
from roudix_installer.runner import InstallRunner  # noqa: E402
from roudix_installer.state import InstallState  # noqa: E402

try:
    from test_tui import Scripted  # noqa: E402
except ImportError:  # run on its own from another directory
    Scripted = None


_lang_before = None


def setUpModule():
    """The messages asserted below are the English source strings: another test may have left
    a translation active (and the catalogs exist once scripts/i18n.sh compile has run)."""
    global _lang_before
    _lang_before = i18n.LANG
    i18n.set_lang("en")


def tearDownModule():
    i18n.set_lang(_lang_before or "en")


def write(root: Path, rel: str, text: str = "{ }\n"):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def old_roudix(root: Path, host="roudix"):
    write(root, f"hosts/{host}/local.nix", "# mine\n")
    write(root, f"hosts/{host}/firewall.local.nix", "# fw\n")
    write(root, f"hosts/{host}/hardware-configuration.nix", "# old hw\n")   # never imported
    write(root, f"hosts/{host}/username.nix", '"old"\n')                    # never imported
    write(root, "modules/home/local.nix", "# home\n")
    write(root, "modules/home/niri-custom.nix", "# niri\n")
    write(root, "modules/home/umbriel-custom.nix", "# umbriel\n")
    write(root, "modules/home/niri-custom.nix.example", "# example\n")      # not a personal file
    write(root, "modules/system/boot/boot.local.nix", "# boot\n")
    return root


class CollectTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name)
        self.addCleanup(self._t.cleanup)

    def test_collects_local_and_custom_but_not_hardware_username_or_examples(self):
        src = old_roudix(self.tmp / "src")
        self.assertEqual(sorted(import_local.collect(src, "roudix")), sorted([
            "hosts/roudix/local.nix", "hosts/roudix/firewall.local.nix", "modules/home/local.nix",
            "modules/home/niri-custom.nix", "modules/home/umbriel-custom.nix",
            "modules/system/boot/boot.local.nix",
        ]))

    def test_only_the_chosen_host(self):
        src = old_roudix(self.tmp / "src")
        write(src, "hosts/nixie/local.nix")
        self.assertNotIn("hosts/nixie/local.nix", import_local.collect(src, "roudix"))
        s = import_local.inspect(src, "roudix")
        self.assertEqual(s.other_hosts, ["nixie"])

    def test_skips_symlinks_binary_and_huge_files(self):
        src = old_roudix(self.tmp / "src")
        secret = write(self.tmp, "outside/secret.nix", "secret\n")
        (src / "modules/home/mango-custom.nix").symlink_to(secret)
        (src / "modules/home/hyprland-custom.nix").write_bytes(b"\0\1\2binary")
        (src / "modules/home/big-custom.nix").write_text("x" * (import_local.MAX_FILE_BYTES + 1))
        got = import_local.collect(src, "roudix")
        for rel in ("mango-custom", "hyprland-custom", "big-custom"):
            self.assertFalse(any(rel in g for g in got), rel)

    def test_empty_tree(self):
        (self.tmp / "empty").mkdir()
        self.assertEqual(import_local.collect(self.tmp / "empty", "roudix"), [])


class SnapshotRestoreTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name)
        self.addCleanup(self._t.cleanup)
        self.src = old_roudix(self.tmp / "src")

    def test_snapshot_survives_the_source_disappearing(self):
        snap, rels = import_local.snapshot(self.src, "roudix", self.tmp / "snap")
        import shutil
        shutil.rmtree(self.src)               # the disk was wiped
        new = self.tmp / "new"
        write(new, "hosts/roudix/local.nix", "# generated\n")
        done = dict(import_local.restore(snap, rels, new))
        self.assertEqual((new / "hosts/roudix/local.nix").read_text(), "# mine\n")
        self.assertTrue(done["hosts/roudix/local.nix"])            # replaced a generated file …
        self.assertEqual((new / "hosts/roudix/local.nix.installer.bak").read_text(), "# generated\n")
        self.assertEqual((new / "modules/home/niri-custom.nix").read_text(), "# niri\n")
        self.assertFalse(done["modules/home/niri-custom.nix"])     # … and created a new one

    def test_identical_file_is_not_backed_up(self):
        snap, rels = import_local.snapshot(self.src, "roudix", self.tmp / "snap")
        new = self.tmp / "new"
        write(new, "modules/home/local.nix", "# home\n")
        import_local.restore(snap, rels, new)
        self.assertFalse((new / "modules/home/local.nix.installer.bak").exists())

    def test_restore_refuses_paths_outside_the_tree(self):
        snap = self.tmp / "snap"
        write(snap, "evil.nix", "x")
        new = self.tmp / "new"
        new.mkdir()
        self.assertEqual(import_local.restore(snap, ["../evil.nix", "/etc/passwd"], new), [])
        self.assertFalse((self.tmp / "evil.nix").exists())


class FindSourcesTests(unittest.TestCase):
    def test_forced_source_comes_first_and_empty_ones_are_dropped(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            good, empty = old_roudix(d / "good"), d / "empty"
            empty.mkdir()
            with mock.patch.dict(os.environ, {import_local.ENV_SOURCE: str(good)}), \
                    mock.patch.object(import_local, "candidate_dirs", return_value=[empty]):
                found = import_local.find_sources("roudix")
            self.assertEqual([s.path for s in found], [good])


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name)
        self.addCleanup(self._t.cleanup)
        self.src = old_roudix(self.tmp / "src")
        self.logs = []

    def runner(self, **kw):
        s = InstallState()
        s.hostname = "roudix"
        for k, v in kw.items():
            setattr(s, k, v)
        return InstallRunner(s, log=self.logs.append, status=lambda *_: None)

    def test_off_by_default(self):
        r = self.runner()
        r._snapshot_local()
        self.assertIsNone(r._import_dir)
        r._apply_local(self.tmp)           # no-op
        self.assertEqual(self.logs, [])

    def test_snapshot_then_apply(self):
        r = self.runner(import_local=True, import_source=str(self.src))
        r._snapshot_local()
        self.addCleanup(lambda: __import__("shutil").rmtree(r._import_dir, ignore_errors=True))
        new = self.tmp / "new"
        write(new, "hosts/roudix/local.nix", "# generated\n")
        r._apply_local(new)
        self.assertEqual((new / "hosts/roudix/local.nix").read_text(), "# mine\n")
        self.assertTrue((new / "modules/home/umbriel-custom.nix").is_file())
        self.assertFalse((new / "hosts/roudix/username.nix").exists())
        self.assertFalse((new / "hosts/roudix/hardware-configuration.nix").exists())

    def test_missing_source_warns_but_never_fails(self):
        r = self.runner(import_local=True, import_source=str(self.tmp / "nope"))
        r._snapshot_local()
        self.assertIsNone(r._import_dir)
        self.assertTrue(any("not readable" in l for l in self.logs))

    def test_source_without_files_warns(self):
        (self.tmp / "empty").mkdir()
        r = self.runner(import_local=True, import_source=str(self.tmp / "empty"))
        r._snapshot_local()
        self.assertEqual(r._import_rels, [])
        self.assertTrue(any("no local.nix" in l for l in self.logs))

    def test_existing_mode_defaults_to_the_checkout_about_to_be_moved_aside(self):
        from roudix_installer import existing_nixos
        s = InstallState()
        s.mode, s.username = existing_nixos.MODE_EXISTING, "tester"
        r = InstallRunner(s, log=self.logs.append, status=lambda *_: None)
        with mock.patch.object(existing_nixos, "config_dir_for", return_value=self.src):
            self.assertEqual(r._import_source(), self.src)

    def test_imported_files_are_force_added_to_git(self):
        r = self.runner(import_local=True, import_source=str(self.src))
        r._snapshot_local()
        self.addCleanup(lambda: __import__("shutil").rmtree(r._import_dir, ignore_errors=True))
        files = r._force_add_files()
        self.assertIn("modules/home/niri-custom.nix", files)      # gitignored, would be invisible to Nix
        self.assertIn("hosts/roudix/firewall.local.nix", files)
        self.assertEqual(len(files), len(set(files)))             # no duplicate of local.nix

    def test_snapshot_dir_removed_after_run(self):
        r = self.runner(import_local=True, import_source=str(self.src), dry_run=True)
        with mock.patch.object(r, "_dry_run", side_effect=lambda: None):
            self.assertTrue(r.run())
        self.assertIsNone(r._import_dir)


@unittest.skipIf(Scripted is None, "test_tui not importable")
class TuiStepTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.src = old_roudix(Path(self._t.name) / "src")
        self.addCleanup(self._t.cleanup)
        self.found = [import_local.inspect(self.src, "roudix")]

    def run_step(self, rules, mode="fresh", found=None):
        state = InstallState()
        state.mode, state.hostname = mode, "roudix"
        con = Scripted(rules)
        with mock.patch.object(import_local, "find_sources", return_value=self.found if found is None else found), \
                mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(import_local.ENV_SOURCE, None)
            tui.step_import(con, state)
        return state, con

    def test_nothing_found_asks_one_yes_no_question_default_no(self):
        # Git repository / backup archive sources exist even when no old disk is mounted
        state, con = self.run_step({}, found=[])
        self.assertFalse(state.import_local)
        self.assertEqual(len(con.asked), 1)
        self.assertIn("[y/N]", con.asked[0][1])

    def test_fresh_install_default_is_not_to_import(self):
        state, _ = self.run_step({"Import": ""})
        self.assertFalse(state.import_local)

    def test_existing_default_is_to_import(self):
        state, _ = self.run_step({"Import": ""}, mode="existing")
        self.assertTrue(state.import_local)
        self.assertEqual(state.import_source, str(self.src))

    def test_fresh_install_can_pick_the_source(self):
        state, _ = self.run_step({"Import": "1"})
        self.assertTrue(state.import_local)
        self.assertEqual(state.import_source, str(self.src))


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name)
        self.addCleanup(self._t.cleanup)
        self.src = old_roudix(self.tmp / "src")
        write(self.src, "hosts/roudix/hardware-configuration.nix", "# machine\n")
        write(self.src, "hosts/nixie/local.nix", "# other host\n")

    def test_roundtrip_every_host_and_nothing_else(self):
        arc = self.tmp / "backup.tar.gz"
        rels = import_local.make_archive(self.src, arc)
        self.assertIn("hosts/roudix/local.nix", rels)
        self.assertIn("hosts/nixie/local.nix", rels)
        self.assertNotIn("hosts/roudix/hardware-configuration.nix", rels)
        self.assertEqual(oct(arc.stat().st_mode & 0o777), "0o600")
        self.assertFalse(arc.with_name(arc.name + ".part").exists())
        out = import_local.extract_archive(arc)
        self.addCleanup(shutil.rmtree, out, True)
        self.assertEqual(import_local.collect(out, "roudix"), import_local.collect(self.src, "roudix"))
        self.assertEqual((out / "hosts/roudix/local.nix").read_text(), "# mine\n")
        self.assertFalse((out / import_local.MANIFEST).exists())      # informative only, never extracted

    def test_nothing_to_save_is_an_error(self):
        with self.assertRaises(import_local.ImportSourceError):
            import_local.make_archive(self.tmp / "empty", self.tmp / "x.tar.gz")

    def test_hostile_tar_cannot_write_outside(self):
        arc = self.tmp / "evil.tar.gz"
        with tarfile.open(arc, "w:gz") as tf:
            for name in ("../hosts/roudix/local.nix", "/etc/passwd", "hosts/roudix/local.nix",
                         "hosts/roudix/../../evil/local.nix", "hosts/roudix/hardware-configuration.nix"):
                data = b"x"
                ti = tarfile.TarInfo(name)
                ti.size = len(data)
                tf.addfile(ti, io.BytesIO(data))
            link = tarfile.TarInfo("modules/home/local.nix")
            link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
            tf.addfile(link)
        out = import_local.extract_archive(arc)
        self.addCleanup(shutil.rmtree, out, True)
        found = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
        self.assertEqual(found, ["hosts/roudix/local.nix"])
        self.assertFalse((out.parent / "hosts").exists())

    def test_github_zip_with_a_wrapping_directory(self):
        arc = self.tmp / "Roudix-main.zip"
        with zipfile.ZipFile(arc, "w") as zf:
            zf.writestr("Roudix-main/hosts/roudix/local.nix", "# zip\n")
            zf.writestr("Roudix-main/modules/home/niri-custom.nix", "# niri\n")
            zf.writestr("Roudix-main/flake.nix", "{}")
        out = import_local.extract_archive(arc)
        self.addCleanup(shutil.rmtree, out, True)
        self.assertEqual(import_local.collect(out, "roudix"),
                         ["hosts/roudix/local.nix", "modules/home/niri-custom.nix"])

    def test_not_an_archive(self):
        bad = self.tmp / "bad.tar.gz"
        bad.write_bytes(b"not an archive")
        with self.assertRaises(import_local.ImportSourceError):
            import_local.extract_archive(bad)
        self.assertTrue(import_local.is_archive("a/B.TAR.GZ"))
        self.assertFalse(import_local.is_archive("a/local.nix"))

    def test_copy_to_dir_is_readable_as_a_folder_source(self):
        dest = self.tmp / "usb" / "roudix-transfer"
        import_local.copy_to_dir(self.src, dest)
        self.assertEqual(import_local.collect(dest, "roudix"), import_local.collect(self.src, "roudix"))
        found = import_local.resolve_folder(self.tmp / "usb", "roudix")
        self.assertIsNotNone(found)
        self.assertEqual(found.path.name, "roudix-transfer")


class GitTests(unittest.TestCase):
    def test_url_normalisation(self):
        n = import_local.normalize_git_url
        self.assertEqual(n("github.com/me/roudix-files"), "https://github.com/me/roudix-files")
        self.assertEqual(n(" https://gitlab.com/me/x.git "), "https://gitlab.com/me/x.git")
        for bad in ("", "me/roudix", "-oops", "http://github.com/me/x", "ext::sh -c id", "file:///etc",
                    "git@github.com:me/x.git", "https://me:secret@github.com/me/x", "https://a.b/c d/e"):
            with self.subTest(bad), self.assertRaises(import_local.ImportSourceError):
                n(bad)
        self.assertEqual(n("git@github.com:me/x.git", allow_ssh=True), "git@github.com:me/x.git")

    def test_clone_command_is_locked_down_and_the_token_stays_off_the_command_line(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append((cmd, kw))
            return mock.Mock(returncode=0, stderr="")

        with mock.patch.object(import_local.subprocess, "run", fake_run):
            out = import_local.git_clone("github.com/me/files", branch="main", token="s3cret")
        shutil.rmtree(out, ignore_errors=True)
        cmd, kw = calls[0]
        self.assertNotIn("s3cret", " ".join(cmd))
        self.assertIn("protocol.https.allow=always", cmd)
        self.assertIn("core.hooksPath=/dev/null", cmd)
        self.assertEqual(cmd[cmd.index("--") + 1], "https://github.com/me/files")
        self.assertEqual(kw["env"]["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(kw["env"]["GIT_CONFIG_KEY_0"], "http.https://github.com/.extraHeader")
        self.assertIn("Basic", kw["env"]["GIT_CONFIG_VALUE_0"])

    def test_clone_failure_is_readable_and_scrubbed(self):
        err = "fatal: Authentication failed for 'https://github.com/me/files/' token s3cret"
        with mock.patch.object(import_local.subprocess, "run", return_value=mock.Mock(returncode=128, stderr=err)):
            with self.assertRaises(import_local.ImportSourceError) as cm:
                import_local.git_clone("github.com/me/files", token="s3cret")
        self.assertNotIn("s3cret", str(cm.exception))
        self.assertIn("private", str(cm.exception))

    def test_no_git_binary(self):
        with mock.patch.object(import_local.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaises(import_local.ImportSourceError):
                import_local.git_clone("github.com/me/files")

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_backup_then_import_through_a_real_repository(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            remote = d / "remote.git"
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
            src = old_roudix(d / "cfg")
            write(src, "modules/home/niri-custom.nix", "# niri\n")
            with mock.patch.object(import_local, "normalize_git_url", side_effect=lambda u, allow_ssh=False: u):
                self.assertEqual(import_local.git_backup(src, str(remote), d / "work"), "pushed")
                self.assertEqual(import_local.git_backup(src, str(remote), d / "work"), "unchanged")
                (src / "modules/home/niri-custom.nix").unlink()
                self.assertEqual(import_local.git_backup(src, str(remote), d / "work"), "pushed")
            clone = d / "clone"
            subprocess.run(["git", "clone", "-q", str(remote), str(clone)], check=True)
            # the layout of the repository is the layout of the tree: the installer reads it as is
            self.assertEqual(import_local.collect(clone, "roudix"), import_local.collect(src, "roudix"))
            self.assertNotIn("modules/home/niri-custom.nix", import_local.collect(clone, "roudix"))   # mirrored
            self.assertTrue((clone / "README.md").is_file())


class MachineOptionsTests(unittest.TestCase):
    """An imported local.nix may describe another PC: only the hardware of this one is re-applied."""

    EXAMPLE = Path(__file__).resolve().parents[3] / "hosts/roudix/local.nix.example"

    def setUp(self):
        from roudix_installer import config_gen
        self.config_gen = config_gen
        self.old = InstallState()
        self.old.gpu, self.old.nvidia_laptop, self.old.cpu = "nvidia", False, "intel"
        self.old.desktop, self.old.timezone, self.old.browser = "gnome", "Asia/Tokyo", "firefox"
        self.old_text = config_gen.patch_local_nix(self.old, self.EXAMPLE.read_text())

    def test_hardware_is_replaced_and_the_rest_is_left_alone(self):
        here = InstallState()
        here.gpu, here.cpu, here.laptop = "amd", "amd", True
        out = self.config_gen.patch_machine(here, self.old_text)
        for pattern in (r'^\s*hardware\.myGpu\s*=\s*"amd";', r'^\s*hardware\.myCpu\s*=\s*"amd";',
                        r'^\s*roudix\.laptop\.enable\s*=\s*true;', r'^\s*roudix\.desktop\.type\s*=\s*"gnome";',
                        r'^\s*time\.timeZone\s*=\s*"Asia/Tokyo";', r'^\s*roudix\.browsers\s*=\s*\["firefox"\];'):
            self.assertTrue(re.search(pattern, out, re.M), pattern)      # (not assertRegex: it prints the file)

    def test_patch_local_nix_is_unchanged_by_the_split(self):
        text = self.EXAMPLE.read_text()
        s = InstallState()
        s.gpu, s.desktop = "amd", "kde"
        full = self.config_gen.patch_local_nix(s, text)
        self.assertEqual(self.config_gen.patch_machine(s, full), full)       # idempotent
        self.assertTrue(re.search(r'^\s*roudix\.desktop\.type\s*=\s*"kde";', full, re.M))

    def test_runner_applies_this_pcs_hardware_after_the_import(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / "old"
            write(src, "hosts/roudix/local.nix", self.old_text)
            write(src, "modules/system/boot/boot.local.nix", "# partuuids of the old disk\n")
            state = InstallState()
            state.hostname, state.import_local, state.import_source = "roudix", True, str(src)
            state.gpu, state.cpu = "amd", "amd"
            logs = []
            runner = InstallRunner(state, logs.append, lambda *_: None)
            runner._snapshot_local()
            self.assertNotIn("modules/system/boot/boot.local.nix", runner._import_rels)
            new = d / "new"
            write(new, "hosts/roudix/local.nix", "# generated\n")
            runner._apply_local(new)
            text = (new / "hosts/roudix/local.nix").read_text()
            self.assertTrue(re.search(r'^\s*hardware\.myGpu\s*=\s*"amd";', text, re.M))
            self.assertTrue(re.search(r'^\s*roudix\.desktop\.type\s*=\s*"gnome";', text, re.M))
            self.assertFalse((new / "modules/system/boot/boot.local.nix").exists())
            self.assertTrue(any("hardware of this PC applied" in l for l in logs))

    def test_same_pc_keeps_the_old_file_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            write(d / "old", "hosts/roudix/local.nix", self.old_text)
            state = InstallState()
            state.hostname, state.import_local, state.import_source = "roudix", True, str(d / "old")
            state.import_keep_hardware, state.gpu = False, "amd"
            runner = InstallRunner(state, lambda m: None, lambda *_: None)
            runner._snapshot_local()
            write(d / "new", "hosts/roudix/local.nix", "# generated\n")
            runner._apply_local(d / "new")
            self.assertEqual((d / "new/hosts/roudix/local.nix").read_text(), self.old_text)

    def test_cleanup_of_a_wizard_made_clone(self):
        with tempfile.TemporaryDirectory() as d:
            clone = Path(d) / "roudix-import-git-x"
            old_roudix(clone)
            state = InstallState()
            state.hostname, state.import_local, state.import_source = "roudix", True, str(clone)
            state.import_cleanup = str(clone)
            state.dry_run = True
            runner = InstallRunner(state, lambda m: None, lambda *_: None)
            with mock.patch.object(runner, "_dry_run"):
                runner.run()
            self.assertFalse(clone.exists())


@unittest.skipIf(Scripted is None, "test_tui not importable")
class TuiNewSourcesTests(unittest.TestCase):
    def run_step(self, rules, secrets=("",), found=()):
        state = InstallState()
        state.mode, state.hostname = "fresh", "roudix"
        con = Scripted(rules, secrets=list(secrets))
        with mock.patch.object(import_local, "find_sources", return_value=list(found)):
            tui.step_import(con, state)
        return state, con

    def test_git_source(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        clone = old_roudix(Path(t.name) / "clone")
        rules = {"earlier Roudix": "y", "Import local.nix": "1", "Repository URL": "github.com/me/files"}
        with mock.patch.object(import_local, "git_clone", return_value=clone) as gc:
            state, _ = self.run_step(rules)
        self.assertEqual(gc.call_args.args[0], "github.com/me/files")
        self.assertTrue(state.import_local)
        self.assertEqual((state.import_source, state.import_kind), (str(clone), "git"))
        self.assertEqual(state.import_cleanup, str(clone))
        self.assertEqual(state.import_label, "github.com/me/files")
        self.assertTrue(state.import_keep_hardware)

    def test_archive_source(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            arc = d / "mine.tar.gz"
            import_local.make_archive(old_roudix(d / "cfg"), arc)
            state, _ = self.run_step({"earlier Roudix": "y", "Import local.nix": "2", "Path of the": str(arc)})
            self.addCleanup(shutil.rmtree, state.import_source, True)
            self.assertTrue(state.import_local)
            self.assertEqual(state.import_kind, "archive")
            self.assertEqual(state.import_label, "mine.tar.gz")

    def test_bad_repository_then_giving_up(self):
        rules = {"earlier Roudix": "y", "Import local.nix": "1", "Repository URL": "github.com/me/files",
                 "Try again": "n"}
        with mock.patch.object(import_local, "git_clone", side_effect=import_local.ImportSourceError("nope")):
            state, con = self.run_step(rules)
        self.assertFalse(state.import_local)
        self.assertIn("nope", con.transcript)

    def _asked_sections(self, keep_hardware):
        from roudix_installer import questions
        state = InstallState()
        state.mode, state.hostname = "fresh", "roudix"
        state.import_local, state.import_keep_hardware = True, keep_hardware
        ctx = questions.make_ctx(state, False)
        questions.prepare(state, ctx)
        tui.ask_options(Scripted({}), state, ctx)
        sections = {q.id: q.section for q in questions.build()}
        return {sections[i] for i in ctx.asked}

    def test_imported_files_answer_everything_but_this_pcs_hardware(self):
        self.assertEqual(self._asked_sections(True) - {"Hardware", "RGB"}, set())
        self.assertIn("Hardware", self._asked_sections(True))

    def test_same_pc_asks_nothing_at_all(self):
        self.assertEqual(self._asked_sections(False), set())

    def test_without_import_every_section_is_asked(self):
        from roudix_installer import questions
        state = InstallState()
        state.mode, state.hostname = "fresh", "roudix"
        ctx = questions.make_ctx(state, False)
        questions.prepare(state, ctx)
        tui.ask_options(Scripted({}), state, ctx)
        self.assertGreater(len({q.section for q in questions.build() if q.id in ctx.asked}), 3)


if __name__ == "__main__":
    unittest.main()
