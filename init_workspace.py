#!/usr/bin/env python3
"""Initialize an independent eight-repository YU build workspace.

Only Python stdlib + Git are required. This file may be run before any
source checkout exists. It does not install tools, build, publish or reset.
"""
from __future__ import annotations

import argparse
import configparser
import contextlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

BRANCH = "br_dev_dv"
PUBLIC = {
    "mpv-winbuild": "https://github.com/longmao3663/mpv-winbuild.git",
    "ffmpeg": "https://github.com/longmao3663/FFmpeg.git",
    "libplacebo": "https://github.com/longmao3663/libplacebo.git",
    "cb1": "https://github.com/longmao3663/CB1.git",
    "mpv": "https://github.com/longmao3663/mpv.git",
}
PRIVATE = ("hdr210-gpu", "yuplayer", "libbluray")
BASE_DIRS = ("src", "deps", "deps/toolchains", "deps/pub-cache",
             "deps/offline-archives", "deps/stock-abi-headers", "qa", "logs",
             "out", "out/linux-x64", "out/windows-x64")


class InitError(RuntimeError):
    pass


def git(*args: object, cwd: Path | None = None, capture: bool = True) -> str:
    env = os.environ.copy()
    # Inherited checkout overrides must not redirect a Git command.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(name, None)
    # Keep the upstream bytes of shell scripts, Meson overlays and makefiles.
    # Scope these to this invocation (including recursive submodule children);
    # never edit the operator's global Git config or rewrite an old checkout.
    opts = ["-c", "core.autocrlf=false", "-c", "core.longpaths=true"] if os.name == "nt" else []
    argv = ["git", *opts, *map(str, args)]
    result = subprocess.run(argv, cwd=cwd, env=env, text=True,
                            stdout=subprocess.PIPE if capture else None,
                            check=False)
    if result.returncode:
        raise InitError(f"Git {args[0]} failed ({result.returncode}); existing files retained")
    return (result.stdout or "").strip()


def checked(root: Path, relative: str) -> Path:
    path = root / relative
    if not path.is_relative_to(root) or ".." in Path(relative).parts:
        raise InitError(f"Unsafe workspace path: {relative}")
    # Also refuses junctions/other redirects on Windows.
    if path.resolve() != path or path.is_symlink():
        raise InitError(f"Redirected workspace path: {relative}")
    return path


def make_layout(root: Path) -> None:
    for rel in (*BASE_DIRS, *(f"out/{osname}/{profile}"
                              for osname in ("linux-x64", "windows-x64")
                              for profile in ("qa", "full"))):
        path = checked(root, rel)
        path.mkdir(parents=True, exist_ok=True)
    # Build-managed build/prefix/stage/app/dist/receipts paths are deliberately
    # not created: their existence alone must never imply a built artifact.


@contextlib.contextmanager
def workspace_lock(root: Path):
    # Same Linux lock as build.py; Windows init invocations share the Windows
    # lock (legacy Windows build scripts do not yet acquire it).
    platform = "windows-x64" if os.name == "nt" else "linux-x64"
    lock = checked(root, f"out/{platform}/.build.lock")
    with lock.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            if not stream.seek(0, os.SEEK_END):
                stream.write(b"\0")
                stream.flush()
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise InitError("Workspace lock busy; stop the active operation first") from exc
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise InitError("Workspace lock busy; stop the active build first") from exc
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def identity(url: str) -> tuple[str, str]:
    """Compare GitHub SSH/HTTPS forms without accepting a different repository."""
    if not url or url.startswith("-") or any(c.isspace() for c in url):
        raise InitError("Invalid Git repository URL")
    match = re.fullmatch(r"git@([A-Za-z0-9.-]+):(.+)", url)
    if match:
        host, path = match.groups()
    else:
        parsed = urlsplit(url)
        if parsed.scheme in ("https", "ssh"):
            if (parsed.password or (parsed.scheme == "https" and parsed.username)
                    or parsed.query or parsed.fragment):
                raise InitError("Pass repository URLs without embedded credentials")
            host, path = parsed.hostname or "", parsed.path
        else:
            # Local mirrors also support the offline bootstrap integration test.
            local = Path(url)
            if not local.is_absolute() or not local.exists():
                raise InitError("Use HTTPS, SSH or an existing absolute local mirror")
            return ("local", str(local.resolve()))
    repo = path.strip("/")
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not host or not repo or ".." in repo.split("/"):
        raise InitError("Invalid Git repository URL")
    return host.lower(), repo.lower() if host.lower() == "github.com" else repo


