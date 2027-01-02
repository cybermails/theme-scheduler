"""Bounded, read-only fingerprints for explicitly approved theme sources."""
import hashlib
import os
import stat
import time

MAX_DEPTH = 16
MAX_ENTRIES = 4096
MAX_FILE_BYTES = 128 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_SECONDS = 3
DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
PREFIX = 'content-v2:'


class Unreviewable(ValueError):
    pass


def metadata(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


class Fingerprint:
    def __init__(self, deadline):
        self.deadline = min(time.monotonic() + MAX_SECONDS, deadline)
        self.entries = 0
        self.total = 0
        self.digest = hashlib.sha256()

    def check_time(self):
        if time.monotonic() >= self.deadline:
            raise Unreviewable('theme fingerprint timed out')

    def record(self, *fields):
        # Length framing prevents file names or bytes from crossing record boundaries.
        for field in fields:
            data = field if isinstance(field, bytes) else os.fsencode(str(field))
            self.digest.update(len(data).to_bytes(8, 'big'))
            self.digest.update(data)

    def file(self, parent, name, before):
        if before.st_size > MAX_FILE_BYTES or self.total + before.st_size > MAX_TOTAL_BYTES:
            raise Unreviewable('theme exceeds byte limit')
        fd = os.open(name, FILE, dir_fd=parent)
        try:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode) or metadata(opened) != metadata(before):
                raise Unreviewable('file changed before reading')
            data = hashlib.sha256()
            remaining = before.st_size
            while remaining:
                self.check_time()
                chunk = os.read(fd, min(remaining, 256 * 1024))
                if not chunk:
                    raise Unreviewable('file shrank while reading')
                data.update(chunk)
                remaining -= len(chunk)
            if metadata(os.fstat(fd)) != metadata(before):
                raise Unreviewable('file changed while reading')
            self.total += before.st_size
            self.record('file', before.st_mode & 0o7777, before.st_size, data.digest())
        finally:
            os.close(fd)

    def walk(self, fd, depth, skip_checkout=False):
        if depth > MAX_DEPTH:
            raise Unreviewable('theme exceeds directory depth limit')
        before = os.fstat(fd)
        names = []
        with os.scandir(fd) as entries:
            for entry in entries:
                self.check_time()
                self.entries += 1
                if self.entries > MAX_ENTRIES:
                    raise Unreviewable('theme exceeds entry limit')
                names.append(entry.name)
        self.record('directory', before.st_mode & 0o7777)
        for name in sorted(names, key=os.fsencode):
            self.check_time()
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            self.record('name', name)
            if skip_checkout and name == '.git':
                # The setter uses this marker to select its repository staging policy.
                # Its contents are not part of the applied theme.
                if stat.S_ISLNK(info.st_mode):
                    raise Unreviewable('linked checkout marker')
                self.record('checkout-marker', stat.S_IFMT(info.st_mode))
            elif stat.S_ISDIR(info.st_mode):
                child = os.open(name, DIR, dir_fd=fd)
                try:
                    if metadata(os.fstat(child)) != metadata(info):
                        raise Unreviewable('directory changed before reading')
                    self.walk(child, depth + 1)
                finally:
                    os.close(child)
            elif stat.S_ISREG(info.st_mode):
                self.file(fd, name, info)
            else:
                raise Unreviewable('links and special files are not auto-applied')
        if metadata(os.fstat(fd)) != metadata(before):
            raise Unreviewable('directory changed while reading')
        self.record('end-directory')


def fingerprint(sources, deadline=float('inf')):
    """Hash labelled layers separately, including absence. Do not follow nested links."""
    result = Fingerprint(deadline)
    snapshots = []
    for label, parent, parts, skip_checkout in sources:
        result.check_time()
        result.record('layer', label)
        fds = []
        try:
            # The configured root is trusted; every per-theme path component is not.
            fds.append(os.open(parent, os.O_RDONLY | os.O_DIRECTORY))
            for component in parts:
                fds.append(os.open(component, DIR, dir_fd=fds[-1]))
        except FileNotFoundError:
            result.record('absent')
            snapshots.append((parent.joinpath(*parts), None))
        else:
            info = os.fstat(fds[-1])
            snapshots.append((parent.joinpath(*parts), metadata(info)))
            # Keep the inode in the saved stamp, but use the device only for
            # in-scan consistency checks: its number can change at boot.
            result.record('root-identity', info.st_ino)
            result.walk(fds[-1], 0, skip_checkout)
        finally:
            for fd in reversed(fds):
                os.close(fd)
    for path, before in snapshots:
        result.check_time()
        try:
            after = metadata(path.lstat())
        except FileNotFoundError:
            after = None
        if after != before:
            raise Unreviewable('theme root changed during fingerprint')
    return PREFIX + result.digest.hexdigest()
