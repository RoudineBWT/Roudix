"""
Reinstalling Roudix: bring back the personal files of the previous one.

These files are gitignored, so a fresh clone never has them — until now a
reinstall (or a "convert this NixOS" run over an older Roudix) silently lost
every tweak. What is imported (relative to the repository root):

    hosts/<host>/local.nix              options chosen in the wizard / by hand
    hosts/<host>/firewall.local.nix     written by roudix-firewall
    modules/home/local.nix              Home Manager tweaks
    modules/home/*-custom.nix           niri / mango / umbriel / hyprland blocks
    modules/system/boot/boot.local.nix  other systems in the Limine menu
    roudix-user/...                     /etc/roudix-user: personal flake, NixOS and HM modules

roudix-user/ is the one folder that does not live in the repository: a backup holds it under that
name, an installed system in /etc/roudix-user (`user_dir` below). It is never written into the
checkout.

NOT imported on purpose: hardware-configuration.nix (belongs to this machine,
regenerated) and username.nix (comes from the wizard).

Order of operations, because the source may live on the very disk about to be
wiped: `snapshot()` copies the files into a private temp dir BEFORE anything
destructive; `restore()` writes them into the new tree AFTER the wizard has
generated its own files. The generated file is kept next to it as
`<name>.installer.bak` (gitignored by `*.bak`) so nothing is lost either way.

Where the files can come from (all end up as a plain directory that collect() reads):

    a folder             an old disk / USB stick mounted by hand, or detected (candidate_dirs)
    a Git repository     git_clone(): a repo of the user's own (a fork of Roudix with the files
                         force-added, or the dedicated backup repo made by roudix-transfer)
    an archive           extract_archive(): the .tar.gz made by roudix-transfer, or a GitHub "Download ZIP"

The reverse direction (roudix-transfer, on the installed system) lives here too — make_archive(),
copy_to_dir(), git_backup() — so the installer and the backup tool can never disagree about
WHICH files make up "a Roudix's personal files": roudix-transfer ships a copy of this very file.

Kept free of GTK and of i18n so it can be unit-tested on its own.
"""
import base64
import fnmatch
import glob
import io
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

ENV_SOURCE = "ROUDIX_IMPORT_FROM"
MAX_FILE_BYTES = 1024 * 1024          # a hand-written .nix is a few KiB; refuse anything absurd
MAX_FILES = 256                       # per archive: a real backup holds a few dozen
MANIFEST = "ROUDIX-BACKUP.txt"        # written next to the files by the backup tool; informative only
ARCHIVE_SUFFIXES = (".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar", ".zip")

# Tied to ONE machine, not to the user: other systems of the Limine menu are identified by the
# PARTUUID of this PC's partitions. Left out when the files are imported onto another PC
# (the wizard detects the boot menu of the machine it runs on and writes its own).
MACHINE_FILES = ("modules/system/boot/boot.local.nix",)

# {host} is substituted; the rest are glob patterns. Order = order of the log.
PATTERNS = (
    "hosts/{host}/local.nix",
    "hosts/{host}/firewall.local.nix",
    "hosts/{host}/samba.local.nix",
    "modules/home/local.nix",
    "modules/home/*-custom.nix",
    "modules/system/boot/boot.local.nix",
    "roudix-user/flake.nix",
    "roudix-user/flake.lock",
    "roudix-user/modules/*.nix",
    "roudix-user/home/*.nix",
)

# The installed system's personal flake folder, and its name inside a backup.
USER_DIR = "/etc/roudix-user"
USER_PREFIX = "roudix-user/"

# Where a previous Roudix may be found without asking. `~` is the target user's home.
_STATIC_CANDIDATES = (
    "{cfg}",                       # ~/.config/roudix of the user (installed system)
    "/etc/nixos",                  # ISO installs also leave a copy here
    "/mnt/etc/nixos",              # old root mounted by hand on the live ISO
    "/mnt/home/*/.config/roudix",
)
_MEDIA_ROOTS = ("/run/media/*/*", "/media/*/*", "/media/*", "/mnt/*")
_MEDIA_SUBDIRS = ("", "roudix-transfer", "roudix", "Roudix", ".config/roudix", "etc/nixos", "home/*/.config/roudix")


