# Contributing to alvidaa

## Report your TV

Submit a **docs and JSON pull request** for a model report. Include the exact
model, firmware, region, what you tried and what you observed. A failed test
is useful. Distinguish temporary trials from persistent installs.

1. Check the [tested models](docs/research/TESTED-MODELS.md) and
   [model index](docs/models/README.md) for an existing report. Extend the
   existing entry if the build is already covered.
2. For a new build, run `python3 scripts/report.py --help` from the repository
   root and use the scaffolder. Check the guide, evidence, recovery steps and
   model index before submitting.
3. Edit [inventory.json](docs/research/inventory.json) for capability changes.
   Use one status per capability and put observations in `capability_detail`.
   For method evidence, update [exploits.json](docs/research/exploits.json).
4. Regenerate and check the results. Include generated Markdown changes.

```sh
python3 scripts/gen-inventory.py
python3 scripts/gen-exploits.py
./scripts/check.sh
```

Read the [publication policy](docs/DISCLOSURE.md) and [security guidance](SECURITY.md).
Remove device identifiers, LAN addresses, keys, tokens and private logs.
Keep binaries, probes and installer scripts out of model reports.

## Product changes and documentation

Use [GitHub Issues](https://github.com/carteakey/alvidaa/issues) for bugs and
feature requests. See the [development map](docs/README.md#development)
to locate the relevant component. Keep product changes separate from model
reports. Include a teardown path for changes to TV state. Describe which
tests ran on hardware and which ran locally.

Run `./scripts/check.sh` and relevant component tests before submitting.
To preview documentation, install `markdown==3.9` in a Python virtual
environment and run `python3 scripts/gen-site.py --out site`. Open
`site/index.html` and check links from the homepage and sidebar.
