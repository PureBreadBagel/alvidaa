# Documentation structure

Keep alvidaa in one repository. TV owners, app developers and researchers share
the same model evidence, release tooling and safety checks. Give each audience
a direct route from the homepage. Markdown remains the source for both GitHub
and the site built by `scripts/gen-site.py`.

## Decisions for phases 1–3

First correct claims that affect installation decisions. The 55A6NV procedure
has evidence for one configuration. A firmware prefix alone cannot establish
support. The 100U7SAU report covers the On-TV Bridge, Legacy Native Home
and a Native Launcher trial. The External Launcher remains untested.
Show trial limits wherever the matrix is rendered.

1. **Homepage and setup.** Keep the screenshot, generated build and guide
   counts, read-only check, two setup choices, safety guidance and reporting
   rules visible. Put commands and recovery instructions in the guides.
   Keep old heading anchors and the existing model guide URLs.
2. **Navigation.** Group pages by task in the sidebar. Use External Launcher
   (Lane 1), Native Launcher (Lane 4), Legacy Native Home (Lane 3) and On-TV
   Bridge (Lane 2). Reserve numbers for technical references. Give launcher
   guides a status, scope and recovery route where applicable. Avoid manual
   verification dates without a process to maintain them.
3. **Contributors.** Give model reporters and product contributors separate
   instructions in [CONTRIBUTING.md](../../CONTRIBUTING.md). Preserve credits
   in [CONTRIBUTORS.md](../../CONTRIBUTORS.md), including people whose work
   does not appear in firmware reports.

## Phase 4 · Compatibility Explorer

The [explorer](../compatibility.md) renders the inventory at site build time.
The model, firmware, region, chipset and VIDAA version are searchable.
Filters for External Launcher, Native Launcher, Legacy Native Home and root
combine independently. Expand a report to read its recorded evidence.
A grouped result applies to the report as a whole. Check the individual
observations before assuming that every TV in the group was tested.

Guide links require a model token and matching firmware directory. The
short firmware form can match the same build prefixed with `V0000.`.
For a verified naming exception, add an explicit `guide_aliases` list to
the inventory row. Never infer support from another model with the same
firmware. Homebrew needs independent evidence before it can be a filter.

## Later options

Keep paths stable. Launcher filenames are installed URLs. DirectFB and CI
depend on shared assets and safety rules in `tools/launcher-host/`. Leave
allowlisted research paths alone. Consider a separate Homebrew move only if
the benefit warrants updating commands, tests, build paths and inbound links.
Keep the repository review available until its open bugs are accounted for.