def checkout_root(path: Path) -> None:
    if not (path / ".git").exists():
        raise InitError(f"Not an independent Git checkout: {path.name}")
    if Path(git("rev-parse", "--show-toplevel", cwd=path)).resolve() != path:
        raise InitError(f"Wrong Git checkout: {path.name}")


def origin(path: Path) -> str:
    checkout_root(path)
    return git("remote", "get-url", "origin", cwd=path)


def dirty(path: Path, *, allowed: tuple[str, ...] = ()) -> None:
    # -v lowercase = assume-unchanged; S = skip-worktree. Do not allow a
    # status-hidden index to bypass the no-overwrite rule.
    index = git("ls-files", "-v", cwd=path)
    if any(line and (line[0].islower() or line[0] == "S") for line in index.splitlines()):
        raise InitError(f"Hidden index entries in {path.name}; inspect before updating")
    lines = git("status", "--porcelain", "--untracked-files=all",
                "--ignore-submodules=none", cwd=path).splitlines()
    unexpected = [line for line in lines if line not in allowed]
    if unexpected:
        raise InitError(f"Uncommitted changes in {path.name}; retain and stop")


def preflight(path: Path, url: str) -> None:
    if not path.exists():
        return
    if not path.is_dir():
        raise InitError(f"Source path is not a directory: {path.name}")
    if not any(path.iterdir()):
        return
    if identity(origin(path)) != identity(url):
        raise InitError(f"Unexpected origin for {path.name}; not replacing checkout")
    if git("branch", "--show-current", cwd=path) != BRANCH:
        raise InitError(f"{path.name} not on {BRANCH}; no automatic branch switch")
    dirty(path)


def exists_checkout(path: Path) -> bool:
    return (path / ".git").exists()


def ancestor(path: Path, old: str, new: str) -> bool:
    try:
        git("merge-base", "--is-ancestor", old, new, cwd=path)
        return True
    except InitError:
        return False


def prepare_sources(root: Path, remotes: dict[str, str]) -> None:
    """Validate all existing repos, then pin current remote branch heads."""
    paths = {name: checked(root, f"src/{name}") for name in remotes}
    for name, path in paths.items():
        preflight(path, remotes[name])
    targets = {}
    # Fetch existing refs before any fast-forward. Divergence in one existing
    # checkout stops all updates to checked-out source trees.
    for name, path in paths.items():
        if exists_checkout(path):
            ref = f"refs/remotes/origin/{BRANCH}"
            git("fetch", "--no-tags", "origin", f"refs/heads/{BRANCH}:{ref}", cwd=path)
            head = git("rev-parse", "HEAD", cwd=path)
            target = git("rev-parse", ref, cwd=path)
            if not ancestor(path, head, target):
                raise InitError(f"{name}: local commits ahead/diverged; do not overwrite")
            targets[name] = target
        else:
            out = git("ls-remote", "--exit-code", remotes[name], f"refs/heads/{BRANCH}")
            rows = out.splitlines()
            if len(rows) != 1 or len(rows[0].split()) != 2:
                raise InitError(f"Cannot identify {name}/{BRANCH}")
            targets[name] = rows[0].split()[0]
    for name, path in paths.items():
        if exists_checkout(path):
            preflight(path, remotes[name])
            git("merge", "--ff-only", targets[name], cwd=path, capture=False)
        else:
            git("clone", "--no-tags", "--single-branch", "--branch", BRANCH,
                "--", remotes[name], path, capture=False)
            if git("rev-parse", "HEAD", cwd=path) != targets[name]:
                raise InitError(f"{name}: remote moved during clone; rerun to synchronize")
        if git("rev-parse", "HEAD", cwd=path) != targets[name]:
            raise InitError(f"{name}: final revision differs from fetched target")
        print(f"[source] {name}: {targets[name]}", flush=True)


