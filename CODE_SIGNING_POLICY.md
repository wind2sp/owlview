# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

## What is signed

- `Owlview.exe` and the installer `Owlview-win64-setup.exe`, built from this repository by the
  [build workflow](.github/workflows/build.yml) on GitHub-hosted runners.
- Third-party open-source files shipped with Owlview (Python, Qt and other libraries listed in
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)) are not signed by this project.

## Team roles

- Committers and reviewers: [wind2sp](https://github.com/wind2sp)
- Approvers: [wind2sp](https://github.com/wind2sp)

Changes from people outside the team come in as pull requests and are reviewed before they are merged.
Every release is approved by hand before it is signed. All team members use multi-factor authentication
for GitHub and SignPath.

## Privacy

This program will not transfer any information to other networked systems unless specifically requested
by the user or the person installing or operating it. The only automatic connection is the update check,
which downloads a small version file from GitHub and can be turned off in Menu › Settings.
See the [privacy policy](PRIVACY.md).
