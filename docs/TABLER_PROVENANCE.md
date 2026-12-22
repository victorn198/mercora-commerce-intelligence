# Which dashboard did Mercora adopt?

**Tabler 1.8.5** is the source, not a mood board. Its [official interactive dashboard](https://preview.tabler.io/), [CRM dashboard](https://preview.tabler.io/dashboard-crm.html), and [vertical layout](https://preview.tabler.io/layout-vertical.html) informed the implementation. These mutable demos illustrate the original; the durable source is [the release](https://github.com/tabler/tabler/releases/tag/%40tabler/core%401.8.5), published **2026-12-20**, and the pinned commit below. Mercora is an adaptation, not a pixel-identical copy. All business definitions, data, language, charts and controls remain Mercora's.

| Adopted pattern | What is actually in the build |
|---|---|
| `CrmStats.astro` | `app/tabler_ui.py:stat_card` projects the actual card/body/row, icon, subheader and metric grid into Dash primitives. The existing Mercora metric calculator supplies the value, localized comparison and historical period. Definitions do not require fabricated trends. |
| `PageHeader.astro` and the dashboard layouts | The hierarchy of pretitle → title → supporting text is implemented by `workspace_heading_copy` on every actual page; navigation and headings may use the same native class tokens directly. The accumulated archive replaces CRM widgets, logos and promotional content. |
| Official compiled styles | Local subset of real rules for responsive grid, cards, navigation, status, tables, controls and page headers. Declarations originate in the published package; selected upstream root tokens are localized to `.app-shell`, selectors are scoped within it and rules live in a CSS layer below the app's editorial styles. No Bootstrap reset or document-wide theme is imported. |

**Kept out:** ApexCharts, external chart data, images/fonts, package scripts, Astro runtime, account menus, sample sales, animations signalling live updates, and CDN requests. The source's sample colors, values and percentages are not evidence about Olist. Keep paired keyboard/touch controls, readable historical dates, non-color-only indicator descriptions and the current Plotly/DuckDB metric path. A responsive class is not evidence of passing accessibility or mobile tests; verify the rendered Mercora application.

## Why this source rather than the two runners-up?

1. **Tabler**: actual released HTML-compatible layout, a complete dashboard, and stable, separately distributable CSS. Fits the existing callbacks and offline-ready deploy without a new runtime. It is compact only after explicit selection; do not ship the whole upstream example or claim a speedup based on byte count.
2. **[Dash Mantine Components 3.1.0](https://github.com/snehilvj/dash-mantine-components/releases/tag/3.1.0)**: native to Dash and easy to extend; [MIT-licensed AppShell examples](https://github.com/snehilvj/dmc-docs/tree/0c9a410e16594e0c6e3c2a4f2a136e03f3667ff8/help_center/appshell) implement actual collapsible navigation. Good if a component-level redesign is needed, but adopting it adds a frontend/bundle dependency and replaces form markup; the shell demos alone provide less of a complete analytical editorial layout.
3. **[shadcn/ui dashboard-01](https://github.com/shadcn-ui/ui/tree/b37b8de86abf8da35698ac8a0249118959330ed6/apps/v4/registry/new-york-v4/blocks/dashboard-01)**: polished, [MIT-licensed](https://github.com/shadcn-ui/ui/blob/b37b8de86abf8da35698ac8a0249118959330ed6/LICENSE.md), genuine area chart, section cards, sidebar and table source; [official live example](https://ui.shadcn.com/blocks/dashboard#dashboard-01). The concrete modules import React, Recharts and a separate component registry. In this project that would duplicate the chart renderer and increase the integration work without changing business value.

## Immutable source and regeneration

Tag commit: `9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5`. Public npm archive `https://registry.npmjs.org/@tabler/core/-/core-1.8.5.tgz`; SHA-512 SRI: `sha512-tdAwYIlhDIFzUwJnTmLxNWZBKk1148Nh0WCrNxuBn2wvSTyahMZW0ugaMo4CBfH1Uxa7CBH1FNdrcmZDDww3yQ==`. The single source input `package/dist/css/tabler.css` is 901,818 bytes; SHA-256 `6e2c4566f147a156dc8be016951abac64294335e5403f4d9ec8179c3af3f8b8e`. The extractor refuses other bytes. To verify or regenerate outside production, use Node and PostCSS 8 (verified with 8.5.26):

```sh
node docs/tabler/extract.cjs /path/to/extracted/package/dist/css/tabler.css assets/tabler-components.css
```

The committed stylesheet is ready to serve; this is **not** an installation step. Its 149 ordered rule fragments and 85 token declarations occupy 34,940 bytes (5,729 gzip bytes in a local measurement). SHA-256: `818f7c7833a54c792f7aff3f7e714ef81915ffb8df6ecb78017492cd6fe09cb3`. These are file sizes, not measured page-load or user-experience gains.

**Isolated browser sanity check:** Chromium at 390px resolved the retained card to flex layout, its body to 16px padding, the grid row to flex, and the status dot to its non-transparent success color. The one-card fixture had no horizontal overflow. This check is not a substitute for the full application QA.

The inventory below separates the precise source revision from Mercora's own markup and data. Inclusion here means inspected; not every source file was copied or shipped.

| Official source at pinned commit | Bytes | SHA-256 |
|---|---:|---|
| [preview/pages/index.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/preview/pages/index.astro) | 472 | `147870fb365411a9eefe27b69f66ed9ce76d0943bd0b45c0550dfba40c4f85c9` |
| [preview/pages/layout-vertical.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/preview/pages/layout-vertical.astro) | 542 | `4cf7a8ee271bb171ee936daff217e67ae6b138c37cfd05548883a34d74957e6b` |
| [preview/pages/dashboard-crm.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/preview/pages/dashboard-crm.astro) | 1918 | `12bf5af9a5b358696f050e976481b0ded847e7b3e4b8a1763dbe0cb38529ca51` |
| [shared/components/HomepageContent.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/shared/components/HomepageContent.astro) | 4762 | `60499ee9602caeeeea15e84743cf5b83fa8dd530c34b1f6ef165e26dcad2fe46` |
| [shared/layouts/DefaultLayout.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/shared/layouts/DefaultLayout.astro) | 4751 | `ea3475a189730da366df598688f4aba4feb8bd4cc4ddc94f35b6d95dc330755c` |
| [shared/components/layout/PageHeader.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/shared/components/layout/PageHeader.astro) | 1550 | `122fbb4fff75f8a949d774c1533a2dacb58cd602cf4c707217bdc85ee144a19a` |
| [shared/components/cards/CrmStats.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/shared/components/cards/CrmStats.astro) | 1450 | `6dff18990d06f8a909e483d7e8ee0db77e8e34cd23adc098309d7d53afca9298` |
| [shared/components/cards/TopDeals.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/shared/components/cards/TopDeals.astro) | 2178 | `6fe667984948cc42cf50b0b3c923be8287855f2dfbb520fe9eeb97d87cbf23ab` |
| [shared/components/cards/charts/MrrOverview.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/shared/components/cards/charts/MrrOverview.astro) | 814 | `8bbb6419de1d8d84b6d49f9f7d613dd6b2e9f385dc0695b1ab551850accc7dc8` |
| [shared/ui/Subheader.astro](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/shared/ui/Subheader.astro) | 430 | `98824ab320839de4c25cf4816dc771ba4159aaf0fb57b337d17eb2b5886e199c` |
| [LICENSE](https://github.com/tabler/tabler/blob/9cb8ca2d53110fc0e75e2b70ebdc9a746333c0a5/LICENSE) | 1090 | `4f88a82d13be3c5c63a12c5631eae914aa4381b6dc17641bf1ab85f3f8f6c8a5` |

The upstream MIT license is distributed verbatim in `assets/vendor/tabler/TABLER-LICENSE.txt`. A [Bootstrap MIT notice](https://github.com/twbs/bootstrap/blob/v5.3.8/LICENSE) also accompanies the grid/form and card styles with Bootstrap lineage. Keep both in the deploy artifact, not just in the source tree.
