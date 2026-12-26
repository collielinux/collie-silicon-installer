"""Assembles a candidate set for a Collie test image, signed with a key made for it.

A candidate set is signed whole by one key. Collie's four runtime packages come
from the archives just built; the boot, support and raw Stage 1 packages come
from Omarchy's channel, each checked against the channel's database and its
signature by the channel key before it is signed again. The signing key is made
here, signs this set and is thrown away with its scratch directory: only
candidate-signing-key.asc, its public half, is left, for mac-image-inputs and
build-mac-image (--candidate-key). Nothing is published.

Usage:
  assemble_set.py --packages DIR --source-commit SHA --platform-commit SHA
                  --set NAME [--cache DIR] OUT

--packages holds the built collie-desktop, collie-settings, collie-mac and
collie-mac-boot archives, one each. --source-commit is Collie's commit and
--platform-commit the one collie-mac and collie-mac-boot were built from. OUT
must not exist.
"""
import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f'{name}.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


channel_set = _load('channel_set')
candidate_set = channel_set.candidate_set
require, digest = candidate_set.require, candidate_set.digest
SERVER = 'https://pkgs.omarchy.org/{lane}/aarch64/'


def download(url, path):
    subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--proto', '=https', '--tlsv1.2',
                    '--retry', '3', '--output', str(path), url], check=True)


def built_packages(directory, names):
    """name -> archive for the runtime packages in DIRECTORY."""
    archives = {}
    for path in sorted(directory.iterdir()):
        if '.pkg.tar.' not in path.name or path.name.endswith('.sig'):
            continue
        name = candidate_set.pkginfo(path).get('pkgname', [''])[0]
        require(name in names, f'{path.name} is not a runtime package')
        require(name not in archives, f'{directory} holds {name} twice')
        archives[name] = path
    require(set(archives) == set(names), 'missing ' + ', '.join(sorted(set(names) - set(archives))))
    return archives


def channel_packages(names, lane, cache, trust):
    """name -> (archive, its file name in the channel), checked against the channel's database and key."""
    _, channel = channel_set.load_policy(trust, lane)
    server = SERVER.format(lane=lane)
    # The database moves with every publish; the archives it names do not.
    database = cache / 'omarchy.db'
    download(server + 'omarchy.db', database)
    entries = channel_set.read_database(database)
    chosen = {}
    with tempfile.TemporaryDirectory(prefix='channel-key-') as home:
        channel_set.keyring(Path(home), trust, channel)
        for name in names:
            require(name in entries, f'the {lane} channel does not list {name}')
            filename = entries[name]['FILENAME'][0]
            path = cache / filename
            for suffix in ('', '.sig'):
                if not (cache / (filename + suffix)).is_file():
                    download(server + filename + suffix, cache / (filename + suffix))
            channel_set.verify_archive(Path(home), path, entries[name], channel)
            chosen[name] = (path, filename)
    return chosen


class Signer:
    """A signing key that lasts as long as its scratch directory."""

    def __init__(self, home):
        self.home = home
        self.run('--quick-generate-key', 'Collie test image set (throwaway)', 'ed25519', 'sign', 'never')
        listing = self.run('--with-colons', '--list-keys').decode()
        self.fingerprint = re.search(r'^fpr:+([0-9A-F]{40}):', listing, re.MULTILINE)[1]

    def run(self, *args):
        return subprocess.run(['gpg', '--homedir', str(self.home), '--batch', '--pinentry-mode', 'loopback',
                               '--passphrase', '', *args], check=True, capture_output=True).stdout

    def sign(self, path):
        self.run('--local-user', self.fingerprint, '--detach-sign', '--output', f'{path}.sig', str(path))


def assemble(packages, source_commit, platform_commit, name, out, cache, trust=candidate_set.TRUST):
    policy = candidate_set.load_policy(trust)
    lane = policy['candidate_lane']
    loader = candidate_set.boot_loader(policy, lane)
    wanted = candidate_set.boot_packages(policy, loader) + policy['support_packages']
    if candidate_set.stage1_only(loader):
        wanted.append(candidate_set.stage1_only(loader))
    source = {'repository': policy['source_repositories'][0], 'commit': source_commit}
    platform = {'repository': policy['platform_repositories'][0], 'commit': platform_commit}
    archives = [(path, path.name, platform if package in policy['platform_packages'] else source)
                for package, path in sorted(built_packages(packages, policy['runtime_packages']).items())]
    for path, filename in channel_packages(wanted, lane, cache, trust).values():
        archives.append((path, filename, {'channel': f'omacom {lane} aarch64',
                                          'url': SERVER.format(lane=lane) + filename}))
    out.mkdir(parents=True)
    entries = []
    for path, filename, origin in archives:
        # A file name here holds no epoch's colon, as candidate_set.from_channel expects.
        copied = out / filename.replace(':', '.')
        shutil.copyfile(path, copied)
        fields = candidate_set.pkginfo(copied)
        entries.append({'name': fields['pkgname'][0], 'version': fields['pkgver'][0], 'arch': fields['arch'][0],
                        'filename': copied.name, 'sha256': digest(copied), 'source': origin})
    manifest = {'schema': 1, 'candidate_only': True, 'set': name, 'source': source,
                'platform_sources': {package: platform_commit for package in policy['platform_packages']},
                'packages': entries}
    manifest['set_sha256'] = candidate_set.set_digest(manifest)
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    # gpg-agent's socket lives in the home, and socket paths are short.
    with tempfile.TemporaryDirectory(prefix='set-', dir='/tmp') as home:
        signer = Signer(Path(home))
        key = out / 'candidate-signing-key.asc'
        key.write_bytes(signer.run('--armor', '--export', signer.fingerprint))
        for entry in entries:
            signer.sign(out / entry['filename'])
        receipt = {
            'schema': 1, 'set': name, 'manifest_sha256': digest(out / 'manifest.json'),
            'set_sha256': manifest['set_sha256'],
            'signer': {'fingerprint': signer.fingerprint, 'key': key.name, 'key_sha256': digest(key)},
            'signatures': [{'file': e['filename'], 'sha256': e['sha256'], 'signature': e['filename'] + '.sig',
                            'signature_sha256': digest(out / (e['filename'] + '.sig'))} for e in entries],
        }
        (out / 'signing.json').write_text(json.dumps(receipt, indent=2) + '\n')
        signer.sign(out / 'signing.json')
        subprocess.run(['gpgconf', '--homedir', home, '--kill', 'gpg-agent'], check=False, capture_output=True)
        # What the image build will check, now rather than an hour into it.
        named = Path(home) / 'trust'
        candidate_set.write_trust(key, named, trust)
        candidate_set.describe(out, named)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--packages', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--platform-commit', required=True)
    parser.add_argument('--set', required=True)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args(argv)
    try:
        for commit in (args.source_commit, args.platform_commit):
            require(candidate_set.HEX40.fullmatch(commit) is not None, f'{commit} is not a full commit')
        with tempfile.TemporaryDirectory(prefix='assemble-set-') as scratch:
            cache = args.cache or Path(scratch)
            cache.mkdir(parents=True, exist_ok=True)
            manifest = assemble(args.packages, args.source_commit, args.platform_commit, args.set, args.out, cache)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'assemble_set: {error}', file=sys.stderr)
        return 1
    for package in manifest['packages']:
        print(package['name'], package['version'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
