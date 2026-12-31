# Release signing keys

Public halves of the keys that sign alvidaa releases. `./alvidaa update` and the
on-TV update accept a release signed by either one. The installer copies these
files to the TV, and each update replaces them with the ones in its bundle.

- `main.pub` signs every release.
- `backup.pub` is for emergencies. Its private key is kept offline, and signs the
  release that replaces `main.pub` if the main key is lost or stolen.

Create keys with [`scripts/new-release-key.sh`](../../../scripts/new-release-key.sh)
and sign with [`scripts/sign-release.sh`](../../../scripts/sign-release.sh).
Private keys never go in the repository or on GitHub.
