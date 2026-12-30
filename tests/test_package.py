"""Tests for splunk_release.package."""

from unittest import TestCase

import io
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from splunk_release import package


def check_package():
    # Package stages the source and calls the Splunk Packaging Toolkit CLI.
    with tempfile.TemporaryDirectory() as tmp:
        stage, dist = Path(tmp, "build", "my_ta"), Path(tmp, "dist")
        with (
            patch("splunk_release.package.STAGE", stage),
            patch("splunk_release.package.DIST", dist),
            patch("splunk_release.package.stage") as stage_source,
            patch("splunk_release.package.app_conf_required") as required,
            patch("splunk_release.package.write_manifest") as write_manifest,
            patch("splunk_release.package.run") as run,
        ):
            package.package()
        required.assert_called_once_with(package.SRC, package.APP)
        stage_source.assert_called_once_with()
        write_manifest.assert_called_once_with(stage / "app.manifest")
        assert run.call_args.args[0] == [
            "slim",
            "package",
            str(stage),
            "-o",
            str(dist),
        ]
        assert run.call_args.kwargs["check"] is True

    # Sorting orders stanzas and keys with one blank line between stanzas.
    with tempfile.TemporaryDirectory() as tmp:
        conf = Path(tmp, "default", "props.conf")
        conf.parent.mkdir()
        conf.write_text("[zeta]\nb = 2\na = 1\n\n\n[alpha]\nx = 8\n")
        with redirect_stdout(io.StringIO()):
            package.sort_confs(tmp)
        assert conf.read_text() == "[alpha]\nx = 8\n\n[zeta]\na = 1\nb = 2\n"
        # Lines that are not a setting are removed; continued values and unknown keys stay.
        conf.write_text("[ui]\nlabel = X\n\\\\\n\n[launcher]\njunk\nnew_key = 1\nsearch = a \\\n\\\nb\n")
        with redirect_stdout(io.StringIO()):
            package.sort_confs(tmp)
        assert conf.read_text() == "[launcher]\nnew_key = 1\nsearch = a \\\n\\\nb\n\n[ui]\nlabel = X\n"
        # .meta files put [] first, then stanzas without "/", then stanzas with "/".
        meta = Path(tmp, "metadata", "default.meta")
        meta.parent.mkdir()
        meta.write_text("[views/b]\nexport = system\n\n[zeta]\nowner = nobody\n\n[]\nexport = none\naccess = read : [ * ]\n\n[alpha]\nexport = system\n")
        package.sort_confs(tmp)
        assert meta.read_text() == (
            "[]\naccess = read : [ * ]\nexport = none\n\n[alpha]\nexport = system\n\n"
            "[zeta]\nowner = nobody\n\n[views/b]\nexport = system\n"
        )


def check_repair_manifest():
    # An empty manifest is removed, a BOM is stripped, and any other content stays for slim to check.
    valid = b'{"schemaVersion": "2.0.0"}'
    bom = b"\xef\xbb\xbf"
    cases = [(b"", None), (b" \r\n", None), (bom, None), (b"{}\n", None),
             (bom + valid, valid), (valid, valid), (b'{"info": ', b'{"info": ')]
    for before, after in cases:
        with tempfile.TemporaryDirectory() as tmp:
            src, stage = Path(tmp, "package"), Path(tmp, "build", "my_ta")
            src.mkdir()
            (src / "app.manifest").write_bytes(before)
            with (
                patch("splunk_release.package.SRC", src),
                patch("splunk_release.package.STAGE", stage),
                redirect_stdout(io.StringIO()) as out,
            ):
                package.stage()
            staged = stage / "app.manifest"
            assert (staged.read_bytes() if staged.exists() else None) == after, before
            assert bool(out.getvalue()) == (before != after), before


class PackageTests(TestCase):
    def test_package(self):
        check_package()

    def test_repair_manifest(self):
        check_repair_manifest()


if __name__ == "__main__":
    check_package()
    check_repair_manifest()
    print("ok")
