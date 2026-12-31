**Since {{PREV_VERSION}}**: {{COMMITS_COUNT}} commits · {{PRS_COUNT}} PRs · {{FILES_CHANGED}} files changed · {{CONTRIBUTORS_COUNT}} contributors · [Full changelog](https://github.com/carteakey/alvidaa/compare/{{PREV_VERSION}}...{{VERSION}})

> **Native Launcher users:** {{NATIVE_CALLOUT}} External Launcher users don't need the bundles below.

### Highlights

**Native Launcher & Updates**
- **{{HIGHLIGHT_1_TITLE}}** — {{HIGHLIGHT_1_BODY}} ({{PR_1}})
- **{{HIGHLIGHT_2_TITLE}}** — {{HIGHLIGHT_2_BODY}} ({{PR_2}} — {{AUTHOR_2}})

**External Launcher & Research**
- **{{HIGHLIGHT_3_TITLE}}** — {{HIGHLIGHT_3_BODY}} ({{PR_3}})

### Upgrade (Native Launcher)

```sh
{{PRIMARY_UPGRADE_COMMAND}}
```

<details>
<summary>Upgrade caveats, limits, testing disclosures & manual verification</summary>

- **Caveats & unsupported models:** {{UPGRADE_CAVEATS}}
- **What was tested:** {{TESTING_DISCLOSURE}}
- **Trust & safety:** Own TV only; verified boot stays intact and changes stay in writable storage.
- **Manual signature check:** Put all release files (`*-armv7.tar.gz`, `alvidaa-release.json`, `.sig`) in one folder and run:
  ```sh
  python3 backends/directfb-launcher/tv-runner/install-standalone.py verify-release <folder> --release {{VERSION}}
  ```

</details>

<details>
<summary>Prebuilt ARMv7 bundles (4 archives + signed manifest)</summary>

| Asset | Contents |
| --- | --- |
| `alvidaa-directfb-armv7.tar.gz` | Native Launcher and supervisor |
| `alvidaa-launchers-armv7.tar.gz` | Alternate launchers: `tvos-exec`, `deskbox-exec`, `fmtv-exec` |
| `launcher-starter-armv7.tar.gz` | Prebuilt sample launcher |
| `native-app-starter-armv7.tar.gz` | Prebuilt sample native app |
| `alvidaa-release.json` + `.sig` | Signed list of release version and SHA-256 checksums |

New to the Native Launcher? Find your model and firmware in the [Compatibility Explorer](https://carteakey.github.io/alvidaa/docs/compatibility.html), then follow the [setup guide](https://github.com/carteakey/alvidaa/blob/main/docs/launcher/NATIVE-LAUNCHER.md).

</details>

### New Model Reports ({{TOTAL_BUILDS}} builds · {{TOTAL_GUIDES}} guides)

| Model | Firmware | SoC | Result | Reporter |
| --- | --- | --- | --- | --- |
| {{MODEL_1}} | `{{FW_1}}` | {{SOC_1}} | {{RESULT_1}} | {{REPORTER_1}} |

### Other Changes

- {{SMALLER_FIXES_AND_DOCS_ROLLUP}}

**Contributors:** {{CONTRIBUTORS_INLINE_LIST}}