def civetweb_spec(mpv: Path) -> tuple[str, str, Path]:
    config = configparser.ConfigParser(interpolation=None)
    file = mpv / "subprojects/cinema-civetweb.wrap"
    if not config.read(file):
        raise InitError("Missing mpv CivetWeb wrap")
    wrap = config["wrap-git"]
    url, ref = wrap["url"], wrap["revision"]
    if (identity(url) != ("github.com", "civetweb/civetweb")
            or not re.fullmatch(r"[0-9a-f]{40}", ref)
            or wrap["directory"] != "cinema-civetweb"
            or wrap["patch_directory"] != "cinema-civetweb"):
        raise InitError("Unexpected CivetWeb wrap; review integration manually")
    return url, ref, mpv / "subprojects/packagefiles/cinema-civetweb/meson.build"


def check_civet_origin(dst: Path, url: str) -> None:
    checkout_root(dst)
    # The existing offline hydration intentionally has no origin. Its exact
    # pinned HEAD and wrapper are checked separately; never add a remote.
    if "origin" in git("remote", cwd=dst).splitlines():
        if identity(origin(dst)) != identity(url):
            raise InitError("CivetWeb origin differs from wrap")


def check_civetweb(root: Path) -> None:
    """Preflight existing ignored nested checkout before parent repo updates."""
    mpv = checked(root, "src/mpv")
    dst = checked(root, "src/mpv/subprojects/cinema-civetweb")
    if not dst.exists() or not any(dst.iterdir()):
        return
    url, revision, wrapper = civetweb_spec(mpv)
    check_civet_origin(dst, url)
    if git("rev-parse", "HEAD", cwd=dst) != revision:
        raise InitError("CivetWeb is not at current mpv wrap revision; inspect first")
    dirty(dst, allowed=("?? meson.build",))
    generated = dst / "meson.build"
    if generated.exists() and (generated.is_symlink() or generated.read_bytes() != wrapper.read_bytes()):
        raise InitError("CivetWeb generated wrapper differs; retain for inspection")


def hydrate_civetweb(root: Path, previous: tuple[str, str, bytes] | None) -> None:
    mpv = checked(root, "src/mpv")
    dst = checked(root, "src/mpv/subprojects/cinema-civetweb")
    url, revision, wrapper = civetweb_spec(mpv)
    if not exists_checkout(dst):
        dst.parent.mkdir(parents=True, exist_ok=True)
        git("clone", "--no-checkout", "--no-tags", "--", url, dst, capture=False)
        git("checkout", "--detach", revision, cwd=dst, capture=False)
    else:
        check_civet_origin(dst, url)
        dirty(dst, allowed=("?? meson.build",))
        old = git("rev-parse", "HEAD", cwd=dst)
        if old != revision:
            if not previous or old != previous[1] or identity(previous[0]) != identity(url):
                raise InitError("CivetWeb revision changed locally; inspect first")
            git("fetch", "--no-tags", url, revision, cwd=dst)
            git("checkout", "--detach", revision, cwd=dst, capture=False)
    generated = checked(root, "src/mpv/subprojects/cinema-civetweb/meson.build")
    content = wrapper.read_bytes()
    if generated.exists():
        if generated.read_bytes() != content:
            if not previous or generated.read_bytes() != previous[2]:
                raise InitError("CivetWeb generated wrapper differs; do not overwrite")
            generated.write_bytes(content)
    else:
        generated.write_bytes(content)
    dirty(dst, allowed=("?? meson.build",))
    if git("rev-parse", "HEAD", cwd=dst) != revision:
        raise InitError("CivetWeb checkout does not match wrap")