class ImportSourceError(Exception):
    """A source that cannot be read (bad URL, clone failed, unreadable archive…).
    The message is meant for the user and never contains a token."""


@dataclass
class Source:
    path: Path
    files: list = field(default_factory=list)     # relative paths found for this host
    other_hosts: list = field(default_factory=list)   # hosts/<x> with a local.nix, x != host
    kind: str = "dir"                              # "dir" | "git" | "archive"


def _inside(root: Path, p: Path) -> bool:
    try:
        p.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def locate(root, rel: str, user_dir=None) -> Path:
    """Where `rel` really is: under `root`, or in `user_dir` for roudix-user/ files."""
    if user_dir and rel.startswith(USER_PREFIX):
        return Path(user_dir) / rel[len(USER_PREFIX):]
    return Path(root) / rel


def collect(src: Path, host: str, user_dir=None) -> list:
    """Relative paths of the personal files present in `src` for `host`.
    `user_dir` is where roudix-user/ files are read from (default: inside `src`, as in a backup).
    Only regular files that really live inside their tree (a symlink pointing out of
    it is skipped), small, and text."""
    src = Path(src)
    found = []
    for pattern in PATTERNS:
        pattern = pattern.format(host=host)
        root, prefix = src, ""
        if user_dir and pattern.startswith(USER_PREFIX):
            root, prefix, pattern = Path(user_dir), USER_PREFIX, pattern[len(USER_PREFIX):]
        for hit in sorted(glob.glob(str(root / pattern))):
            p = Path(hit)
            rel = prefix + p.relative_to(root).as_posix()
            if rel in found or p.is_symlink() or not p.is_file() or not _inside(root, p):
                continue
            try:
                if p.stat().st_size > MAX_FILE_BYTES or b"\0" in p.read_bytes()[:4096]:
                    continue
            except OSError:
                continue
            found.append(rel)
    return found


def _other_hosts(src: Path, host: str) -> list:
    out = []
    for hit in sorted(glob.glob(str(Path(src) / "hosts" / "*" / "local.nix"))):
        name = Path(hit).parent.name
        if name != host:
            out.append(name)
    return out


def inspect(src, host: str, kind: str = "dir") -> Source:
    src = Path(src)
    return Source(path=src, files=collect(src, host), other_hosts=_other_hosts(src, host), kind=kind)


def without_machine_files(rels) -> list:
    """`rels` minus the files that only make sense on the PC they were written on."""
    return [r for r in rels if r not in MACHINE_FILES]


def candidate_dirs(user_config_dir=None) -> list:
    """Directories worth looking at, best guess first, de-duplicated."""
    out, seen = [], set()

    def add(p):
        try:
            key = Path(p).resolve()
        except OSError:
            return
        if key not in seen and key.is_dir():
            seen.add(key)
            out.append(Path(p))

    for pat in _STATIC_CANDIDATES:
        if "{cfg}" in pat:
            if user_config_dir:
                add(user_config_dir)
            continue
        for hit in sorted(glob.glob(pat)):
            add(hit)
    for root in _MEDIA_ROOTS:
        for mount in sorted(glob.glob(root)):
            for sub in _MEDIA_SUBDIRS:
                for hit in sorted(glob.glob(os.path.join(mount, sub))):
                    add(hit)
    return out


def resolve_folder(path, host: str):
    """A folder picked by hand: the folder itself, or the usual places inside it (a USB stick with
    `roudix/`, `.config/roudix`, `etc/nixos`…). Returns the Source holding files, or None."""
    base = Path(path)
    for sub in _MEDIA_SUBDIRS:
        for hit in sorted(glob.glob(os.path.join(str(base), sub))):
            if os.path.isdir(hit):
                s = inspect(hit, host)
                if s.files:
                    return s
    return None


