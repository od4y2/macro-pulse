"""Fix ownership of our attached volume before dropping privileges."""
import os
import pwd
import sys
from pathlib import Path

user = pwd.getpwnam("pulse")
volume = Path("/var/lib/mp4")
if os.geteuid() == 0:
    if volume.is_symlink():
        raise RuntimeError("Invalid volume")
    os.chown(volume, user.pw_uid, user.pw_gid)
    volume.chmod(0o700)
    os.setgroups([])
    os.setgid(user.pw_gid)
    os.setuid(user.pw_uid)
os.umask(0o077)
os.environ["HOME"] = user.pw_dir
os.execv(sys.executable, [sys.executable, "-m", "publish.hosted"])
