"""A test image's candidate set: built packages and the channel's, signed by a key made for the set."""
import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test"))
import fixtures  # noqa: E402

spec = importlib.util.spec_from_file_location("assemble_set", ROOT / "builder/assemble_set.py")
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
PLATFORM = "b" * 40


class AssembleSetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.candidate = fixtures.Signer(cls.base / "candidate", candidate_lane="edge")
        cls.channel = fixtures.Signer(cls.base / "channel", "Channel fixture <channel@example.invalid>")
        cls.trust = fixtures.channel_trust(cls.base, cls.candidate, cls.channel)
        contents = fixtures.default_contents()
        for name in fixtures.POLICY["platform_packages"]:
            contents[name][a.candidate_set.REVISION_FILES[name]] = (PLATFORM + "\n").encode()
        cls.built = cls.base / "built"
        cls.built.mkdir()
        for name in fixtures.POLICY["runtime_packages"]:
            version = fixtures.VERSIONS[name]
            fixtures.write_archive(cls.built / f"{name}-{version}-aarch64.pkg.tar.xz", name, version, contents[name],
                                   fixtures.depends(name, fixtures.VERSIONS))
        edge = fixtures.channel_contents()
        for tree in fixtures.POLICY["edge_device_trees"]:
            edge["linux-aurora"][f"usr/lib/modules/{fixtures.RELEASE}/dtbs/{tree}.dtb"] = fixtures.dtb(tree)
        cls.database, _ = fixtures.make_channel(cls.base / "edge", cls.channel, contents=edge)

    @classmethod
    def tearDownClass(cls):
        cls.candidate.close()
        cls.channel.close()
        cls.tmp.cleanup()

    def setUp(self):
        self.work = Path(tempfile.mkdtemp(dir=self.base))
        self.damaged = None
        original = a.download
        self.addCleanup(setattr, a, "download", original)
        a.download = self.download

    def download(self, url, path):
        name = url.rsplit("/", 1)[1]
        shutil.copyfile(self.database if name == "omarchy.db" else self.base / "edge/packages" / name, path)
        if self.damaged and name.startswith(self.damaged) and not name.endswith(".sig"):
            data = bytearray(path.read_bytes())
            data[-1] ^= 1
            path.write_bytes(data)

    def assemble(self, packages=None, source=fixtures.SOURCE, platform=PLATFORM):
        cache = self.work / "cache"
        cache.mkdir()
        return a.assemble(packages or self.built, source, platform, "collie-test", self.work / "set", cache, self.trust)

    def test_the_set_verifies_with_its_own_key_alone(self):
        self.assemble()
        with self.assertRaisesRegex(ValueError, "invalid signature"):
            a.candidate_set.describe(self.work / "set", self.trust)
        a.candidate_set.write_trust(self.work / "set/candidate-signing-key.asc", self.work / "trust", self.trust)
        a.candidate_set.describe(self.work / "set", self.work / "trust")

    def test_an_altered_channel_package_is_not_signed(self):
        self.damaged = "linux-aurora-headers"
        with self.assertRaisesRegex(ValueError, "not the archive the channel database lists"):
            self.assemble()
        self.assertFalse((self.work / "set").exists())

    def test_a_package_built_from_another_commit_is_refused(self):
        with self.assertRaisesRegex(ValueError, "mixed package sources: collie-mac"):
            self.assemble(platform="c" * 40)

    def test_a_missing_runtime_package_is_refused(self):
        packages = self.work / "built"
        shutil.copytree(self.built, packages)
        next(packages.glob("collie-settings-*")).unlink()
        with self.assertRaisesRegex(ValueError, "missing collie-settings"):
            self.assemble(packages)


if __name__ == "__main__":
    unittest.main()