def find_sources(host: str, user_config_dir=None, extra=()) -> list:
    """Candidates that actually hold something to import for `host`.
    The forced source (ROUDIX_IMPORT_FROM / --import-from) and `extra` come first."""
    paths = [Path(p) for p in extra if p]
    forced = forced_source()
    if forced:
        paths.insert(0, Path(forced))
    paths += candidate_dirs(user_config_dir)
    out, seen = [], set()
    for p in paths:
        try:
            key = p.resolve()
        except OSError:
            continue
        if key in seen:
            continue
        seen.add(key)
        s = inspect(p, host)
        if s.files:
            out.append(s)
    return out


def forced_source() -> str:
    return os.environ.get(ENV_SOURCE, "").strip()


def snapshot(src, host: str, dest=None):
    """Copy the personal files of `src` into a private temp dir (or `dest`).
    Returns (dir, [relative paths]); the caller removes the dir when done."""
    src = Path(src)
    rels = collect(src, host)
    tmp = Path(dest) if dest else Path(tempfile.mkdtemp(prefix="roudix-import-"))
    for rel in rels:
        target = tmp / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / rel, target)
    return tmp, rels


def restore(snap, rels, dest_root, bak_suffix: str = ".installer.bak", user_dir=None) -> list:
    """Write the snapshot into the new tree. A file already there with different content is
    kept as `<name><bak_suffix>` (gitignored by `*.bak`). roudix-user/ files go to `user_dir`,
    and are left out without one. Returns [(rel, replaced)]."""
    snap, dest_root = Path(snap), Path(dest_root)
    done = []
    for rel in rels:
        # `rels` always comes from collect(), but this is the one place that writes: re-check.
        parts = Path(rel).parts
        if Path(rel).is_absolute() or ".." in parts:
            continue
        if rel.startswith(USER_PREFIX) and not user_dir:
            continue
        src, dst = snap / rel, locate(dest_root, rel, user_dir)
        if not src.is_file():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        replaced = False
        if dst.is_file():
            if dst.read_bytes() != src.read_bytes():
                shutil.copyfile(dst, dst.with_name(dst.name + bak_suffix))
                replaced = True
            else:
                done.append((rel, False))
                continue
        shutil.copyfile(src, dst)
        done.append((rel, replaced))
    return done


# ── Other sources: archive, Git repository ────────────────────────────────────

def _glob_match(rel: str, pattern: str) -> bool:
    """fnmatch segment by segment: `*` never crosses a `/` (hosts/*/local.nix must not match
    hosts/a/b/local.nix)."""
    a, b = rel.split("/"), pattern.split("/")
    return len(a) == len(b) and all(fnmatch.fnmatchcase(x, y) for x, y in zip(a, b))


def _wanted(parts) -> str:
    """Repository-relative path of an archive member if it is one of the personal files, else "".
    One leading directory is tolerated (GitHub's "Download ZIP" wraps everything in <repo>-<branch>/).
    Nothing else is ever extracted — an archive of a whole repository costs nothing, and a hostile
    one cannot write anywhere."""
    if any(p in ("", ".", "..") or "\0" in p or "\\" in p for p in parts) or (parts and parts[0].startswith("/")):
        return ""
    for skip in (0, 1):
        if len(parts) <= skip:
            break
        rel = "/".join(parts[skip:])
        if any(_glob_match(rel, pat.format(host="*")) for pat in PATTERNS):
            return rel
    return ""


def is_archive(path) -> bool:
    return str(path).lower().endswith(ARCHIVE_SUFFIXES)


