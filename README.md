# Collie Mac Installer

A macOS app that installs [Collie](https://github.com/collielinux/collie) on an Apple Silicon Mac, next to macOS. The app is named **Collie Installer** and uses the `org.collie.installer` identifiers (`Packaging/identity.conf`).

This is Collie's fork of [omacom/omarchy-mac-installer](https://github.com/omacom/omarchy-mac-installer), which grew out of [maralcbr/omarchy-mx-mac](https://github.com/maralcbr/omarchy-mx-mac). Nearly all of the work here is theirs. To keep taking their fixes, the fork changes what people see and what the Collie image has to match, and leaves internal names (`OmarchyTheme`, `omarchy_*.py`, `OMARCHY_*`) alone. `CHANGELOG.md`, `docs/` and `evidence/` are upstream's record and describe upstream's releases.

**Status: there is no Collie release yet, and no Collie install has been tried on a real Mac.** Don't use it on a Mac you need. Three things are missing before a release:

- an Apple Developer team to sign and notarize the app (`INSTALLER_TEAM_ID` is still upstream's);
- Collie's own catalog signing key (`Release/trust-root.ed25519.pub` is still upstream's, see [`Release/README.md`](Release/README.md));
- a host for the catalogs and downloads (`INSTALLER_CATALOG_BASE` names an address that isn't set up).

Until then the app finds no catalog and stops before it changes anything.

Installing Collie changes the partition layout of your Mac's internal disk and its boot policy. Read [Before you install](#before-you-install) first.

## Contents

- [Supported Macs](#supported-macs)
- [Before you install](#before-you-install)
- [Install](#install)
- [Release channels](#release-channels)
- [What the installer does](#what-the-installer-does)
- [Update, remove and recover](#update-remove-and-recover)
- [Troubleshooting and bug reports](#troubleshooting-and-bug-reports)
- [Contributing](#contributing)
- [Related repositories and where to ask](#related-repositories-and-where-to-ask)
- [Source layout](#source-layout)
- [Apple restore inputs](#apple-restore-inputs)
- [License](#license)

## Supported Macs

Which Macs a release supports is decided by that release's signed catalog, not by the app alone. The source of truth in this repository is [`scripts/supported-models.json`](scripts/supported-models.json), which records for each board the highest channel it has qualified for. A channel's catalog enables every board qualified at or above that channel, so edge's set always contains rc's, which always contains stable's. rc and stable offer the same 35 boards today, and edge also offers the M4 boards below, all from one image:

- M1: Mac mini, MacBook Air, MacBook Pro 13-inch, iMac 24-inch, MacBook Pro 14/16-inch (M1 Pro/Max), Mac Studio (M1 Max/Ultra)
- M2: MacBook Air 13/15-inch, MacBook Pro 13-inch, Mac mini (M2, M2 Pro), MacBook Pro 14/16-inch (M2 Pro/Max), Mac Studio (M2 Max/Ultra), Mac Pro
- M3: iMac 24-inch, MacBook Pro 14/16-inch (M3, M3 Pro, M3 Max), MacBook Air 13/15-inch
- MacBook Neo (`apple,j700`)

Edge only: every M4 Mac the engine knows (MacBook Pro 14/16-inch with M4, M4 Pro or M4 Max, MacBook Air 13/15-inch, iMac 24-inch, Mac mini with M4 or M4 Pro, Mac Studio with M4 Max). They install through aura's Mach-O Stage 1, need app 2.3.17 or newer, and most have never had a qualified install, so keep macOS and a backup. The floor is the catalog's, so an edge catalog that offers them asks every edge user for 2.3.17, not only M4 owners. It also carries a warning for each of them (`previewNote`), which no released app shows yet.

The per-model names are in [`MacModelNames.swift`](Sources/OmarchyInstallerUXCore/MacModelNames.swift). A Mac whose identifier is not in the signed catalog gets the "This Mac isn't supported yet" screen and cannot be installed. A Mac can be inspected without changing anything: the app checks before it asks for a password.

Not supported:

- The M3 Ultra Mac Studio (`apple,j575d`): the pinned v0.9.2 engine cannot inspect or plan it.
- The 15-inch MacBook Air with M5 (`apple,j815`) and the 14-inch MacBook Pro with M5 Pro (`apple,j714s`): developer catalogs only (`apple,j714s` is admission-only until a developer payload lists 27.2 firmware).
- Every other M5 Mac and every M6 Mac: the pinned engine's device table does not name them yet.

Upstream has installed and run the 11 supported M3 boards and the MacBook Neo on real hardware; Collie has not. A board that has not been tested yet is qualified only for `edge` in `supported-models.json`, so rc and stable do not offer it until the testing team qualifies it on edge ([`docs/mac-release-pipeline.md`](docs/mac-release-pipeline.md#qualification-on-edge)). The M4 boards are there today. A board qualified only for `developer` reaches no channel at all: `apple,j815` and `apple,j714s` are the M5 bring-up boards.

Why a catalog check exists: `make-unsigned-catalog.py` refuses inputs that miss, add or refuse a board, and `publish-channels envelope` refuses to wrap a catalog that lists a Mac but leaves any of its channel's out or disabled. Only an empty "No Mac release yet" catalog lists none. `os-promote` and `catalog_release.py publish` check the destination as well: a catalog signed for another channel, a Mac the channel does not offer, a warning off edge or an app floor below what a listed Mac needs is refused. `os-promote` does not ask an older envelope for every Mac the channel offers, so a rollback to an older catalog stays possible.

## Before you install

- **Back up macOS first.** The installer shrinks your macOS container and adds partitions. The install screen has a checkbox that you must tick ("I have a current backup and approve the disk layout/resize above") before Install unlocks. Local Time Machine snapshots are restore points on the startup disk and are not a backup.
- **Disk space.** The app computes an allocation from your disk and shows a size you can edit in whole gigabytes. It recommends leaving macOS about 38 GB free and warns if the plan leaves less. Free space shown in macOS is not necessarily space the installer can release for a new partition; if it cannot, it says so and does not change the disk.
- **Encryption.** The installed system encrypts its disk at first boot with the password you choose then. The installer text says: "Your first-boot password encrypts Collie. Keep it safe: there's no recovery key." The app records the encryption setting in `collie/install.conf` on the Collie EFI partition; if it cannot be saved, the app tells you Collie will encrypt at first boot. See [EFI encryption handoff](docs/efi-encryption-handoff.md).
- **FileVault.** The app checks the FileVault state of macOS while inspecting the Mac.
- **macOS and hardware.** The app requires macOS 15 or newer (`LSMinimumSystemVersion` 15.0). The MacBook Neo target is recorded as qualified only for firmware 26.6.2 (`Recovery/README.md`).
- **Power and network.** Keep the Mac open and plugged in during installation (the app says so). The install downloads several gigabytes; the app resumes stalled downloads. It also needs HTTPS access to Apple's restore-image servers, see [Apple restore inputs](#apple-restore-inputs).
- **Accounts.** You need a macOS administrator account and its password: the app sets up a privileged helper and authorizes the boot change with your password. Do not run an install while another installer or removal runs on the Mac.
- **Shutdown and Recovery.** The last stage happens in macOS Recovery: you shut down, hold the power button until "Loading startup options" appears, choose Collie, click Continue and sign in with your macOS account. Plan for it before you start.

## Install

There is nothing to download yet. `Packaging/private-test/` builds an ad hoc signed app for testing on a Mac you own, without an Apple Developer account.

## Release channels

The app can read one of three signed catalogs: stable, rc and edge. None is published for Collie, so each reads "Couldn't load" in the **Release channel** menu.

## What the installer does

The screens, in order, as the app words them (`PlainLanguage.swift`):

1. **Check.** Inspects the Mac: model, macOS version, power, FileVault and free disk space. A Mac that is not in the signed catalog stops here ("This Mac isn't supported yet"). One that cannot be confirmed stops at "This Mac isn't ready yet". If Collie is already installed, the app says so and offers [removal](#update-remove-and-recover).
2. **Plan.** Fetches and verifies the channel's signed catalog (Ed25519, trust root in `Release/trust-root.ed25519.pub`) and downloads the pinned engine and image, checking their sizes and SHA-256 digests before use. Shows the disk bar with macOS, free space and Collie, lets you change the Collie size, and holds **Install** until the download is verified and the backup box is ticked.
3. **Authorize.** Takes your macOS administrator account and password, installs the privileged helper and checks that the account is a macOS administrator. The password is not stored in the journal.
4. **Install.** The helper runs the pinned Asahi-based engine, which goes through these recorded phases: checking the disk; removing a previous Collie installation if one exists; preparing disk space (shrinking the macOS APFS container); writing boot files (stub and EFI); preparing the final setup; authorizing startup; installing Collie. The app tails the engine journal for progress and verifies the result against the installation record when it finishes. Afterwards the helper writes the encryption choice to `collie/install.conf` on the EFI partition.
5. **Finish setup (Recovery).** The app asks you to shut down, hold the power button until "Loading startup options" appears, choose Collie, click Continue and sign in with your macOS account. Collie's native Recovery app then asks for the owner password, installs and enrolls startup software, and shows **Installation complete!** with **Restart**. It can also create an optional recovery account (hold Shift on the finished screen, or Utilities → Create Recovery Account…); skipping it can be done later with **Installation → Set Up Recovery Password…** in the main app. See [`Recovery/README.md`](Recovery/README.md).
6. **First boot of Collie.** Choose the Collie volume at startup (hold the power button when the Mac starts to pick macOS or Collie) and set the disk password. This repository does not cover what happens after that; see the [Mac packages](https://github.com/collielinux/collie-silicon-pkgs).

The helper is a root launchd daemon registered through `SMJobBless`; the app and helper check each other's code signature, and the helper authenticates every XPC client. The destructive steps are guarded by plans bound to a digest of the disk layout, so a plan made for one layout will not run on another.

## Update, remove and recover

**Update the installer app.** Replace the app in `/Applications` with the newer one. A catalog can set a minimum app version; an older app is told to update.

**Update Collie after installing.** This repository does not cover it.

**Reinstall.** If Collie is already installed, the app detects it and removes the previous installation as the first phase of a new install. Use that only with a current backup.

**Remove Collie.** Choose **Installation → Remove Collie…** while no install or download runs. The app shows the space that returns to macOS and requires you to type the phrase `delete collie installation and data`, plus a macOS administrator account and password. Removal deletes the Collie partitions and grows the macOS container back over them. It refuses a layout it does not recognize (unknown or partial installations, external boot, more than one APFS store, mismatched names or UUIDs) rather than guess. If the layout shows only unallocated space right after macOS, it offers **Free space only** to return it. Details and interruption rules: [`Development/Removal.md`](Development/Removal.md). That document says physical removal had not been executed when it was written.

If a removal record is unfinished, the app will not install or remove again until it is resolved. Never delete or edit that record to get around the block: compare its partition UUIDs with the real layout first. A failed resize can leave all Collie partitions removed and the space unallocated. Do not repeat the deletion. The helper keeps its records in `/var/db/org.collie.installer`.

**Recover a failed or interrupted install.**

- If the engine refuses the plan before the resize starts, the app says "The disk has not been changed", and it has not. Use **Check available space** to make a new plan.
- A resize that fails, stalls or is interrupted in "Preparing disk space" can leave the disk changed: the macOS container can be shrunk while its partition is not, and the app can then refuse to continue (`inconsistent macOS resize metrics`, or `AmbiguousMutationState: apfs_preparation_started has no completion checkpoint`). See [#196](https://github.com/omacom/omarchy-mac-installer/issues/196), [#199](https://github.com/omacom/omarchy-mac-installer/issues/199) and [#210](https://github.com/omacom/omarchy-mac-installer/issues/210). Don't force quit the app or kill `diskutil` while the step runs, even if it looks stuck. If it fails, don't retry yet: post `diskutil list internal` and `diskutil apfs list` in [#199](https://github.com/omacom/omarchy-mac-installer/issues/199); [#196](https://github.com/omacom/omarchy-mac-installer/issues/196) has a workaround that returned the space.
- If Apple's startup authorization step fails, use **Retry Recovery authorization**; the app first rechecks the plan, the installed files and the last completed step and cannot resize the disk or rewrite the system in the retry.
- To start over, quit the app and reopen it, or use **Start over**. A simulation-only **Reset simulation** exists in debug builds.

## Troubleshooting and bug reports

Common messages and what they mean:

- "This Mac isn't supported yet": the Mac's model is not in the release's catalog. See [Supported Macs](#supported-macs).
- "Couldn't load" in the Release channel menu: no catalog is published for that channel, or the network failed. Choose **Check Channels Again**. "No Mac release yet" means a signed empty catalog is published.
- "The encryption choice wasn't saved, so Collie will encrypt its disk at first boot": the installer could not write `collie/install.conf` to the EFI partition. Fixed for busy volumes in installer 2.3.12 ([#156](https://github.com/omacom/omarchy-mac-installer/pull/156)); see [EFI encryption handoff](docs/efi-encryption-handoff.md).
- "Not enough free space": the download needs more room than is available. Free space on macOS and run **Check available space**.
- "An earlier removal didn't finish" or "The installer couldn't clear an earlier installation's record": see [Update, remove and recover](#update-remove-and-recover). Keep the records for support.
- macOS asks about Login Items: the privileged helper appears under System Settings → General → Login Items.

Collecting information for a bug report:

1. Note the installer version (it is in the dmg file name), the channel, `sw_vers`, and the Mac's model and chip. In Terminal, `sysctl hw.model hw.targettype` prints the model and the `apple,jNNN` board that the catalog uses.
2. On an engine failure, choose **Copy error details** in the app. A copy is usually saved as `~/Library/Logs/Collie Installer/engine-failure-<time>.log`.
3. In Recovery, open **Utilities → Show Details** to see the log (`Recovery/README.md`).
4. Screenshot the error screen. Do not post your macOS password or recovery password anywhere, and check any file before you attach it.

Open an issue at [this repository](https://github.com/collielinux/collie-silicon-installer/issues) with those details.

## Contributing

There is no `CONTRIBUTING.md`; the conventions below come from `AGENTS.md` and `docs/validation.md`.

**Build and test from source.**

- Portable suite, on Linux or macOS with Bash 5+, Python 3.12+, Git and GNU `sha256sum`. It uses temporary fixtures and mocked publishing/SSH commands and installs nothing:

  ```bash
  bash test/all
  ```

  On macOS, use a Bash 5 installation explicitly if the system Bash is older.
- Swift package: macOS 15+ and Swift 6.2+ (Xcode 26.2 in CI):

  ```bash
  xcrun swift-format lint --strict --recursive Package.swift Sources Tests
  xcodebuildmcp swift-package test --package-path "$PWD" --configuration debug
  xcodebuildmcp swift-package test --package-path "$PWD" --configuration release
  ```

  [XcodeBuildMCP](docs/validation.md#macos-build-handoff) 2.7.0 is what CI and the validation notes use.
- Recovery app: on macOS run `Recovery/test-all.sh <output>`; build with `Recovery/build-recovery.sh` (real) or `Recovery/build-preview.sh` (preview, cannot enroll).
- Simulation: `Development/Run Simulation.command` launches the debug app with `--simulate`, which uses an in-memory environment and never touches the disk, the helper or real credentials. Release builds refuse `--simulate`. See [Simulation guide](Development/Simulation.md).
- Packaging needs an authenticated engine archive, see [Packaging/README.md](Packaging/README.md) and [the extraction prerequisites](docs/extraction.md#inherited-prerequisites-and-open-issues).

**CI.** [Installer checks](.github/workflows/checks.yml) runs on every pull request and on pushes to `main`: portable checks on Ubuntu 24.04 and macOS checks (strict Swift formatting, debug and release tests) on an Apple Silicon macOS runner. Details: [`docs/validation.md`](docs/validation.md#continuous-integration). The release pipeline is in [`docs/mac-release-pipeline.md`](docs/mac-release-pipeline.md).

**Conventions** (from `AGENTS.md`):

- Python: four-space indentation; validate with `py_compile` and the focused engine tests.
- Swift: format with Xcode's bundled `swift-format`, strict lint.
- Shell: two-space indentation, `#!/bin/bash`, Bash 5 `[[ ]]` and `(( ))`; quote the right-hand variable in `[[ == ]]` comparisons.
- Markdown: keep lines unwrapped except at structural boundaries.
- `./test/all` stays unprivileged and must never run live disk, helper registration, signing, publication or deployment operations.
- Preserve the engine lock, release trust configuration and host restrictions; changes to those need a separate review.
- Record validation against the exact commit with toolchain and host details. Linux results do not count for macOS requirements.
- Get the owner's explicit authorization before helper registration, privileged execution, disk or boot-policy changes, production signing or notarization, publication, deployment or physical-device work.

**Pin pull requests.** Publishing an app or engine release opens a pull request that moves the pins in `.github/mac-release-pipeline.json` (for example [#160](https://github.com/omacom/omarchy-mac-installer/pull/160)). Merge it after `mac-mirror.yml` has copied the release to the mirror. See [`docs/mac-release-pipeline.md`](docs/mac-release-pipeline.md).

The preserved release and cutover tools keep the original publisher's endpoints and signing identity and need review before operational use ([`docs/extraction.md`](docs/extraction.md)). Publishing, signing and physical installation need separate preparation and authorization.

Further reading:

- [Extraction provenance and boundaries](docs/extraction.md)
- [Validation and macOS handoff](docs/validation.md)
- [Catalog release](docs/catalog-release.md) and [release pipeline](docs/mac-release-pipeline.md)
- [Linux image producer](docs/image-builder.md): the Apple Silicon image producer is `image-builder/`, building from a signed candidate set with the authenticated candidate importer and inspecting each image before it is packaged. See also [how to build](image-builder/README.md) and [one image producer](docs/image-producer.md).

## Related repositories and where to ask

| Repository | Role |
| --- | --- |
| [collielinux/collie](https://github.com/collielinux/collie) | Collie itself, the desktop that gets installed |
| [collielinux/collie-silicon-pkgs](https://github.com/collielinux/collie-silicon-pkgs) | The Apple Silicon add-on packages |
| [collielinux/collie-pkgs](https://github.com/collielinux/collie-pkgs) | Recipes that build Collie's packages |
| [omacom/omarchy-mac-installer](https://github.com/omacom/omarchy-mac-installer) | The upstream this is forked from |

Report bugs in [this repository's issues](https://github.com/collielinux/collie-silicon-installer/issues), not to upstream.

## Source layout

| Directory | Responsibility |
| --- | --- |
| `Sources/`, `Tests/`, `Package.swift` | Swift macOS app, trust core, helper, simulation and tests |
| `Engine/` | Pinned Asahi source lock, Python overlay, build tooling and tests |
| `Packaging/` | App and macOS package assembly |
| [`Recovery/`](Recovery/README.md) | Collie Step 2 GUI, standalone macOS 13 target and app packaging |
| `Release/` | Release descriptor (channels, default channel) and public trust root; see [`Release/README.md`](Release/README.md) |
| `scripts/` | Catalog and release tools, with fixture tests; `supported-models.json` |
| `image-builder/` | Producer of the Apple Silicon Linux image |
| `test/` | Portable aggregate runner and extracted packaging tests |
| `evidence/` | Recorded journal fixture required by the Swift tests and preview |
| `docs/`, `Development/`, `Design/` | Design notes, runbooks, validation records, simulation guide and UI designs |

## Apple restore inputs

Firmware preparation needs HTTPS access to Apple's restore-image CDN (`updates.cdn-apple.com`) and, for AEA-encrypted inputs, Apple's public release-key service (`wkms-public.apple.com` or `fcs-keys-pub-prod.cdn-apple.com`). An offline Linux image bundle does not remove that Apple-input dependency. The helper requests only the admitted FCS key URL from the archive metadata; it sends no installation credentials. Range extraction checks the recipe, response extent, ciphertext authentication and resulting file hashes before publishing any firmware.

The helper is built from the [Swift source in this repository](Engine/RestoreImage/README.md), ported from Eryk Wieliczko's MIT implementation. Its recorded source hashes, toolchain, two-build comparison and binary digest are checked alongside the engine source lock. It ships in the app at `Contents/Helpers/omarchy-restore-image`, signed by the app's release signing (Developer ID, hardened runtime, secure timestamp, no entitlements), not inside the engine archive. The privileged helper passes an install's engine a root-only copy whose signature satisfies the app team's requirement, and the engine refuses to run an install without one. The helper requires macOS 14 or newer; the installer app already requires macOS 15 or newer.

## License

[MIT](LICENSE). The original MIT license, copyright notice and Git attribution are retained. External engine dependencies retain their own licenses; their exact revisions are recorded in `Engine/source-lock.json`. The restore-image helper is derived from an MIT implementation (see [Engine/RestoreImage/LICENSE](Engine/RestoreImage/LICENSE)).