def verify_locks(root: Path) -> list[str]:
    """Latest source synchronization deliberately does not rewrite version pins."""
    builder = root / "src/mpv-winbuild/hdr210"
    app = root / "src/yuplayer/scripts/linux"
    mismatches = []
    for name in ("cb1-development.lock.json", "cb1-full.lock.json"):
        source = builder / name
        app_copy = app / name
        if not source.is_file() or not app_copy.is_file():
            mismatches.append(f"Missing {name}; update locked integration before building")
            continue
        if json.loads(source.read_text(encoding="utf-8")) != json.loads(app_copy.read_text(encoding="utf-8")):
            mismatches.append(f"{name}: builder/app copies differ")
        lock = json.loads(source.read_text(encoding="utf-8"))
        for repo, entry in lock["source"].items():
            path = checked(root, f"src/{repo}")
            if (git("rev-parse", "HEAD", cwd=path) != entry["revision"]
                    or git("rev-parse", "HEAD^{tree}", cwd=path) != entry["tree"]):
                mismatches.append(f"{name}: {repo} remote HEAD differs from integration lock")
        for rel, sha in lock["libplacebo_submodules"].items():
            src = checked(root, f"src/libplacebo/{rel}")
            if not exists_checkout(src) or git("rev-parse", "HEAD", cwd=src) != sha:
                mismatches.append(f"{name}: libplacebo submodule {rel} differs from lock")
        if git("rev-parse", "HEAD", cwd=root / "src/mpv/subprojects/cinema-civetweb") != lock["integration"]["civetweb"]:
            mismatches.append(f"{name}: CivetWeb differs from lock")
    private = app / "cb1-private-sdk.lock.json"
    if private.is_file():
        expected = json.loads(private.read_text(encoding="utf-8"))["hdr210"]
        hdr = root / "src/hdr210-gpu"
        if (git("rev-parse", "HEAD", cwd=hdr) != expected["revision"]
                or git("rev-parse", "HEAD^{tree}", cwd=hdr) != expected["tree"]):
            mismatches.append("Private HDR210 source differs from app lock")
    else:
        mismatches.append("Missing authorized private SDK lock")
    # This source dependency is acquired independently of the legacy binary
    # libbluray provider. Do not certify it as the currently linked library.
    libbluray_lock = app / "libbluray-source.lock.json"
    if not libbluray_lock.is_file():
        mismatches.append("Missing authorized libbluray source lock")
    else:
        expected = json.loads(libbluray_lock.read_text(encoding="utf-8"))
        if (expected.get("schema") != 1 or expected.get("path") != "src/libbluray"
                or expected.get("branch") != BRANCH
                or set(expected.get("submodules", {})) != {"contrib/libudfread"}):
            raise InitError("Invalid libbluray source lock")
        path = checked(root, expected["path"])
        if (git("rev-parse", "HEAD", cwd=path) != expected["revision"]
                or git("rev-parse", "HEAD^{tree}", cwd=path) != expected["tree"]):
            mismatches.append("libbluray source differs from integration lock")
        for rel, sha in expected["submodules"].items():
            nested = checked(path, rel)
            if not exists_checkout(nested):
                mismatches.append(f"libbluray submodule {rel} is missing")
            else:
                checkout_root(nested)
                dirty(nested)
                if git("rev-parse", "HEAD", cwd=nested) != sha:
                    mismatches.append(f"libbluray submodule {rel} differs from lock")
    return mismatches


def sync(root: Path, remotes: dict[str, str]) -> list[str]:
    for url in remotes.values():
        identity(url)
    check_civetweb(root)
    # Check ignored/hidden nested modifications before any checkout updates.
    udfread = checked(root, "src/libbluray/contrib/libudfread")
    if exists_checkout(udfread):
        checkout_root(udfread)
        dirty(udfread)
    prev = None
    if (root / "src/mpv/subprojects/cinema-civetweb/.git").exists():
        url, ref, wrapper = civetweb_spec(root / "src/mpv")
        prev = (url, ref, wrapper.read_bytes())
    prepare_sources(root, remotes)
    for repo in remotes:
        path = root / "src" / repo
        if (path / ".gitmodules").exists():
            git("submodule", "update", "--init", "--recursive", "--checkout", cwd=path, capture=False)
    hydrate_civetweb(root, prev)
    for repo in remotes:
        preflight(root / "src" / repo, remotes[repo])
    return verify_locks(root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent,
                        help="Workspace root; default is the directory containing this script")
    parser.add_argument("--hdr210-repo", default=os.environ.get("YU_HDR210_REPO"),
                        help="Authorized private repository URL; required for a new checkout")
    parser.add_argument("--yuplayer-repo", default=os.environ.get("YU_PLAYER_REPO"),
                        help="Authorized private repository URL; required for a new checkout")
    parser.add_argument("--libbluray-repo", default=os.environ.get("YU_LIBBLURAY_REPO"),
                        help="Authorized libbluray repository URL; required for a new checkout")
    parser.add_argument("--self-test", action="store_true",
                        help="Run the built-in offline initialization regression suite")
    parser.add_argument("--layout-only", action="store_true",
                        help="Create/check empty directory layout; no Git/network operations")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    root = args.root.absolute()
    try:
        if root.resolve() != root or root.is_symlink():
            raise InitError("Workspace root must not be a symbolic link or redirected path")
        root.mkdir(parents=True, exist_ok=True)
        make_layout(root)
        if args.layout_only:
            print(f"[layout] {root}: OK; no source sync")
            return 0
        remotes = dict(PUBLIC)
        for name, supplied in zip(PRIVATE, (args.hdr210_repo, args.yuplayer_repo, args.libbluray_repo)):
            path = checked(root, f"src/{name}")
            if supplied:
                remotes[name] = supplied
            elif exists_checkout(path):
                remotes[name] = origin(path)
            else:
                flag = {"hdr210-gpu": "hdr210", "yuplayer": "yuplayer", "libbluray": "libbluray"}[name]
                raise InitError(f"Specify the authorized --{flag}-repo URL")
        with workspace_lock(root):
            mismatches = sync(root, remotes)
        if mismatches:
            for message in dict.fromkeys(mismatches):
                print(f"[lock mismatch] {message}", file=sys.stderr)
            print("Sources synchronized, but integration locks differ. Do not build or publish until resolved.", file=sys.stderr)
            return 2
        print("Workspace sources and integration locks verified. Toolchains/dependencies still need provisioning.")
        return 0
    except (InitError, OSError, ValueError, KeyError, configparser.Error) as exc:
        print(f"Initialization stopped: {exc}", file=sys.stderr)
        return 1


