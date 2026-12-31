# alvidaa Release Notes Specification

alvidaa release notes optimize for **scannability without losing technical detail**. Every testing caveat, hardware limit, and attribution stays in the notes, while boilerplate and secondary details move into tables or collapsible `<details>` blocks.

---

## 1. Title Convention

Use plain, descriptive titles naming the 2–3 headline changes:

```text
alvidaa vX.Y — <Feature A>, <Feature B> & <Feature C>
```

Examples:
- `alvidaa v4.3 — On-TV Updates, Guided Setup & Ambilight`
- `alvidaa v4.1 — Pluggable Native Launchers & Themes`

Do **not** invent poetic, mythic, or "Hearth" codenames.

---

## 2. Structural Rules

1. **Compact Header (no narrative blockquote):**
   - Start with one metadata line: `**Since <prev>**: N commits · P PRs · F files changed · C contributors · [Full changelog](https://github.com/carteakey/alvidaa/compare/<prev>...<curr>)`.
   - Follow with a single-line callout explaining what Native vs External Launcher users need to do.
2. **Grouped Highlights:**
   - Group bullets into 2–3 clear buckets (e.g. `Native Launcher & Updates`, `External Launcher & Discovery`).
   - Bold headline + em-dash + concrete mechanical details (exact models, timings, behavior) + PR/author citation.
   - Say each fact once; avoid repeating the same feature in intro, highlights, upgrade notes, and bundle descriptions.
3. **Upgrade Section with Progressive Disclosure:**
   - Show the primary upgrade command directly.
   - Put secondary caveats (unsupported SoCs, recovery, testing disclosures, privacy notes, safety invariants, and manual signature verification) in `<details><summary>Upgrade caveats, limits, testing disclosures & manual verification</summary>`.
   - Put the recurring ARMv7 bundle asset table in `<details><summary>Prebuilt ARMv7 bundles ...</summary>`.
4. **Compact Model Reports Table:**
   - Whenever new tested models ship, render them as a Markdown table (`Model | Firmware | SoC | Result | Reporter`) with the updated total build/guide counts in the section heading.
5. **Other Changes & Contributors:**
   - Roll up minor fixes, CI changes, and docs tweaks into 1–2 concise bullets.
   - Credit all contributors on a single clean line with profile links.
