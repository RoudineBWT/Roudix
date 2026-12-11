# Scenario test of modules/home/desktop/noctalia/apply.py in a throw-away $HOME:
#   python3 tests/noctalia-apply.py     (needs python3 with tomli-w)
# Covers: backup on unmanaged -> home-manager, settings reset on template change,
# restore on home-manager -> unmanaged (current theme/wallpaper kept), seed once.
import os, subprocess, sys, tomllib, shutil, json
import tempfile
ROOT=tempfile.mkdtemp(prefix="noctalia-apply-")
H=ROOT+"/home"
for d in (".config/noctalia",".local/state/noctalia"): os.makedirs(f"{H}/{d}")
env=dict(os.environ,HOME=H,XDG_CONFIG_HOME=f"{H}/.config",XDG_STATE_HOME=f"{H}/.local/state")
APPLY=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","modules","home","desktop","noctalia","apply.py")
def run(*a):
    r=subprocess.run([sys.executable,APPLY,*a],env=env,capture_output=True,text=True); assert r.returncode==0,r.stderr; return r.stdout.strip()
C=f"{H}/.config/noctalia"; S=f"{H}/.local/state/noctalia/settings.toml"
def settings(): return tomllib.load(open(S,"rb"))
def write_settings(txt): open(S,"w").write(txt)
def link_hm(names):   # what Home Manager does: read-only store symlinks
    for n in names: os.symlink("/nix/store/abc-"+n, f"{C}/{n}")
def unlink_hm():
    for n in os.listdir(C):
        if os.path.islink(f"{C}/{n}"): os.remove(f"{C}/{n}")
seed=ROOT+"/seed"; os.makedirs(seed); open(seed+"/10-shell.toml","w").write("[shell]\nx=1\n")

# --- user in traditional mode, GUI-made bar + theme + wallpaper, plus a hand-written config.toml
write_settings('config_version=20\n[bar.default]\nradius=5\n[theme]\nmode="dark"\nbuiltin="Kanagawa"\n[wallpaper.default]\npath="/w/a.png"\n')
open(f"{C}/config.toml","w").write("[dock]\nauto_hide=true\n")
print(run("finalize","--mode","unmanaged","--signature","s0","--seed",seed))
assert not os.path.exists(f"{C}/10-shell.toml"), "must not seed over existing config"

# --- switch to home-manager
print(run("prepare","--mode","home-manager"))
assert not os.path.exists(f"{C}/config.toml"), "own file moved away"
link_hm(["00-d.toml","10-shell.toml"])
print(run("finalize","--mode","home-manager","--signature","s1"))
s=settings(); assert set(s)=={"config_version","theme","wallpaper"}, s
assert s["theme"]["builtin"]=="Kanagawa"
print("HM: bar.default gone from settings.toml, theme+wallpaper kept")

# --- user changes theme + tweaks a bar in the GUI; rebuild WITHOUT config change
write_settings('config_version=20\n[bar.default]\nradius=9\n[theme]\nmode="light"\nbuiltin="Nord"\n[wallpaper.default]\npath="/w/b.png"\n')
print(run("prepare","--mode","home-manager"), run("finalize","--mode","home-manager","--signature","s1"))
s=settings(); assert s["bar"]["default"]["radius"]==9, "same signature: GUI tweak survives"
# --- rebuild WITH a template change
print(run("finalize","--mode","home-manager","--signature","s2"))
s=settings(); assert "bar" not in s and s["theme"]["builtin"]=="Nord" and s["wallpaper"]["default"]["path"]=="/w/b.png"
assert os.listdir(f"{H}/.local/state/roudix/noctalia/settings-backups")
print("HM: template change resets the bar, keeps live theme+wallpaper")

# --- back to unmanaged: HM links removed, then finalize restores
unlink_hm()
print(run("prepare","--mode","unmanaged"))
print(run("finalize","--mode","unmanaged","--signature","s3","--seed",seed))
assert open(f"{C}/config.toml").read()=="[dock]\nauto_hide=true\n", "own config.toml restored"
s=settings()
assert s["bar"]["default"]["radius"]==5, "old GUI bar restored"
assert s["theme"]["builtin"]=="Nord" and s["wallpaper"]["default"]["path"]=="/w/b.png", "current theme+wallpaper win"
assert not os.path.exists(f"{C}/10-shell.toml")
print("unmanaged: own config + settings restored, current theme/wallpaper kept")

# --- again to HM then unmanaged (a second backup cycle)
print(run("prepare","--mode","home-manager")); link_hm(["10-shell.toml"]); run("finalize","--mode","home-manager","--signature","s4")
unlink_hm(); run("prepare","--mode","unmanaged"); run("finalize","--mode","unmanaged","--signature","s5","--seed",seed)
assert os.path.exists(f"{C}/config.toml") and settings()["bar"]["default"]["radius"]==5
print("second cycle OK")