# Offline self-test implementation is kept here so bootstrap is a single file.
def self_test() -> int:
    import tempfile
    import unittest
    from unittest.mock import patch
    init = sys.modules[__name__]

    def git(repo, *args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


    def commit(repo, message):
        git(repo, "add", "-A")
        git(repo, "-c", "user.name=Bootstrap Test", "-c", "user.email=test@example.invalid",
            "commit", "-m", message)
        return git(repo, "rev-parse", "HEAD")


    def new_repo(repo):
        repo.mkdir(parents=True)
        git(repo, "init", "-q", "-b", init.BRANCH)
        (repo / "file.txt").write_text("initial\n", encoding="utf-8")
        commit(repo, "initial")
        return repo


    class Layout(unittest.TestCase):
        def test_layout_only_creates_empty_slots(self):
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve() / "build workspace"
                with patch.object(init, "git", side_effect=AssertionError("unexpected Git call")):
                    self.assertEqual(init.main(["--root", str(root), "--layout-only"]), 0)
                for rel in ("src", "deps/toolchains", "logs", "qa",
                            "out/linux-x64/qa", "out/linux-x64/full",
                            "out/windows-x64/qa", "out/windows-x64/full"):
                    self.assertTrue((root / rel).is_dir(), rel)
                self.assertFalse((root / "out/linux-x64/full/stage").exists())
                self.assertFalse((root / "doc").exists())
                self.assertFalse((root / "worktrees").exists())
                (root / "logs/keep.txt").write_text("keep")
                init.make_layout(root)
                self.assertEqual((root / "logs/keep.txt").read_text(), "keep")

        def test_redirected_directory_rejected(self):
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve() / "workspace"
                root.mkdir()
                outside = Path(temp).resolve() / "outside"
                outside.mkdir()
                try:
                    (root / "src").symlink_to(outside, target_is_directory=True)
                except OSError:
                    self.skipTest("symlinks not available")
                with self.assertRaises(init.InitError):
                    init.make_layout(root)
                self.assertEqual(list(outside.iterdir()), [])

        def test_identity_forms(self):
            self.assertEqual(init.identity("git@github.com:longmao3663/MPV.git"),
                             init.identity("https://github.com/longmao3663/mpv"))
            self.assertNotEqual(init.identity("https://github.com/other/mpv"),
                                init.identity("https://github.com/longmao3663/mpv"))
            with self.assertRaises(init.InitError):
                init.identity("https://user:secret@github.com/longmao3663/mpv")

        def test_busy_lock(self):
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                init.make_layout(root)
                with init.workspace_lock(root):
                    # Test a separate process to match Windows locking semantics.
                    proc = subprocess.run(
                        [sys.executable, "-B", "-c",
                         "from pathlib import Path; import runpy,sys; "
                         "f=runpy.run_path(sys.argv[1])['workspace_lock']; "
                         "f(Path(sys.argv[2])).__enter__()", str(Path(__file__).resolve()), str(root)],
                        capture_output=True, text=True)
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn("lock busy", proc.stderr)


    class RealGit(unittest.TestCase):
        def setUp(self):
            self.temp = tempfile.TemporaryDirectory()
            self.addCleanup(self.temp.cleanup)
            self.parent = Path(self.temp.name).resolve()
            self.root = self.parent / "workspace"
            self.root.mkdir()
            init.make_layout(self.root)
            self.sources = {name: new_repo(self.parent / "repos" / name)
                            for name in (*init.PUBLIC, *init.PRIVATE)}
            self.remotes = {name: str(repo) for name, repo in self.sources.items()}
            sub = new_repo(self.parent / "repos" / "libplacebo-nested")
            lp = self.sources["libplacebo"]
            git(lp, "-c", "protocol.file.allow=always", "submodule", "add",
                str(sub), "3rdparty/example")
            commit(lp, "lock nested source")
            sub_sha = git(sub, "rev-parse", "HEAD")
            bluray = self.sources["libbluray"]
            udf = new_repo(self.parent / "repos" / "libudfread")
            git(bluray, "-c", "protocol.file.allow=always", "submodule", "add",
                str(udf), "contrib/libudfread")
            commit(bluray, "lock udfread source")
            # The only URLs in this test are our temporary local repositories.
            self.protocol = patch.dict(os.environ, {"GIT_ALLOW_PROTOCOL": "file"})
            self.protocol.start()
            self.addCleanup(self.protocol.stop)
            self.civet = new_repo(self.parent / "repos" / "civetweb")
            self.civet_sha = git(self.civet, "rev-parse", "HEAD")
            mpv = self.sources["mpv"]
            wrapper = mpv / "subprojects/packagefiles/cinema-civetweb/meson.build"
            wrapper.parent.mkdir(parents=True)
            wrapper.write_text("project('civetweb')\n")
            (mpv / ".gitignore").write_text("subprojects/cinema-civetweb/\n")
            commit(mpv, "wrap fixture")
            self.civet_patch = patch.object(init, "civetweb_spec", lambda p: (
                str(self.civet), self.civet_sha,
                p / "subprojects/packagefiles/cinema-civetweb/meson.build"))
            self.civet_patch.start()
            self.addCleanup(self.civet_patch.stop)
            pins = {
                "source": {name: {"revision": git(self.sources[name], "rev-parse", "HEAD"),
                                  "tree": git(self.sources[name], "rev-parse", "HEAD^{tree}")}
                           for name in ("ffmpeg", "libplacebo", "cb1", "mpv")},
                "libplacebo_submodules": {"3rdparty/example": sub_sha},
                "integration": {"civetweb": self.civet_sha}
            }
            app = self.sources["yuplayer"] / "scripts/linux"
            builder = self.sources["mpv-winbuild"] / "hdr210"
            app.mkdir(parents=True)
            builder.mkdir(parents=True)
            for name in ("cb1-development.lock.json", "cb1-full.lock.json"):
                for dir in (app, builder):
                    (dir / name).write_text(json.dumps(pins))
            hdr = self.sources["hdr210-gpu"]
            (app / "cb1-private-sdk.lock.json").write_text(json.dumps({"hdr210": {
                "revision": git(hdr, "rev-parse", "HEAD"),
                "tree": git(hdr, "rev-parse", "HEAD^{tree}")}}))
            (app / "libbluray-source.lock.json").write_text(json.dumps({
                "schema": 1, "path": "src/libbluray", "branch": init.BRANCH,
                "revision": git(bluray, "rev-parse", "HEAD"),
                "tree": git(bluray, "rev-parse", "HEAD^{tree}"),
                "submodules": {"contrib/libudfread": git(udf, "rev-parse", "HEAD")}}))
            commit(self.sources["yuplayer"], "private and public integration locks")
            commit(self.sources["mpv-winbuild"], "public integration locks")

        def heads(self):
            return {n: git(self.root / "src" / n, "rev-parse", "HEAD") for n in self.remotes}

        def install(self):
            with init.workspace_lock(self.root):
                return init.sync(self.root, self.remotes)

        def test_new_and_repeat_and_advance(self):
            self.assertEqual(self.install(), [])
            self.assertEqual(self.heads(), {n: git(r, "rev-parse", "HEAD")
                                           for n, r in self.sources.items()})
            original = self.heads()
            self.assertEqual(git(self.root / "src/libplacebo/3rdparty/example", "rev-parse", "HEAD"),
                             git(self.parent / "repos/libplacebo-nested", "rev-parse", "HEAD"))
            self.assertEqual(self.install(), [])
            self.assertEqual(self.heads(), original)
            # Exact old pin must not silently change with the latest upstream.
            (self.sources["ffmpeg"] / "file.txt").write_text("new upstream")
            new = commit(self.sources["ffmpeg"], "advance")
            mismatch = self.install()
            self.assertTrue(any("ffmpeg" in m for m in mismatch))
            self.assertEqual(self.heads()["ffmpeg"], new)
            # Accept a previous wrapper-only hydrated nested checkout without origin.
            nested = self.root / "src/mpv/subprojects/cinema-civetweb"
            git(nested, "remote", "remove", "origin")
            init.check_civetweb(self.root)

        def test_libbluray_dependency_lock(self):
            self.assertEqual(self.install(), [])
            path = self.root / "src/libbluray"
            udf = path / "contrib/libudfread"
            self.assertEqual(git(udf, "rev-parse", "HEAD"),
                             git(self.parent / "repos/libudfread", "rev-parse", "HEAD"))
            (self.sources["libbluray"] / "file.txt").write_text("new source")
            rev = commit(self.sources["libbluray"], "advance bluray")
            self.assertTrue(any("libbluray source differs" in m for m in self.install()))
            self.assertEqual(git(path, "rev-parse", "HEAD"), rev)

        def test_libbluray_hidden_submodule_stops_sync(self):
            self.assertEqual(self.install(), [])
            udf = self.root / "src/libbluray/contrib/libudfread"
            git(udf, "update-index", "--assume-unchanged", "file.txt")
            with self.assertRaisesRegex(init.InitError, "Hidden index"):
                self.install()

        def test_dirty_stops_all_before_update(self):
            self.assertEqual(self.install(), [])
            heads = self.heads()
            (self.sources["ffmpeg"] / "file.txt").write_text("new")
            commit(self.sources["ffmpeg"], "advance remote")
            dirty = self.root / "src/yuplayer/file.txt"
            dirty.write_text("local edits")
            with self.assertRaisesRegex(init.InitError, "Uncommitted"):
                self.install()
            self.assertEqual(self.heads(), heads)
            self.assertEqual(dirty.read_text(), "local edits")

        def test_ahead_and_wrong_branch_not_overwritten(self):
            self.assertEqual(self.install(), [])
            base = self.root / "src/yuplayer"
            (base / "file.txt").write_text("local")
            local = commit(base, "local commit")
            with self.assertRaisesRegex(init.InitError, "ahead/diverged"):
                self.install()
            self.assertEqual(git(base, "rev-parse", "HEAD"), local)
            git(base, "checkout", "-b", "local-dev")
            with self.assertRaisesRegex(init.InitError, "not on br_dev_dv"):
                self.install()

        def test_wrong_origin_and_unrelated_directory(self):
            wrong = self.root / "src/yuplayer"
            wrong.mkdir()
            (wrong / "keep.txt").write_text("user")
            with self.assertRaisesRegex(init.InitError, "Not an independent"):
                self.install()
            self.assertEqual((wrong / "keep.txt").read_text(), "user")
            (wrong / "keep.txt").unlink()
            self.assertEqual(self.install(), [])
            git(wrong, "remote", "set-url", "origin", str(self.sources["cb1"]))
            with self.assertRaisesRegex(init.InitError, "Unexpected origin"):
                self.install()

        def test_generated_wrapper_not_overwritten(self):
            self.assertEqual(self.install(), [])
            generated = self.root / "src/mpv/subprojects/cinema-civetweb/meson.build"
            generated.write_text("manual change")
            with self.assertRaisesRegex(init.InitError, "wrapper differs"):
                self.install()
            self.assertEqual(generated.read_text(), "manual change")

        def test_hidden_index_rejected(self):
            self.assertEqual(self.install(), [])
            repo = self.root / "src/ffmpeg"
            git(repo, "update-index", "--assume-unchanged", "file.txt")
            with self.assertRaisesRegex(init.InitError, "Hidden index"):
                self.install()



    suite = unittest.TestSuite()
    for case in (Layout, RealGit):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(case))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