def extract_archive(path, dest=None) -> Path:
    """Read the personal files out of a .tar.* / .zip into a private temp dir (or `dest`) and
    return it. Members are read and written by hand (never tar.extract), so links, devices,
    absolute paths and `..` cannot do anything. Raises ImportSourceError if unreadable."""
    path = Path(path)
    if not path.is_file():
        raise ImportSourceError(f"{path}: not a file")
    out = Path(dest) if dest else Path(tempfile.mkdtemp(prefix="roudix-import-arc-"))
    count = 0

    def put(rel: str, data: bytes):
        nonlocal count
        count += 1
        if count > MAX_FILES:
            raise ImportSourceError("archive: too many files")
        if b"\0" in data[:4096]:
            return
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as zf:
                for info in zf.infolist():
                    mode = (info.external_attr >> 16) & 0o170000
                    if info.is_dir() or mode == 0o120000 or info.file_size > MAX_FILE_BYTES:
                        continue
                    rel = _wanted(info.filename.split("/"))
                    if rel:
                        with zf.open(info) as fh:
                            put(rel, fh.read(MAX_FILE_BYTES + 1)[:MAX_FILE_BYTES])
        else:
            with tarfile.open(path, "r:*") as tf:
                for m in tf:
                    if not m.isreg() or m.size > MAX_FILE_BYTES:
                        continue
                    rel = _wanted(m.name.split("/"))
                    if rel:
                        fh = tf.extractfile(m)
                        if fh is not None:
                            put(rel, fh.read())
    except ImportSourceError:
        shutil.rmtree(out, ignore_errors=True)
        raise
    except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError) as exc:
        shutil.rmtree(out, ignore_errors=True)
        raise ImportSourceError(f"{path.name}: {exc}") from exc
    return out


_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")


def normalize_git_url(text: str, allow_ssh: bool = False) -> str:
    """What the user typed -> a URL git can clone, or ImportSourceError.

    `github.com/me/dotfiles` and `https://github.com/me/dotfiles(.git)` are fine. https only on the
    live ISO: it has no SSH key (allow_ssh=True is for roudix-transfer, on the installed system).
    A password / token inside the URL is refused — it would end up in logs; there is a token field."""
    t = (text or "").strip()
    if not t or re.search(r"\s", t) or t.startswith("-"):
        raise ImportSourceError("invalid repository URL")
    if allow_ssh and (re.fullmatch(r"[\w.-]+@[\w.-]+:[\w./~-]+", t) or t.lower().startswith("ssh://")):
        return t
    if not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", t):
        if not re.match(r"^[\w-]+(\.[\w-]+)+/[\w.~-]+(/[\w.~-]+)+$", t):   # host.tld/owner/repo
            raise ImportSourceError("invalid repository URL (expected an HTTPS address: host/owner/repo)")
        t = "https://" + t
    u = urlparse(t)
    if u.scheme.lower() != "https" or not u.hostname:
        raise ImportSourceError("only https:// repositories can be cloned from here")
    if u.username or u.password:
        raise ImportSourceError("do not put a password in the URL — use the access token field")
    return t


def _scrub(text: str, secret: str) -> str:
    if secret:
        text = text.replace(secret, "***").replace(base64.b64encode(f"x-access-token:{secret}".encode()).decode(), "***")
    return text


