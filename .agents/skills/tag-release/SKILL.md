---
name: tag-release
description: Tag new releases for alvidaa and draft concise, high-detail release notes with plain descriptive titles. Use whenever preparing a new release, tagging a version in git, compiling changelogs from git history and inventory.json, or rolling up merged PRs, community reports, and architectural milestones.
---

# Tagging a Release (`tag-release`)

This skill documents the complete, rigorous procedure for compiling release
notes, executing pre-flight integrity verification, and cutting an annotated git
tag for `alvidaa` using a concise, high-detail release format with plain
descriptive titles (no poetic or mythic codenames).

---

## Skill Architecture

```text
.agents/skills/tag-release/
├── SKILL.md                                 # This workflow guide
├── scripts/
│   ├── gather_metrics.py                    # Automated git diff/PR/author metrics & bucketing
│   └── verify_release.sh                    # Pre-flight repo health, AST & sanitizer verification
├── resources/
│   └── release-template.md                  # Boilerplate Markdown release notes template
├── examples/
│   └── v2.0-hearth-release.md               # Canonical reference release notes for v2.0
└── references/
    ├── hermes-format-spec.md                # Specification of the Hermes "Hearth" changelog format
    └── alvidaa-safety-invariants.md         # Ethical and technical safety boundaries (boot, secrets)
```

---

## 1. Pre-flight Verification Gate

A release tag is an immutable checkpoint. Never tag a dirty, broken, or unverified tree.

Execute the automated verification runner:

```sh
./.agents/skills/tag-release/scripts/verify_release.sh
```

This runs three strict verification stages:
1. **Working Tree Cleanliness**: Ensures no uncommitted or untracked changes exist (`git status --porcelain`).
2. **Repository Integrity Suite (`scripts/check.sh`)**:
   - Generated tables match `docs/research/inventory.json` and `docs/research/exploits.json`.
   - Every tracked Python file passes `ast.parse`.
   - Every tracked Shell script passes `bash -n`.
   - All relative Markdown links resolve to real files on disk.
   - All model guides are indexed in `docs/models/README.md`.
   - Capability status vocabulary is strictly enforced repo-wide (`working | trial | partial | gated | closed | open | armed | achieved | blocked | untested | n-a`).
3. **Secret & PII Sanitizer (`tools/sanitize/scan.py`)**:
   - Zero committed private keys, certificates, device serials, MAC addresses, or raw RFC 1918 LAN IPs.

> [!CRITICAL]
> If any check fails, do not proceed with tagging. Resolve the failures, commit the fix, and re-run `./scripts/check.sh`.

---

## 2. Extract Release Metrics & Categorize Commits

Run the metric collection script against the previous tag:

```sh
python3 .agents/skills/tag-release/scripts/gather_metrics.py --prev v1.0 --head HEAD
```

The script automatically computes:
- Exact commit count (`git rev-list --count <prev>..HEAD`).
- Merged pull requests and issue citations extracted from squash headers and merge commits.
- File diff statistics (`files changed`, `insertions`, `deletions`).
- Deduplicated list of git authors and contributors.
- Initial classification of commits into subsystem lanes (`Launcher & UI`, `Research & Root`, `Bridge & Protocol`, `Security & Sanitization`, `Tooling & CI`, `Bug Fixes`).

---

## 3. Draft Release Notes

Copy the template from [`resources/release-template.md`](./resources/release-template.md) and review the formatting rules in [`references/hermes-format-spec.md`](./references/hermes-format-spec.md).

### Naming & Tightness Rules

- **Plain descriptive title:** `alvidaa vX.Y — <2–3 headline features>` (e.g. `alvidaa v4.3 — On-TV Updates, Guided Setup & Ambilight`). Never use poetic, mythic, or "Hearth" codenames.
- **No narrative filler:** Skip opening prose paragraphs that repeat the highlights. Start with one compact metric line + a one-line upgrade callout if users need to act.
- **Say each fact once:** Do not repeat the same feature across intro, highlights, upgrade notes, and bundles.
- **Keep detail without vertical bloat:** Use compact Markdown tables for new model reports, and fold secondary caveats, testing disclosures, manual verification commands, and the standard ARMv7 bundle table into collapsible `<details>` blocks. Keep the primary upgrade command visible.

### Required Document Sections

1. **Metrics & Callout**:
   - Single-line diff summary (`Since <prev>: N commits · P PRs · F files changed · C contributors · Full changelog`).
   - One-line callout telling Native vs External Launcher users whether they need the bundles or a computer upgrade.
2. **Highlights**:
   - Grouped bullets (e.g. **Native Launcher & Updates**, **External Launcher & Discovery**) with bold headlines, concrete mechanical details, and PR/author citations.
3. **Upgrade**:
   - Visible 1–2 line upgrade command, followed by `<details>` blocks for caveats, testing disclosures, safety invariants ([`references/alvidaa-safety-invariants.md`](./references/alvidaa-safety-invariants.md)), manual signature verification, and prebuilt ARMv7 bundle contents.
4. **New Model Reports** *(when present)*:
   - Compact table (`Model | Firmware | SoC | Result | Reporter`) plus updated matrix totals.
5. **Other Changes & Contributors**:
   - Brief bullet rollup of smaller fixes/docs/community links, followed by a single-line contributor list.

---

## 4. Git Tagging & Publication

Once the release notes are drafted and verified:

```sh
# 1. Stage and commit any release documentation or tooling changes
git add .
git commit -m "release: vX.Y — <Short Feature Summary>"

# 2. Run final pre-flight verification
./scripts/check.sh

# 3. Create the annotated git tag
git tag -a vX.Y -m "alvidaa vX.Y — <Short Feature Summary>

<2-3 sentence plain summary of what shipped.>"

# 4. Verify tag creation
git tag -n99 -l vX.Y
git show vX.Y --stat
```

Pushing the tag runs the `directfb-bundle` workflow. It builds all four ARMv7
archives with `scripts/build-release.sh` and attaches them, with checksums, to a
**draft** release. Sign it, replace the generated notes with yours, then publish:

```sh
scripts/sign-release.sh v2.0   # the maintainer runs this and types the key password
gh release edit v2.0 --title "alvidaa v2.0 — <Release Title>" --notes-file <notes.md>
gh release edit v2.0 --draft=false --latest
```

Sign before publishing: `./alvidaa update` refuses unsigned releases after v4.2,
and the script won't change a published one. An agent must never ask for the key
password. See [release keys](../../../backends/directfb-launcher/release-keys/README.md).

If a release for the tag already exists, the workflow leaves it unchanged. To
test the build without a tag, run `gh workflow run directfb-bundle.yml`.

---

## 5. Safety Guardrails

- **Immutable Releases**: Never modify or force-push an existing release tag.
- **Verified Boot Invariant**: All modifications stay on volatile storage or `/var/local`. Verified boot must remain locked and green.
- **Teardown Paths**: Every feature must provide an uninstallation or rollback mechanism.
- **Zero Secrets**: Release announcements must never contain private keys, certificates, or unsanitized network identifiers.
