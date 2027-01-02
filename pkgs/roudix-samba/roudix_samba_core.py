# Logic of roudix-samba, no GTK. The app owns hosts/<host>/samba.local.nix (gitignored).
# Passwords never go there (nor in the Nix store): they live in root-only files.
import json, os, pwd, re, socket, subprocess, tempfile

NH_FLAKE = os.environ.get("NH_FLAKE", os.path.expanduser("~/.config/roudix"))
HOST = os.environ.get("ROUDIX_HOST") or socket.gethostname()
CRED_DIR = "/etc/roudix-samba"
FILE_NAME = "samba.local.nix"
META = "# roudix-samba:v1 "


def tr_noop(s): return s  # marks a string for i18n.sh


def host_dir(): return os.path.join(NH_FLAKE, "hosts", HOST)
def samba_file(): return os.path.join(host_dir(), FILE_NAME)


def rebuild_command():
    return ["nh", "os", "switch", "--elevation-strategy", "pkexec",
            "--accept-flake-config", f"path:{NH_FLAKE}"]


def make_id(name, taken):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32] or "share"
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    return out


def validate(s, others=()):
    """Return the English error message for a share, or None."""
    if not s["name"].strip():
        return tr_noop("Enter a name.")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", s["server"]):
        return tr_noop("Invalid server (host name or IP address).")
    if not s["share"] or re.search(r'[\x00-\x1f\\:*?"<>|]', s["share"]):
        return tr_noop("Invalid share name.")
    mp = s["mountpoint"]
    if not re.fullmatch(r"/(mnt|media)(/[\w.-]+)+", mp) or ".." in mp.split("/"):
        return tr_noop("The mount point must be under /mnt or /media, without spaces.")
    if any(o["mountpoint"] == mp for o in others):
        return tr_noop("This mount point is already used.")
    try:
        with open(os.path.join(host_dir(), "hardware-configuration.nix")) as f:
            if f'"{mp}"' in f.read():
                return tr_noop("This mount point is already used.")
    except OSError:
        pass
    return None


def validate_export(e, others=()):
    if not re.fullmatch(r"[\w .-]{1,40}", e["name"]) or e["name"].lower() in ("global", "homes", "printers"):
        return tr_noop("Invalid share name.")
    if any(o["name"].lower() == e["name"].lower() for o in others):
        return tr_noop("This name is already used.")
    p = os.path.realpath(e["path"])
    blocked = ("/etc", "/nix", "/root", "/boot", "/proc", "/sys", "/dev", "/var", "/usr")
    if not e["path"].startswith("/") or not os.path.isdir(p) or p in ("/", "/home") \
            or any(p == b or p.startswith(b + "/") for b in blocked):
        return tr_noop("Choose an existing personal folder (not a system one).")
    return None


def server_lines(exports, user):
    lines = []
    for i, e in enumerate(exports):
        err = validate_export(e, exports[:i])
        if err:
            raise ValueError(f"{e['name']}: {err}")
        conf = {"path": e["path"], "browseable": "yes", "force user": user,
                "read only": "yes" if e["readonly"] else "no",
                "guest ok": "yes" if e["guest"] else "no"}
        if not e["guest"]:
            conf["valid users"] = user
        lines.append(f"  services.samba.settings.{_nix(e['name'])} = {{")
        lines += [f"    {_nix(k)} = {_nix(v)};" for k, v in conf.items()]
        lines.append("  };")
    return lines


def find_servers():
    """[(label, address)] announced over mDNS."""
    out = subprocess.run(["avahi-browse", "-rtp", "_smb._tcp"], capture_output=True, text=True, timeout=15, check=True).stdout
    found = {}
    for f in (l.split(";") for l in out.splitlines() if l.startswith("=")):
        if len(f) > 7 and f[2] == "IPv4":
            found[f[7]] = f"{f[6]} ({f[7]})"
    return [(label, addr) for addr, label in found.items()]


def parse_shares(text):
    rows = (l.split("|") for l in text.splitlines())
    return [(r[1], r[1]) for r in rows if len(r) > 1 and r[0] == "Disk" and not r[1].endswith("$")]


def list_shares(server, username="", password="", domain=""):
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", server):
        raise ValueError(tr_noop("Invalid server (host name or IP address)."))
    cmd = ["smbclient", "-g", "-L", f"//{server}"]
    with tempfile.NamedTemporaryFile("w", dir=os.environ.get("XDG_RUNTIME_DIR")) as f:  # mode 0600
        if username:
            f.write(f"username={username}\npassword={password}\n" + (f"domain={domain}\n" if domain else ""))
            f.flush()
            cmd += ["-A", f.name]
        else:
            cmd.append("-N")
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    if res.returncode:
        raise RuntimeError((res.stdout + res.stderr).strip()[-200:])
    return parse_shares(res.stdout)