def git_clone(url: str, dest=None, branch: str = "", token: str = "", timeout: int = 180,
              allow_ssh: bool = False) -> Path:
    """Shallow clone of the user's repository into a private temp dir (or `dest`, empty).
    The token (private repository) goes through git's environment config, scoped to that host:
    never on the command line (visible in `ps`), never in the log. Hooks are off, only https
    (or ssh for the backup tool) is allowed, and git can never ask on the terminal."""
    url = normalize_git_url(url, allow_ssh=allow_ssh)
    branch = (branch or "").strip()
    if branch and not _BRANCH_RE.match(branch):
        raise ImportSourceError("invalid branch name")
    out = Path(dest) if dest else Path(tempfile.mkdtemp(prefix="roudix-import-git-"))
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GIT_ASKPASS="true",
               LC_ALL="C")
    if token and url.startswith("https://"):
        u = urlparse(url)
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"http.https://{u.netloc}/.extraHeader",
                   GIT_CONFIG_VALUE_0=f"Authorization: Basic {basic}")
    protocols = "always" if allow_ssh else "never"
    cmd = ["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
           "-c", f"protocol.ssh.allow={protocols}", "-c", "core.hooksPath=/dev/null",
           "clone", "--depth", "1", "--single-branch", "--no-tags"]
    if branch:
        cmd += ["--branch", branch]
    cmd += ["--", url, str(out)]
    try:
        run = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        shutil.rmtree(out, ignore_errors=True)
        raise ImportSourceError("git is not available on this system") from exc
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(out, ignore_errors=True)
        raise ImportSourceError("the clone took too long — check the network") from exc
    if run.returncode != 0:
        shutil.rmtree(out, ignore_errors=True)
        err = _scrub((run.stderr or "").strip(), token)
        low = err.lower()
        if "could not read username" in low or "authentication failed" in low or "not found" in low:
            msg = "repository not found, or private — add an access token (read-only is enough)"
        elif "could not resolve host" in low or "unable to access" in low:
            msg = "cannot reach the server — check the network"
        elif "remote branch" in low:
            msg = "that branch does not exist in the repository"
        else:
            msg = err.splitlines()[-1] if err else "git clone failed"
        raise ImportSourceError(msg)
    return out


# ── The reverse: saving the personal files (roudix-transfer) ───────────────────

def _manifest(rels, host_note: str = "") -> str:
    lines = ["Roudix personal files — saved by roudix-transfer",
             f"date: {time.strftime('%Y-%m-%d %H:%M:%S %z')}", ""]
    if host_note:
        lines += [host_note, ""]
    lines += ["files:"] + [f"  {r}" for r in rels]
    lines += ["", "Import them from the Roudix installer (Options → Previous Roudix),",
              "or on an installed system with:  roudix-transfer restore <this file>", ""]
    return "\n".join(lines)


def make_archive(src, dest_file, host: str = "*", user_dir=None) -> list:
    """Write the personal files of `src` into a .tar.gz (0600: they can hold private choices).
    Written next to the target then renamed, so a full USB stick never leaves half an archive.
    Returns the relative paths. host="*" = every profile (what a backup wants)."""
    src, dest_file = Path(src), Path(dest_file)
    rels = collect(src, host, user_dir)
    if not rels:
        raise ImportSourceError("nothing to save: no local.nix / *-custom.nix found in " + str(src))
    tmp = dest_file.with_name(dest_file.name + ".part")
    try:
        with tarfile.open(tmp, "w:gz") as tf:
            for rel in rels:
                path = locate(src, rel, user_dir)
                info = tf.gettarinfo(str(path), arcname=rel)
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                info.mode = 0o600
                with open(path, "rb") as fh:
                    tf.addfile(info, fh)
            data = _manifest(rels).encode()
            mi = tarfile.TarInfo(MANIFEST)
            mi.size, mi.mtime, mi.mode = len(data), int(time.time()), 0o600
            tf.addfile(mi, io.BytesIO(data))
        os.chmod(tmp, 0o600)
        os.replace(tmp, dest_file)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise ImportSourceError(str(exc)) from exc
    return rels


def copy_to_dir(src, dest_dir, host: str = "*", user_dir=None) -> list:
    """Same files, as a plain folder (same layout as the repository): readable by roudix-transfer
    restore and by the installer's "folder" source."""
    src, dest_dir = Path(src), Path(dest_dir)
    rels = collect(src, host, user_dir)
    if not rels:
        raise ImportSourceError("nothing to save: no local.nix / *-custom.nix found in " + str(src))
    try:
        for rel in rels:
            target = dest_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(locate(src, rel, user_dir), target)
        (dest_dir / MANIFEST).write_text(_manifest(rels))
    except OSError as exc:
        raise ImportSourceError(str(exc)) from exc
    return rels


