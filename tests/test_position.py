# Copyright (C) 2026 ccdale
# Created by Copilot on 2026-12-05.
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; version 2 of the License.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software Foundation,
# Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301, USA.
# See README.COPYING (readme.copying) for the full license.

import contextlib
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time
import unittest


REPOSITORY = Path(__file__).resolve().parents[1]


class PositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("DISPLAY") or not shutil.which("xprop"):
            raise unittest.SkipTest("Requires an X display and xprop")
        subprocess.run(
            ["xprop", "-root", "_NET_CLIENT_LIST"],
            check=True, capture_output=True,
        )

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="civ-position-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.config = self.root / "config"
        self.environment = dict(os.environ, XDG_CONFIG_HOME=str(self.config))

    def image(self, name):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPOSITORY / "intro.jpg", path)
        return path

    @contextlib.contextmanager
    def viewer(self, *arguments):
        with tempfile.TemporaryFile(mode="w+") as errors:
            process = subprocess.Popen(
                [str(REPOSITORY / "civ"), *map(str, arguments)],
                cwd=self.root, stdout=subprocess.DEVNULL, stderr=errors,
                env=self.environment,
            )
            try:
                yield process, errors
            finally:
                if process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)

    def wait_for(self, process, predicate):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            self.assertIsNone(process.poll(), "Viewer exited unexpectedly")
            if predicate():
                return
            time.sleep(0.05)
        self.fail(f"Timed out waiting for viewer state; title: {self.title(process)}")

    def title(self, process):
        clients = subprocess.check_output(
            ["xprop", "-root", "_NET_CLIENT_LIST"], text=True,
        )
        for window in re.findall(r"0x[0-9a-fA-F]+", clients):
            pid = subprocess.run(
                ["xprop", "-id", window, "_NET_WM_PID"],
                text=True, capture_output=True,
            )
            if pid.returncode and "BadWindow" in pid.stderr:
                continue
            pid.check_returncode()
            if re.search(rf"= {process.pid}\s*$", pid.stdout):
                return subprocess.check_output(
                    ["xprop", "-id", window, "WM_NAME"], text=True,
                )
        return ""

    def displayed(self, process, image, count):
        self.wait_for(
            process,
            lambda: f"civ: {image} " in self.title(process)
            and count in self.title(process),
        )

    def saved(self, process, directory, image):
        filename = directory / ".civ-position"
        self.wait_for(
            process,
            lambda: filename.exists() and filename.read_bytes() == os.fsencode(image),
        )

    def test_recursive_navigation_and_resume_after_list_changes(self):
        self.image("album/a.jpg")
        self.image("album/sub/b.jpg")
        album = self.root / "album"
        with self.viewer("-u", album) as (process, _):
            self.displayed(process, album / "a.jpg", "[1/2]")
            process.send_signal(signal.SIGUSR1)
            self.displayed(process, album / "sub/b.jpg", "[2/2]")
            self.saved(process, album, "sub/b.jpg")
        self.assertFalse((album / "sub/.civ-position").exists())
        self.image("album/0.jpg")
        with self.viewer("-u", "-r", album / "../album") as (process, _):
            self.displayed(process, album / "../album/sub/b.jpg", "[3/3]")
        with self.viewer("-u", "-S", "-n", album) as (process, _):
            self.wait_for(
                process,
                lambda: f"civ: {album / 'sub/b.jpg'} " in self.title(process)
                and re.search(r"\[[1-3]/3\]", self.title(process)),
            )

    def test_multiple_folders_and_missing_saved_image(self):
        a = self.image("a/a.jpg")
        b = self.image("ab/b.jpg")
        c = self.image("ab/c.jpg")
        (a.parent / ".civ-position").write_bytes(b"missing.jpg")
        (b.parent / ".civ-position").write_bytes(b"b.jpg")
        with self.viewer(a.parent, b.parent) as (process, _):
            self.displayed(process, b, "[2/3]")
            process.send_signal(signal.SIGUSR1)
            self.displayed(process, c, "[3/3]")
            self.saved(process, b.parent, "c.jpg")
        self.assertEqual((a.parent / ".civ-position").read_bytes(), b"missing.jpg")
        (a.parent / ".civ-position").write_bytes(b"a.jpg")
        with self.viewer(a.parent, b.parent) as (process, _):
            self.displayed(process, a, "[1/3]")

    def test_explicit_browse_and_readonly_override_saved_random_start(self):
        a = self.image("album/a.jpg")
        b = self.image("album/b.jpg")
        state = a.parent / ".civ-position"
        state.write_bytes(b"b.jpg")
        with self.viewer("-B", "-R", "-r", a) as (process, _):
            self.displayed(process, a, "[1/2]")
            self.saved(process, a.parent, "a.jpg")
        with self.viewer("-R", b) as (process, _):
            self.displayed(process, b, "[1/1]")
            self.saved(process, b.parent, "b.jpg")
        with self.viewer("-r", a.parent, b) as (process, _):
            self.displayed(process, b, "[2/3]")
        with self.viewer("-R", a.parent) as (process, _):
            self.displayed(process, b, "[2/2]")
            process.send_signal(signal.SIGUSR2)
            self.displayed(process, a, "[1/2]")
            self.saved(process, a.parent, "a.jpg")

    def test_overlapping_roots_save_to_most_specific_folder(self):
        self.image("album/a.jpg")
        b = self.image("album/sub/b.jpg")
        album = self.root / "album"
        (album / ".civ-position").write_bytes(b"sub/b.jpg")
        with self.viewer("-u", album, b.parent) as (process, _):
            self.displayed(process, b, "[2/3]")
            self.saved(process, b.parent, "b.jpg")

    def test_invalid_state_and_write_errors_do_not_prevent_viewing(self):
        a = self.image("album/a.jpg")
        state = a.parent / ".civ-position"
        for invalid, message in (
            (b"", "invalid image path"),
            (b"../outside.jpg", "outside its folder"),
            (b"a.jpg\0junk", "invalid image path"),
        ):
            with self.subTest(state=invalid):
                state.write_bytes(invalid)
                with self.viewer(a.parent) as (process, errors):
                    self.displayed(process, a, "[1/1]")
                    self.saved(process, a.parent, "a.jpg")
                    errors.seek(0)
                    self.assertIn(message, errors.read())
        state.unlink()
        state.mkdir()
        with self.viewer(a.parent) as (process, errors):
            self.displayed(process, a, "[1/1]")
            self.wait_for(
                process,
                lambda: self.has_save_error(errors),
            )

    @staticmethod
    def has_save_error(errors):
        errors.seek(0)
        return "civ: cannot save" in errors.read()

    def test_failed_image_does_not_overwrite_saved_position(self):
        bad = self.root / "bad.jpg"
        bad.write_bytes(b"not an image")
        state = self.root / ".civ-position"
        state.write_bytes(b"previous.jpg")
        with self.viewer(bad) as (process, errors):
            self.assertEqual(process.wait(timeout=8), 0)
            errors.seek(0)
            self.assertIn("Unable to read file:", errors.read())
        self.assertEqual(state.read_bytes(), b"previous.jpg")

    def settings(self, contents):
        self.config.mkdir(exist_ok=True)
        (self.config / "civ.settings").write_text(contents)

    def fullscreen(self, process):
        clients = subprocess.check_output(
            ["xprop", "-root", "_NET_CLIENT_LIST"], text=True,
        )
        for window in re.findall(r"0x[0-9a-fA-F]+", clients):
            properties = subprocess.run(
                ["xprop", "-id", window, "_NET_WM_PID", "_NET_WM_STATE"],
                text=True, capture_output=True,
            )
            if properties.returncode and "BadWindow" in properties.stderr:
                continue
            properties.check_returncode()
            if re.search(rf"= {process.pid}\s*$", properties.stdout, re.MULTILINE):
                return "_NET_WM_STATE_FULLSCREEN" in properties.stdout
        return False

    def test_configured_fum_matches_explicit_options(self):
        image = self.image("album with spaces/subfolder/photo.jpg")
        album = image.parent.parent
        with self.viewer("--no-config", "-fum", album) as (process, _):
            self.displayed(process, image, "[1/1]")
            self.wait_for(process, lambda: self.fullscreen(process))
            expected_zoom = re.search(r"\d+%", self.title(process)).group()
        self.settings("# My defaults\nfullscreen=true\nrecursive=true\nmaxpect=true\n")
        with self.viewer(album) as (process, _):
            self.displayed(process, image, "[1/1]")
            self.wait_for(process, lambda: self.fullscreen(process))
            self.assertIn(expected_zoom, self.title(process))

    def test_command_line_values_override_config_and_bypass_works(self):
        image = self.image("album/photo.jpg")
        self.settings("fullscreen=true\nfixed_zoom=150\nbg_color=dark gray\n")
        with self.viewer("-W", "200", image) as (process, _):
            self.displayed(process, image, "[1/1]")
            self.assertIn("200%", self.title(process))
        with self.viewer("--no-config", image) as (process, _):
            self.displayed(process, image, "[1/1]")
            self.assertIn("100%", self.title(process))
            self.assertFalse(self.fullscreen(process))
        self.settings("fullscreen=false\nrecursive=false\nmaxpect=false\n")
        with self.viewer(image) as (process, _):
            self.displayed(process, image, "[1/1]")
            self.assertIn("100%", self.title(process))
            self.assertFalse(self.fullscreen(process))

    def test_invalid_settings_report_errors_and_can_be_bypassed(self):
        image = self.image("album/photo.jpg")
        for invalid in (
            "unknown=true\n", "fullscreen=maybe\n", "not a setting\n",
            "file=images.txt\n", "[other]\nfullscreen=true\n",
        ):
            with self.subTest(settings=invalid):
                self.settings(invalid)
                result = subprocess.run(
                    [str(REPOSITORY / "civ"), str(image)],
                    env=self.environment, capture_output=True, text=True, timeout=8,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn("civ: cannot load settings", result.stderr)
        with self.viewer("--no-config", image) as (process, _):
            self.displayed(process, image, "[1/1]")
        for arguments in (["--artist_ignore", "--no-config", str(image)],
                          ["--", "--no-config"]):
            result = subprocess.run(
                [str(REPOSITORY / "civ"), *arguments], cwd=self.root,
                env=self.environment, capture_output=True, text=True, timeout=8,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("civ: cannot load settings", result.stderr)

    def test_empty_settings_and_settings_read_errors(self):
        image = self.image("album/photo.jpg")
        self.settings("# No defaults yet\n\n")
        with self.viewer(image) as (process, _):
            self.displayed(process, image, "[1/1]")
        filename = self.config / "civ.settings"
        filename.unlink()
        filename.mkdir()
        result = subprocess.run(
            [str(REPOSITORY / "civ"), str(image)], env=self.environment,
            capture_output=True, text=True, timeout=8,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("civ: cannot load settings", result.stderr)


if __name__ == "__main__":
    unittest.main()