def _nix(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("${", "\\${") + '"'


def options(s, uid, gid):
    o = ["_netdev", "nofail", "x-gvfs-show", "iocharset=utf8", f"uid={uid}", f"gid={gid}",
         "x-systemd.mount-timeout=10s"]
    if s["automount"]:
        o += ["noauto", "x-systemd.automount", "x-systemd.idle-timeout=600"]
    o.append("guest" if s["guest"] else f"credentials={CRED_DIR}/{s['id']}")
    if s["readonly"]:
        o.append("ro")
    if s["version"]:
        o.append("vers=" + s["version"])
    return o


def generate(shares, exports=(), uid=None, gid=None, user=None, services=None):
    services = services or {}
    uid = os.getuid() if uid is None else uid
    gid = os.getgid() if gid is None else gid
    user = user or pwd.getpwuid(uid).pw_name
    for i, s in enumerate(shares):
        err = validate(s, shares[:i])
        if err:
            raise ValueError(f"{s['name']}: {err}")
    lines = ["# Generated by roudix-samba, rewritten on every save.",
             META + json.dumps({"mounts": shares, "exports": list(exports), "services": services}), "{ ... }:", "{"]
    for s in shares:
        lines += [f"  fileSystems.{_nix(s['mountpoint'])} = {{",
                  f"    device = {_nix('//' + s['server'] + '/' + s['share'])};",
                  '    fsType = "cifs";',
                  f"    options = [ {' '.join(map(_nix, options(s, uid, gid)))} ];",
                  "  };"]
    lines += [f"  roudix.samba.{k}.enable = true;" for k in ("server", "discovery") if services.get(k)]
    return "\n".join(lines + server_lines(list(exports), user) + ["}", ""])


def read_file():
    try:
        with open(samba_file(), encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def load_services():
    for line in (read_file() or "").splitlines():
        if line.startswith(META):
            data = json.loads(line[len(META):])
            if isinstance(data, dict):
                # files written before the switches existed: keep a used server on
                return data.get("services", {"server": bool(data["exports"])})
    return {}


def load():
    for line in (read_file() or "").splitlines():
        if line.startswith(META):
            data = json.loads(line[len(META):])
            if isinstance(data, list):  # file written by the first version
                return data, []
            return data["mounts"], data["exports"]
    return [], []


def write_file(content):
    """Atomic write; None removes the file (rollback of a first save)."""
    path = samba_file()
    if content is None:
        if os.path.exists(path):
            os.unlink(path)
        return
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".samba-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def apply(shares, exports, services, creds, removed, saved, smb_password, self_path, on_line):
    """Save, rebuild, then update the credential files. Blocking: run it in a thread.
    `self_path` is the calling app, re-run through pkexec with --helper. Raises on failure."""
    def run_helper(data):
        subprocess.run(["pkexec", self_path, "--helper"], input=json.dumps(data), text=True, check=True)

    previous, written = read_file(), False
    try:
        content = generate(shares, exports, services=services)
        if creds:
            run_helper({"write": creds})
        write_file(content)
        written = True
        env = dict(os.environ, NO_COLOR="1")
        with subprocess.Popen(rebuild_command(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace", env=env) as proc:
            for out in proc.stdout:
                on_line(out)
        if proc.returncode:
            raise RuntimeError(f"nh: exit {proc.returncode}")
        gone = [i for i in removed if i not in {s["id"] for s in shares}]
        gone += [s["id"] for s in shares if s["guest"] and any(o["id"] == s["id"] and not o["guest"] for o in saved)]
        if gone:
            run_helper({"delete": gone})
        if smb_password and services.get("server"):  # smbpasswd exists only once the server is installed
            run_helper({"smbpasswd": {pwd.getpwuid(os.getuid()).pw_name: smb_password}})
    except Exception as e:
        if written and not isinstance(e, subprocess.CalledProcessError):
            write_file(previous)
        raise


def helper(data, directory=CRED_DIR):
    """Root side (pkexec): write and delete credential files."""
    ids = list(data.get("write", {})) + list(data.get("delete", []))
    if not all(re.fullmatch(r"[a-z0-9-]{1,40}", i) for i in ids):
        raise ValueError("bad id")
    for user, password in data.get("smbpasswd", {}).items():
        # only the account that asked through pkexec can get a password
        if pwd.getpwnam(user).pw_uid != int(os.environ["PKEXEC_UID"]) or "\n" in password:
            raise ValueError("bad user or password")
        subprocess.run(["/run/current-system/sw/bin/smbpasswd", "-s", "-a", user],
                       input=f"{password}\n{password}\n", text=True, check=True)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    for i, c in data.get("write", {}).items():
        values = {k: str(c.get(k, "")) for k in ("username", "password", "domain")}
        if any("\n" in v or "\r" in v for v in values.values()):
            raise ValueError("newline in credentials")
        fd = os.open(os.path.join(directory, i), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write("".join(f"{k}={v}\n" for k, v in values.items() if v or k != "domain"))
    for i in data.get("delete", []):
        try:
            os.unlink(os.path.join(directory, i))
        except FileNotFoundError:
            pass