def _git(args, cwd, env=None, timeout=120):
    return subprocess.run(["git", *args], cwd=str(cwd), env=env, capture_output=True, text=True, timeout=timeout)


def git_backup(src, remote: str, workdir, branch: str = "main", host: str = "*",
               user_dir=None) -> str:
    """Mirror the personal files into the user's own Git repository (their git/ssh setup is used
    as it is — this runs on the installed system). `workdir` is a persistent clone, so the next
    backup is a plain commit. Returns "pushed" or "unchanged"; raises ImportSourceError."""
    src, workdir = Path(src), Path(workdir)
    rels = collect(src, host, user_dir)
    if not rels:
        raise ImportSourceError("nothing to save: no local.nix / *-custom.nix found in " + str(src))
    remote = normalize_git_url(remote, allow_ssh=True)
    if not _BRANCH_RE.match(branch or ""):
        raise ImportSourceError("invalid branch name")
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    try:
        if not (workdir / ".git").is_dir():
            workdir.mkdir(parents=True, exist_ok=True)
            r = _git(["init", "-q", "-b", branch], workdir, env)
            if r.returncode:
                raise ImportSourceError(r.stderr.strip() or "git init failed")
        _git(["remote", "remove", "origin"], workdir, env)
        r = _git(["remote", "add", "origin", remote], workdir, env)
        if r.returncode:
            raise ImportSourceError(r.stderr.strip() or "git remote failed")
        fetched = _git(["fetch", "-q", "origin", branch], workdir, env)
        if fetched.returncode == 0:         # an empty remote has nothing to fetch: that is fine
            r = _git(["checkout", "-q", "-f", "-B", branch, "FETCH_HEAD"], workdir, env)
            if r.returncode:
                raise ImportSourceError(r.stderr.strip() or "git checkout failed")
        else:
            low = fetched.stderr.lower()
            if "couldn't find remote ref" not in low and "empty" not in low:
                raise ImportSourceError(fetched.stderr.strip().splitlines()[-1] if fetched.stderr.strip()
                                        else "cannot reach the repository")
            _git(["checkout", "-q", "-f", "-B", branch], workdir, env)
        # mirror: what is not saved any more disappears from the repository too
        for hit in collect(workdir, host):
            if hit not in rels:
                (workdir / hit).unlink(missing_ok=True)
        for rel in rels:
            target = workdir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(locate(src, rel, user_dir), target)
        (workdir / MANIFEST).write_text(_manifest(rels))
        (workdir / "README.md").write_text(
            "# Roudix personal files\n\nSaved by `roudix-transfer`. Keep this repository **private**: "
            "local.nix files describe your machine and your choices.\n\n"
            "Restore from the Roudix installer (Options → Previous Roudix → Git repository) "
            "or with `roudix-transfer restore <url>`.\n")
        _git(["add", "-A", "-f"], workdir, env)
        if not _git(["status", "--porcelain"], workdir, env).stdout.strip():
            return "unchanged"
        ident = ["-c", "user.name=roudix-transfer", "-c", "user.email=roudix-transfer@localhost"]
        r = _git([*ident, "commit", "-q", "-m", f"roudix-transfer {time.strftime('%Y-%m-%d %H:%M')}"], workdir, env)
        if r.returncode:
            raise ImportSourceError(r.stderr.strip() or "git commit failed")
        r = _git(["push", "-q", "origin", f"HEAD:refs/heads/{branch}"], workdir, env, timeout=180)
        if r.returncode:
            err = r.stderr.strip().splitlines()
            raise ImportSourceError(err[-1] if err else "git push failed")
    except FileNotFoundError as exc:
        raise ImportSourceError("git is not available on this system") from exc
    except subprocess.TimeoutExpired as exc:
        raise ImportSourceError("the repository did not answer in time") from exc
    except OSError as exc:
        raise ImportSourceError(str(exc)) from exc
    return "pushed"