# --- fresh user, never had a config: HM then unmanaged -> template is seeded as normal files
shutil.rmtree(H); 
for d in (".config/noctalia",".local/state/noctalia"): os.makedirs(f"{H}/{d}")
run("prepare","--mode","home-manager"); link_hm(["10-shell.toml"]); run("finalize","--mode","home-manager","--signature","a")
unlink_hm(); run("prepare","--mode","unmanaged"); run("finalize","--mode","unmanaged","--signature","b","--seed",seed)
assert open(f"{C}/10-shell.toml").read()=="[shell]\nx=1\n" and not os.path.islink(f"{C}/10-shell.toml") and os.access(f"{C}/10-shell.toml",os.W_OK)
# and it is never touched again
open(f"{C}/10-shell.toml","w").write("[shell]\nx=2\n"); run("finalize","--mode","unmanaged","--signature","c","--seed",seed)
assert open(f"{C}/10-shell.toml").read()=="[shell]\nx=2\n"
print("fresh: seeded once as writable files, never overwritten")
# --- a toggle changes: only that key is dropped from settings.toml
run("prepare","--mode","home-manager"); unlink_hm(); run("finalize","--mode","home-manager","--signature","t","--overrides",'{}')
write_settings('[dock]\nenabled=false\nicon_size=30\n[theme]\nmode="dark"\n')
run("finalize","--mode","home-manager","--signature","t","--overrides",'{"dock.enabled": true}')
s=settings(); assert "enabled" not in s["dock"] and s["dock"]["icon_size"]==30, s
write_settings('[dock]\nenabled=false\n'); run("finalize","--mode","home-manager","--signature","t","--overrides",'{"dock.enabled": true}')
assert settings()["dock"]["enabled"] is False, "unchanged toggle: the GUI choice stays"
print("toggles: only the changed key is reset")

# --- save: the current setup becomes an untracked template, theme/wallpaper left out
fake=ROOT+"/bin"; os.makedirs(fake)
open(fake+"/noctalia","w").write('#!/bin/sh\nprintf \'[dock]\\nenabled=true\\n[theme]\\nmode="dark"\\n\'\n'); os.chmod(fake+"/noctalia",0o755)
env.update(PATH=fake+":"+env["PATH"], NH_FLAKE=ROOT+"/flake")
run("save","mine")
saved=tomllib.load(open(ROOT+"/flake/modules/home/noctalia-templates/mine/50-config.toml","rb"))
assert saved=={"dock":{"enabled":True}}, saved
r=subprocess.run([sys.executable,APPLY,"save","mine"],env=env,capture_output=True,text=True); assert r.returncode!=0
r=subprocess.run([sys.executable,APPLY,"save","../x"],env=env,capture_output=True,text=True); assert r.returncode!=0
print("save: ok, no overwrite, no path escape")
src=ROOT+"/flake/modules/home/desktop/noctalia/templates/lysec"; os.makedirs(src)
open(src+"/30-bars.nix","w").write("{ }"); os.chmod(src+"/30-bars.nix",0o444)
run("save","tweaked","--from","lysec")
copy=ROOT+"/flake/modules/home/noctalia-templates/tweaked/30-bars.nix"
assert os.access(copy,os.W_OK) and open(copy).read()=="{ }"
r=subprocess.run([sys.executable,APPLY,"save","x","--from","nope"],env=env,capture_output=True,text=True); assert r.returncode!=0
print("copy: a template becomes an editable one")
# --- rename / remove: your templates only, local.nix follows
home=ROOT+"/flake/modules/home"; local=home+"/local.nix"
open(local,"w").write('{\n  roudix.noctalia.template = "mine";\n}\n')
run("save","mine","--rename","other")
assert os.path.isdir(home+"/noctalia-templates/other") and '"other"' in open(local).read()
for bad in (["lysec","--remove"],["lysec","--rename","z"],["other","--rename","lysec"],["other","--rename","../x"],["..","--remove"]):
    r=subprocess.run([sys.executable,APPLY,"save",*bad],env=env,capture_output=True,text=True); assert r.returncode!=0, bad
run("save","other","--remove")
assert not os.path.exists(home+"/noctalia-templates/other") and "template" not in open(local).read()
assert os.path.isdir(src)
print("manage: rename and remove only touch your templates")
# --- a monitor added in Noctalia's Settings is not doubled by systemMonitor
for f in os.listdir(C): os.remove(os.path.join(C,f))
open(C+"/98-roudix-features.toml","w").write('[bar.default]\ncenter=["clock","roudix_gpu"]\n[widget.roudix_gpu]\ntype="sysmon"\nstat="gpu_usage"\n')
write_settings('[bar.default]\nend=["sysmon_2"]\n[widget.sysmon_2]\ntype="sysmon"\nstat="gpu_usage"\n')
for _ in range(2):
    run("finalize","--mode","home-manager","--signature","t","--overrides",'{"dock.enabled": true}')
    assert settings()["bar"]["default"]=={"end":["sysmon_2"],"center":["clock"]}, settings()
write_settings('[theme]\nmode="dark"\n')
run("finalize","--mode","home-manager","--signature","t","--overrides",'{"dock.enabled": true}')
assert "bar" not in settings()
print("monitors: GPU added by hand is not doubled")
print("ALL SCENARIOS PASS")
