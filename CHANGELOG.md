# Changelog

## Unreleased

### Breaking Changes

* Remove OpenAI Agents `workflow_runner` execution path (Option C); workflow JSON discovery/authoring tools remain
* Upgrade runtime to FastMCP `4.0.0b2` / MCP Python SDK v2 (protocol `2026-07-28`)
* Default ITSI/Splunk TLS verification to **true** (`SPLUNK_VERIFY_SSL`); set `false` explicitly for lab/self-signed certs

### Features

* Dual-era client config cache: prefer `X-Session-ID`, fall back to `MCP-Session-Id`, then config fingerprint
* Default Streamable HTTP to sessionless (`MCP_STATELESS_HTTP` / `MCP_JSON_RESPONSE` true)
* Docs for sessionless vs session-scoped HTTP clients (`docs/guides/configuration/http-client-modes.md`)
* Add root `llms.txt` (MCP usage for LLM agents) and `AGENTS.md` (coding-agent repo guide)

### Bug Fixes

* `list_saved_searches` / saved-search ACL: enumerate `servicesNS/-/-` and read ownership from entity `access` so app-scoped alerts (e.g. `deslicer_ai_insights`) are discoverable
* Honor `SPLUNK_VERIFY_SSL` in `src/splunk_client.py` (default **true**; was hardcoded false)

### Dependencies

* Drop `openai` / `openai-agents`; pull security upgrades via lockfile (cryptography, soupsieve, nltk, etc.)
* Bump OpenTelemetry floors to 1.43+/0.64b+ and ruff to ≥0.15.20 (Phase 2 Dependabot sweep)
* Upgrade `pydantic-settings` and `python-multipart` for remaining lockfile CVEs
* Add 7-day dependency cooldowns (uv `exclude-newer`, Renovate `minimumReleaseAge`, Dependabot `cooldown`)
* Pin GitHub Actions workflow `uses:` refs to full commit SHAs (mutable-tag hygiene)
* Raise floors for uvicorn, ruff, mypy, pre-commit, and OpenTelemetry extras (Dependabot lock sweep)
* Pass explicit PyPI secrets to release reusable workflows (no `secrets: inherit`)
* Harden Cursor CLI install steps (download + shebang check instead of `curl | bash`)

## [0.7.5](https://github.com/deslicer/mcp-for-splunk/compare/v0.7.4...v0.7.5) (2026-12-21)


### Bug Fixes

* **dashboards:** harden Studio XML parsing ([a5a2458](https://github.com/deslicer/mcp-for-splunk/commit/a5a24581c3bd5c3da66fc878ce60b8e7de048963))
* **dashboards:** parse Studio wrappers and reject undersized panels ([053791f](https://github.com/deslicer/mcp-for-splunk/commit/053791f4399d81fca26fcbaf974475264eac1b90))
* **dashboards:** parse Studio wrappers and reject undersized panels ([1da1304](https://github.com/deslicer/mcp-for-splunk/commit/1da130457db23a0891f11ec27daa2c628ed07aea))

## [0.7.4](https://github.com/deslicer/mcp-for-splunk/compare/v0.7.3...v0.7.4) (2026-12-01)


### Dependencies

* migrate optional Sentry integration to sentry-sdk 3 ([#411](https://github.com/deslicer/mcp-for-splunk/issues/411)) ([e27a158](https://github.com/deslicer/mcp-for-splunk/commit/e27a158e234438f35162d5efe6bacb24fec15579))

## [0.7.3](https://github.com/deslicer/mcp-for-splunk/compare/v0.7.2...v0.7.3) (2026-12-01)


### Bug Fixes

* **deps:** align FastMCP distributions and synchronize lockfile ([fab0ae7](https://github.com/deslicer/mcp-for-splunk/commit/fab0ae79dd10dfb10785382eca63df95347826cb))
* **deps:** synchronize lockfile with dependency floor ([fd7b7a1](https://github.com/deslicer/mcp-for-splunk/commit/fd7b7a15d8126c9ad01f2a66ed0dfdd4108e08f9))
* **deps:** synchronize lockfile with dependency floor ([94df292](https://github.com/deslicer/mcp-for-splunk/commit/94df292603d1b8dce4af06eabe6cc70e189a066f))
* **deps:** synchronize lockfile with dependency floor ([0148791](https://github.com/deslicer/mcp-for-splunk/commit/01487910359913806cd2ebde9c8f914c021392a3))
* **deps:** synchronize Ruff lockfile with dependency floor ([657510a](https://github.com/deslicer/mcp-for-splunk/commit/657510a4f7b56f7ff971f88dc4ffebeb3a46268d))


### Dependencies

* **deps-dev:** update mcp-itsi-server requirement ([#407](https://github.com/deslicer/mcp-for-splunk/issues/407)) ([017dc43](https://github.com/deslicer/mcp-for-splunk/commit/017dc43e056dd1f5954fc0b19a77e80b9dd23e29))
* **deps-dev:** update opentelemetry-api requirement ([b46d78b](https://github.com/deslicer/mcp-for-splunk/commit/b46d78b9e4a793f74cd4e8c2c2c85f421b51aa70))
* **deps-dev:** update pytest-asyncio requirement ([6a009f3](https://github.com/deslicer/mcp-for-splunk/commit/6a009f3309acbf970e5e6a8fbed2232de92b96b4))
* **deps-dev:** update ruff requirement from &gt;=0.17.3 to &gt;=0.17.5 ([00b2375](https://github.com/deslicer/mcp-for-splunk/commit/00b2375446f6e8d8d00fc87a516005625c241757))
* **deps-dev:** update sentry-sdk requirement from &gt;=2.73.0 to &gt;=2.75.0 ([77e96fe](https://github.com/deslicer/mcp-for-splunk/commit/77e96fe798207c1915c2ff23a43c73917e45dde7))
* **deps:** bump fastmcp ([2e1dcae](https://github.com/deslicer/mcp-for-splunk/commit/2e1dcae9617f83cca702d6d66df830e3219a517d))

## [0.7.2](https://github.com/deslicer/mcp-for-splunk/compare/v0.7.1...v0.7.2) (2026-11-21)


### Bug Fixes

* patch security dependencies, protect setup credentials and repair tracing ([#393](https://github.com/deslicer/mcp-for-splunk/issues/393)) ([8f0a376](https://github.com/deslicer/mcp-for-splunk/commit/8f0a376932bf6a6835c7d8da03c0f581989e4257))

## [0.7.1](https://github.com/deslicer/mcp-for-splunk/compare/v0.7.0...v0.7.1) (2026-11-21)


### Bug Fixes

* expose selected Splunk instance identity in health checks ([#391](https://github.com/deslicer/mcp-for-splunk/issues/391)) ([59ec6e5](https://github.com/deslicer/mcp-for-splunk/commit/59ec6e56004a667fea8d3c4bfa0bd2e0b12c33c4))


### Dependencies

* **deps-dev:** update opentelemetry-instrumentation-httpx requirement from &gt;=0.66b1 to &gt;=0.66b2 ([#377](https://github.com/deslicer/mcp-for-splunk/issues/377)) ([b677fef](https://github.com/deslicer/mcp-for-splunk/commit/b677fefd56988488c7b19efbbd0224698278b344))
* **deps-dev:** update opentelemetry-sdk requirement from &gt;=1.45.1 to &gt;=1.45.2 ([#380](https://github.com/deslicer/mcp-for-splunk/issues/380)) ([aff8a3a](https://github.com/deslicer/mcp-for-splunk/commit/aff8a3a843abbfd882417428a690cfb43f9f6dce))
* **deps-dev:** update pytest requirement from &gt;=9.1.1 to &gt;=9.2.0 ([#376](https://github.com/deslicer/mcp-for-splunk/issues/376)) ([e5ef711](https://github.com/deslicer/mcp-for-splunk/commit/e5ef7110b348d21872a4c99470d58c652c5fecf3))
* **deps-dev:** update ruff requirement from &gt;=0.17.2 to &gt;=0.17.3 ([#379](https://github.com/deslicer/mcp-for-splunk/issues/379)) ([05c2d69](https://github.com/deslicer/mcp-for-splunk/commit/05c2d69685e16cfef4fbb1258fef50a1132af7d2))
* **deps:** bump fastmcp from 4.1.4 to 4.1.5 in the production-dependencies group ([#374](https://github.com/deslicer/mcp-for-splunk/issues/374)) ([041cdc2](https://github.com/deslicer/mcp-for-splunk/commit/041cdc2beae696d62e5532a9c989d6347a8aa012))

## [0.7.0](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.13...v0.7.0) (2026-11-05)


### ⚠ BREAKING CHANGES

* **packaging:** install the server under its own namespace
* **security:** require Python 3.11 to clear scanning alerts

### Bug Fixes

* **ci:** diff scheduled gitleaks scans against the first parent ([#369](https://github.com/deslicer/mcp-for-splunk/issues/369)) ([d755d6f](https://github.com/deslicer/mcp-for-splunk/commit/d755d6f5a92ffcc90e60a4f475c9bf9bea647909))
* **deps:** bump fastmcp 4.1.4 and clear OSV findings ([#353](https://github.com/deslicer/mcp-for-splunk/issues/353)) ([9c4ebc9](https://github.com/deslicer/mcp-for-splunk/commit/9c4ebc9c58f99d4cb1c70c89681de113e9a848f7))
* **deps:** regenerate lock for dev dependency floors ([#370](https://github.com/deslicer/mcp-for-splunk/issues/370)) ([be4ac5f](https://github.com/deslicer/mcp-for-splunk/commit/be4ac5fea39d34488f9927b31c5108ae9678bdc2))
* **docs:** accept title-case and data model names in get_cim_reference ([#349](https://github.com/deslicer/mcp-for-splunk/issues/349)) ([33944c3](https://github.com/deslicer/mcp-for-splunk/commit/33944c35a1e25ddfc4bd38c7f557fb5c795375c0))
* make lazy exports and startup retry intent explicit ([b42bba9](https://github.com/deslicer/mcp-for-splunk/commit/b42bba96a556055a1f66297ae685165368d2c01c))
* **packaging:** install the server under its own namespace ([e3652d1](https://github.com/deslicer/mcp-for-splunk/commit/e3652d17d31d0ec753e1050d64f6d233072bb6c3))
* preserve source version fallback and avoid probe port races ([0557f18](https://github.com/deslicer/mcp-for-splunk/commit/0557f1867c2530d2f85c6d79a84c2848993ae200))
* restore trace correlation and sanitize exported exceptions ([#358](https://github.com/deslicer/mcp-for-splunk/issues/358)) ([73fa3bb](https://github.com/deslicer/mcp-for-splunk/commit/73fa3bb8ff1f926b298be55c3f6d4071e24689a0))
* **search:** bound Splunk I/O and keep MCP health responsive ([#351](https://github.com/deslicer/mcp-for-splunk/issues/351)) ([55ce4da](https://github.com/deslicer/mcp-for-splunk/commit/55ce4dafbe13cee3e46dc17a20e235425ab64a57))
* **security:** require Python 3.11 to clear scanning alerts ([6d5ca26](https://github.com/deslicer/mcp-for-splunk/commit/6d5ca26415189cfdce6d4a299dd9d329c75777c0))


### Documentation

* describe the open-source Splunk MCP server for search ([33ca835](https://github.com/deslicer/mcp-for-splunk/commit/33ca835327e25e5e7684ac515618959c4caa22ab))
* open-source Splunk MCP server README and metadata ([628fc22](https://github.com/deslicer/mcp-for-splunk/commit/628fc2226b54484c11414d327c8301b2ed6083f7))

## [0.6.13](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.12...v0.6.13) (2026-10-24)


### Bug Fixes

* **ci:** enforce committed dependency locks and test OpenTelemetry ([#335](https://github.com/deslicer/mcp-for-splunk/issues/335)) ([2a71014](https://github.com/deslicer/mcp-for-splunk/commit/2a71014aa38c068490deca278c16dd445b5d3c70))
* clearer degraded mode for IPv6-unreachable Splunk ([#315](https://github.com/deslicer/mcp-for-splunk/issues/315)) ([744aed7](https://github.com/deslicer/mcp-for-splunk/commit/744aed7283df964932bc975875dc07774102643f))
* **search:** preserve failure causes and job execution state ([#336](https://github.com/deslicer/mcp-for-splunk/issues/336)) ([d582862](https://github.com/deslicer/mcp-for-splunk/commit/d582862b498afb489ef0ac01fe4c72f023dd7237))
* **security:** clear Trivy alerts for certifi, virtualenv, and mcp ([167b80f](https://github.com/deslicer/mcp-for-splunk/commit/167b80fbd767a1cbc2ebbe2a4dd7ad78e1480d57))
* **security:** clear Trivy alerts for certifi, virtualenv, and mcp ([42de015](https://github.com/deslicer/mcp-for-splunk/commit/42de015b24ffe63a060e0c20744975913fc3cd92))


### Dependencies

* **deps-dev:** update black requirement from &gt;=26.5.1 to &gt;=26.10.0 ([#320](https://github.com/deslicer/mcp-for-splunk/issues/320)) ([1608bf2](https://github.com/deslicer/mcp-for-splunk/commit/1608bf28c1ce4f0d42037841a30a22524fe6f742))
* **deps-dev:** update mypy requirement from &gt;=2.3.1 to &gt;=2.4.0 ([#323](https://github.com/deslicer/mcp-for-splunk/issues/323)) ([91c8969](https://github.com/deslicer/mcp-for-splunk/commit/91c8969eee2c216c34ce3394c40c39525279ed9e))
* **deps-dev:** update opentelemetry-instrumentation-httpx requirement from &gt;=0.65b0 to &gt;=0.66b0 ([#321](https://github.com/deslicer/mcp-for-splunk/issues/321)) ([9a3ed7c](https://github.com/deslicer/mcp-for-splunk/commit/9a3ed7c6d8e75d28eea6cb56fdfbd9b2df7eff5f))
* **deps-dev:** update opentelemetry-instrumentation-logging requirement from &gt;=0.65b0 to &gt;=0.66b0 ([#319](https://github.com/deslicer/mcp-for-splunk/issues/319)) ([bc87755](https://github.com/deslicer/mcp-for-splunk/commit/bc877552d23eaf91b879633f16cf6619e319eeba))
* **deps-dev:** update opentelemetry-instrumentation-starlette requirement from &gt;=0.65b0 to &gt;=0.66b0 ([#317](https://github.com/deslicer/mcp-for-splunk/issues/317)) ([7710a7f](https://github.com/deslicer/mcp-for-splunk/commit/7710a7f2ea6a8f1c6a1c350e2fef95b9d2fb9d7d))
* **deps-dev:** update opentelemetry-sdk requirement from &gt;=1.44.0 to &gt;=1.45.0 ([#322](https://github.com/deslicer/mcp-for-splunk/issues/322)) ([d94e1b3](https://github.com/deslicer/mcp-for-splunk/commit/d94e1b3e763b20175caf98ec1f8795b3895e0340))
* **deps-dev:** update sentry-sdk requirement from &gt;=2.69.2 to &gt;=2.71.0 ([#325](https://github.com/deslicer/mcp-for-splunk/issues/325)) ([f22fd9f](https://github.com/deslicer/mcp-for-splunk/commit/f22fd9f999ae6a89408516ea0d7120cc25fb5534))
* **deps:** bump fastmcp from 4.0.5 to 4.1.0 in the production-dependencies group across 1 directory ([#316](https://github.com/deslicer/mcp-for-splunk/issues/316)) ([b50ccae](https://github.com/deslicer/mcp-for-splunk/commit/b50ccae66e3d56be2ab416a2534b96e27f74f9e8))
* **deps:** update python-dotenv requirement from &gt;=1.2.3 to &gt;=1.2.4 ([#318](https://github.com/deslicer/mcp-for-splunk/issues/318)) ([66d07be](https://github.com/deslicer/mcp-for-splunk/commit/66d07be543deb7ece7e62b4c2912e91a47268dab))
* **deps:** update uvicorn requirement from &gt;=0.53.0 to &gt;=0.54.0 ([#324](https://github.com/deslicer/mcp-for-splunk/issues/324)) ([f204f6e](https://github.com/deslicer/mcp-for-splunk/commit/f204f6ed99a4bf6268ff2390ea8b284da32cb362))

## [0.6.12](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.11...v0.6.12) (2026-09-18)


### Features

* return search job_id before Splunk finishes ([#292](https://github.com/deslicer/mcp-for-splunk/issues/292)) ([d4865e5](https://github.com/deslicer/mcp-for-splunk/commit/d4865e5eaf2513e7fcf8765125b2c56e69696d3b))


### Bug Fixes

* **cli:** recognize token auth and align local test port default ([#295](https://github.com/deslicer/mcp-for-splunk/issues/295)) ([23f1acc](https://github.com/deslicer/mcp-for-splunk/commit/23f1accc4015cc729ab7c0bc79176f77080f7d01))
* **security:** document intentional ITSI TLS exception ([#297](https://github.com/deslicer/mcp-for-splunk/issues/297)) ([2fdbeb2](https://github.com/deslicer/mcp-for-splunk/commit/2fdbeb2edac2cd060f55aa93e2faa331bfdd52e5))
* **security:** remediate open code scanning alerts ([#296](https://github.com/deslicer/mcp-for-splunk/issues/296)) ([e5c5ea4](https://github.com/deslicer/mcp-for-splunk/commit/e5c5ea4ac498ca781d78da630571390ed8f3b2f6))
* **tests:** remove insecure unused TLS fixtures ([#298](https://github.com/deslicer/mcp-for-splunk/issues/298)) ([f46d71a](https://github.com/deslicer/mcp-for-splunk/commit/f46d71a67a323a1b2b7f394f6515fa2298e461f8))


### Dependencies

* **deps-dev:** update ruff requirement from &gt;=0.16.4 to &gt;=0.16.5 ([#287](https://github.com/deslicer/mcp-for-splunk/issues/287)) ([935e758](https://github.com/deslicer/mcp-for-splunk/commit/935e75822d2bf2840c3de222db3edec5ca1f61b7))
* **deps-dev:** update ruff requirement from &gt;=0.16.5 to &gt;=0.16.6 ([#294](https://github.com/deslicer/mcp-for-splunk/issues/294)) ([d8f7124](https://github.com/deslicer/mcp-for-splunk/commit/d8f7124675da1b6964a488860c18d9e8c5bab96f))
* **deps:** bump fastmcp from 4.0.0b4 to 4.0.3 in the production-dependencies group ([#293](https://github.com/deslicer/mcp-for-splunk/issues/293)) ([11a7e97](https://github.com/deslicer/mcp-for-splunk/commit/11a7e97701b84046e76d7cd2224554ff2cd3f34a))

## [0.6.11](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.10...v0.6.11) (2026-09-08)


### Features

* page list/search results, add `get_search_job_results`, and keep search jobs for later pages ([#290](https://github.com/deslicer/mcp-for-splunk/issues/290)) ([ff4c9ec](https://github.com/deslicer/mcp-for-splunk/commit/ff4c9ec37d88ee624fe76623313b1228976215fa))


### Bug Fixes

* build Splunk Web job and dashboard URLs from the UI base instead of management ports ([#290](https://github.com/deslicer/mcp-for-splunk/issues/290)) ([ff4c9ec](https://github.com/deslicer/mcp-for-splunk/commit/ff4c9ec37d88ee624fe76623313b1228976215fa))


### Dependencies

* **deps-dev:** update mypy requirement from &gt;=2.3.0 to &gt;=2.3.1 ([#279](https://github.com/deslicer/mcp-for-splunk/issues/279)) ([ccac7f4](https://github.com/deslicer/mcp-for-splunk/commit/ccac7f4824ef4badf61ce0f1226c88385b4fcfdc))
* **deps-dev:** update ruff requirement from &gt;=0.16.2 to &gt;=0.16.4 ([#282](https://github.com/deslicer/mcp-for-splunk/issues/282)) ([9c8363b](https://github.com/deslicer/mcp-for-splunk/commit/9c8363bd9b107966936d8829454325929573508d))
* **deps:** bump fastmcp from 4.0.0b2 to 4.0.0b4 ([#278](https://github.com/deslicer/mcp-for-splunk/issues/278)) ([c55c4cc](https://github.com/deslicer/mcp-for-splunk/commit/c55c4cc352fe3e526dfeb5e737d67ff51aca79d0))
* **deps:** update python-dotenv requirement from &gt;=1.2.2 to &gt;=1.2.3 ([#277](https://github.com/deslicer/mcp-for-splunk/issues/277)) ([c285379](https://github.com/deslicer/mcp-for-splunk/commit/c285379df3733db7a86243d5672487817340ee46))
* **deps:** update uvicorn requirement from &gt;=0.52.1 to &gt;=0.52.4 ([#283](https://github.com/deslicer/mcp-for-splunk/issues/283)) ([1f1f237](https://github.com/deslicer/mcp-for-splunk/commit/1f1f237e49744b7fc515ddaca81282710d8b8895))

## [0.6.10](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.9...v0.6.10) (2026-08-21)


### Bug Fixes

* resolve Splunk Help docs to live versioned admin-manual URLs ([#267](https://github.com/deslicer/mcp-for-splunk/issues/267)) ([ceee756](https://github.com/deslicer/mcp-for-splunk/commit/ceee7560eba61bb933225085b0fb2cfa9c1b9f8d))

## [0.6.9](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.8...v0.6.9) (2026-08-13)


### Features

* advertise HTTP session mode for client discovery ([#257](https://github.com/deslicer/mcp-for-splunk/issues/257)) ([c19defa](https://github.com/deslicer/mcp-for-splunk/commit/c19defa0a7e8d2b54b70b698f6a316f1129b2eda))
* FastMCP 4 Option C upgrade (phase 0+1) ([#235](https://github.com/deslicer/mcp-for-splunk/issues/235)) ([a9385f0](https://github.com/deslicer/mcp-for-splunk/commit/a9385f0ef4f1fb636ac1917876f8c237c76c9380))


### Bug Fixes

* **auth:** ignore DAI local-db bearer when MCP auth disabled ([#218](https://github.com/deslicer/mcp-for-splunk/issues/218)) ([81c8180](https://github.com/deslicer/mcp-for-splunk/commit/81c8180a5a7854807592a76c6c563ae8e51e212a))
* clear remaining [#233](https://github.com/deslicer/mcp-for-splunk/issues/233) secrets/curl/TLS hygiene ([#255](https://github.com/deslicer/mcp-for-splunk/issues/255)) ([147d6bf](https://github.com/deslicer/mcp-for-splunk/commit/147d6bf3e02d7a0bce8a1aa742b42e8296359b8e))
* default ITSI Splunk TLS verification to true ([#240](https://github.com/deslicer/mcp-for-splunk/issues/240)) ([8882bba](https://github.com/deslicer/mcp-for-splunk/commit/8882bba9eb7a8e53302ac12589e1187873c33c3f))
* read entity ACL from .access record — content['eai:acl'] is always empty on live services ([#229](https://github.com/deslicer/mcp-for-splunk/issues/229)) ([7b02a8c](https://github.com/deslicer/mcp-for-splunk/commit/7b02a8c4337fe453c67d4afca3489008d1ab25d0))


### Dependencies

* **deps-dev:** update opentelemetry-instrumentation-httpx requirement ([#207](https://github.com/deslicer/mcp-for-splunk/issues/207)) ([52be36f](https://github.com/deslicer/mcp-for-splunk/commit/52be36f6110609d5a3872e86d3aae97c542c53dc))
* **deps-dev:** update opentelemetry-sdk requirement ([#208](https://github.com/deslicer/mcp-for-splunk/issues/208)) ([6462ac8](https://github.com/deslicer/mcp-for-splunk/commit/6462ac843213c5449f3410af147d5c2fb947278a))
* **deps-dev:** update ruff requirement from &gt;=0.15.18 to &gt;=0.15.19 ([#210](https://github.com/deslicer/mcp-for-splunk/issues/210)) ([28bb1ae](https://github.com/deslicer/mcp-for-splunk/commit/28bb1ae736679a1401ecd6acbaa8143452d2d15b))
* **deps:** update griffe requirement from &gt;=1.15.0 to &gt;=2.1.0 ([#213](https://github.com/deslicer/mcp-for-splunk/issues/213)) ([2890f23](https://github.com/deslicer/mcp-for-splunk/commit/2890f2375c2fd4c72e6e850192dbd098886da4a6))
* **deps:** update openai-agents requirement from &gt;=0.17.6 to &gt;=0.17.7 ([#216](https://github.com/deslicer/mcp-for-splunk/issues/216)) ([9618249](https://github.com/deslicer/mcp-for-splunk/commit/96182496ecd6bbb2470597c508da35321072f7c3))


### Documentation

* add AGENTS.md and llms.txt for AI agents ([#241](https://github.com/deslicer/mcp-for-splunk/issues/241)) ([cda892b](https://github.com/deslicer/mcp-for-splunk/commit/cda892bdc40132a6a4f664f29adc2f0ad68f85e3))

## [0.6.8](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.7...v0.6.8) (2026-06-24)


### Features

* **observability:** optional OpenTelemetry tracing support ([#204](https://github.com/deslicer/mcp-for-splunk/issues/204)) ([a07ae44](https://github.com/deslicer/mcp-for-splunk/commit/a07ae447724fe687d2c4b86d59bf1123d9f46bc7))


### Bug Fixes

* add exponential backoff retry for Splunk connections ([8bd0701](https://github.com/deslicer/mcp-for-splunk/commit/8bd07019b5e5794337002b856a549f5d7beceb73)), closes [#189](https://github.com/deslicer/mcp-for-splunk/issues/189)
* add exponential backoff retry for Splunk connections ([#189](https://github.com/deslicer/mcp-for-splunk/issues/189)) ([c47226f](https://github.com/deslicer/mcp-for-splunk/commit/c47226f765b1c590ef9f5114d56ba18c53f6d70c))
* handle MCP client disconnects without Sentry noise ([bbde7af](https://github.com/deslicer/mcp-for-splunk/commit/bbde7af78b486a5ce4783482a8fee4a9f10d263f)), closes [#188](https://github.com/deslicer/mcp-for-splunk/issues/188)
* handle MCP client disconnects without Sentry noise ([#188](https://github.com/deslicer/mcp-for-splunk/issues/188)) ([544684f](https://github.com/deslicer/mcp-for-splunk/commit/544684fcb60bfeb3a009889549ee59ecebe9775d))
* load .env before MCP client config extraction ([#169](https://github.com/deslicer/mcp-for-splunk/issues/169)) ([c1d60e4](https://github.com/deslicer/mcp-for-splunk/commit/c1d60e4711ce67dd11f833a8c801ae8c25cb1383))
* load .env before reading MCP client config at startup ([ad678a4](https://github.com/deslicer/mcp-for-splunk/commit/ad678a455afbec37e20a09580b8d7de44fda582f)), closes [#169](https://github.com/deslicer/mcp-for-splunk/issues/169)


### Dependencies

* **deps-dev:** update pytest requirement from &gt;=9.0.3 to &gt;=9.1.1 ([#197](https://github.com/deslicer/mcp-for-splunk/issues/197)) ([7a72890](https://github.com/deslicer/mcp-for-splunk/commit/7a72890412f7108bc51be0959dd18925300c21f5))
* **deps-dev:** update ruff requirement from &gt;=0.15.15 to &gt;=0.15.18 ([#199](https://github.com/deslicer/mcp-for-splunk/issues/199)) ([484ed6e](https://github.com/deslicer/mcp-for-splunk/commit/484ed6e7514c7cabab52e342845c56be26fd4cd0))
* **deps-dev:** update sentry-sdk requirement from &gt;=2.61.1 to &gt;=2.63.0 ([#195](https://github.com/deslicer/mcp-for-splunk/issues/195)) ([f9ce2d6](https://github.com/deslicer/mcp-for-splunk/commit/f9ce2d6db4310e81728204133bfb341aa270cee9))
* **deps:** update mcp requirement from &gt;=1.27.2 to &gt;=1.28.0 ([#201](https://github.com/deslicer/mcp-for-splunk/issues/201)) ([bc72c84](https://github.com/deslicer/mcp-for-splunk/commit/bc72c841c0cfec437289da3d278caa9741a264e8))
* **deps:** update openai requirement from &gt;=2.41.1 to &gt;=2.43.0 ([#198](https://github.com/deslicer/mcp-for-splunk/issues/198)) ([aceac3d](https://github.com/deslicer/mcp-for-splunk/commit/aceac3d57a8572b9ef23805b0869f6acf36df0c1))
* fix blocked Dependabot PRs ([#196](https://github.com/deslicer/mcp-for-splunk/issues/196) openai-agents/griffe, [#200](https://github.com/deslicer/mcp-for-splunk/issues/200) semgrep) ([#205](https://github.com/deslicer/mcp-for-splunk/issues/205)) ([6ce700b](https://github.com/deslicer/mcp-for-splunk/commit/6ce700bb910a40a148bc9d6523e7874d4da1f0c8))

## [0.6.7](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.6...v0.6.7) (2026-06-14)


### Features

* decode UTF-8 Splunk credentials from Base64 MCP headers ([#181](https://github.com/deslicer/mcp-for-splunk/issues/181)) ([6db0b03](https://github.com/deslicer/mcp-for-splunk/commit/6db0b03c4502fac90c1a5ee1a3c27cbf1d81ae15))


### Bug Fixes

* **docker:** copy cheatsheet before uv sync ([#179](https://github.com/deslicer/mcp-for-splunk/issues/179)) ([65adce5](https://github.com/deslicer/mcp-for-splunk/commit/65adce52f1cbe84726d5a7a17894071ebfdf2c2a))
* forward Splunk load balancer cookies ([#182](https://github.com/deslicer/mcp-for-splunk/issues/182)) ([3ac6614](https://github.com/deslicer/mcp-for-splunk/commit/3ac66148e0823eec3b96834021eb4292d81c066a))

## [0.6.6](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.5...v0.6.6) (2026-06-12)


### Bug Fixes

* resolve Splunk client config from headers in availability check ([#178](https://github.com/deslicer/mcp-for-splunk/issues/178)) ([5abe7c8](https://github.com/deslicer/mcp-for-splunk/commit/5abe7c8e7985ac606a1e8ab88f51679d80296ce3))


### Dependencies

* **deps-dev:** update black requirement from &gt;=23.0.0 to &gt;=26.5.1 ([#160](https://github.com/deslicer/mcp-for-splunk/issues/160)) ([d199f5c](https://github.com/deslicer/mcp-for-splunk/commit/d199f5c4c3eaf8dffc47bd22fb197a4567be01d6))
* **deps-dev:** update mcp-itsi-server requirement from &gt;=0.1.0 to &gt;=0.1.2 ([#167](https://github.com/deslicer/mcp-for-splunk/issues/167)) ([cd5445f](https://github.com/deslicer/mcp-for-splunk/commit/cd5445f0499ba60a849781804fcb08b86a35057b))
* **deps-dev:** update pytest-asyncio requirement from &gt;=1.3.0 to &gt;=1.4.0 ([#162](https://github.com/deslicer/mcp-for-splunk/issues/162)) ([11b5488](https://github.com/deslicer/mcp-for-splunk/commit/11b548883493292802d0e1e806f8b6fe47db9ab9))
* **deps:** update beautifulsoup4 requirement from &gt;=4.12.0 to &gt;=4.15.0 ([#171](https://github.com/deslicer/mcp-for-splunk/issues/171)) ([d575ce0](https://github.com/deslicer/mcp-for-splunk/commit/d575ce0bff06fb9c87b1f8feaf64f79b39f89920))
* **deps:** update fastmcp requirement from &lt;4,&gt;=3.2.4 to &gt;=3.4.2,&lt;4 ([#173](https://github.com/deslicer/mcp-for-splunk/issues/173)) ([3598f0e](https://github.com/deslicer/mcp-for-splunk/commit/3598f0e0f1e363dcf9f00cbfbfa2f062209d452f))
* **deps:** update mcp requirement from &gt;=1.27.0 to &gt;=1.27.2 ([#168](https://github.com/deslicer/mcp-for-splunk/issues/168)) ([0d47bb9](https://github.com/deslicer/mcp-for-splunk/commit/0d47bb9ae5108eab8f51e1bd7a767f39918eeed6))
* **deps:** update openai requirement from &gt;=1.0.0 to &gt;=2.41.1 ([#174](https://github.com/deslicer/mcp-for-splunk/issues/174)) ([bec05ad](https://github.com/deslicer/mcp-for-splunk/commit/bec05ad14364aa3817b81e7ace3f9367b1871179))
* **deps:** update uvicorn requirement from &gt;=0.48.0 to &gt;=0.49.0 ([#170](https://github.com/deslicer/mcp-for-splunk/issues/170)) ([bba519a](https://github.com/deslicer/mcp-for-splunk/commit/bba519a698fb8c7178df1ecc1ea9de4e046286a2))

## [0.6.5](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.4...v0.6.5) (2026-06-02)


### Features

* **itsi:** schema-aware tooling + write-path validation ([#156](https://github.com/deslicer/mcp-for-splunk/issues/156)) ([e5ad9bc](https://github.com/deslicer/mcp-for-splunk/commit/e5ad9bc28ee0a622b1edee9949d3fb638db534e8))

## [0.6.5](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.4...v0.6.5) (2026-06-02)


### Features

* **itsi:** schema-aware tooling + write-path validation ([#156](https://github.com/deslicer/mcp-for-splunk/issues/156)) ([e5ad9bc](https://github.com/deslicer/mcp-for-splunk/commit/e5ad9bc28ee0a622b1edee9949d3fb638db534e8))

## [0.6.4](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.3...v0.6.4) (2026-06-01)


### Dependencies

* **deps-dev:** update bandit requirement from &gt;=1.7.0 to &gt;=1.9.4 ([#144](https://github.com/deslicer/mcp-for-splunk/issues/144)) ([21ab6d6](https://github.com/deslicer/mcp-for-splunk/commit/21ab6d66a7f750e38ebd5d49627a10b6dac20c77))
* **deps-dev:** update mypy requirement from &gt;=1.0.0 to &gt;=2.1.0 ([#139](https://github.com/deslicer/mcp-for-splunk/issues/139)) ([15e87c7](https://github.com/deslicer/mcp-for-splunk/commit/15e87c7f5325013776ab28dd1bb02524e7812bbb))
* **deps-dev:** update pytest-cov requirement from &gt;=4.0.0 to &gt;=7.1.0 ([#138](https://github.com/deslicer/mcp-for-splunk/issues/138)) ([7b6a4f5](https://github.com/deslicer/mcp-for-splunk/commit/7b6a4f5bd148fe90a66ca1dfbc98a01461086a46))
* **deps-dev:** update ruff requirement from &gt;=0.1.0 to &gt;=0.15.15 ([#142](https://github.com/deslicer/mcp-for-splunk/issues/142)) ([50e1503](https://github.com/deslicer/mcp-for-splunk/commit/50e15039a96de1451faaba949714c5679b4ef524))
* **deps-dev:** update safety requirement from &gt;=2.3.0 to &gt;=3.8.1 ([#146](https://github.com/deslicer/mcp-for-splunk/issues/146)) ([6fb646e](https://github.com/deslicer/mcp-for-splunk/commit/6fb646ed75a27c9e4f68e0d2a651ee185788e6d3))
* **deps-dev:** update sentry-sdk requirement from &gt;=2.0.0 to &gt;=2.61.1 ([#145](https://github.com/deslicer/mcp-for-splunk/issues/145)) ([7482c20](https://github.com/deslicer/mcp-for-splunk/commit/7482c20f84ae426e59165aec01366f13d1287397))
* **deps:** update openinference-instrumentation-mcp requirement ([#140](https://github.com/deslicer/mcp-for-splunk/issues/140)) ([1cbc4e8](https://github.com/deslicer/mcp-for-splunk/commit/1cbc4e892ecd6cee3b4cac0edb2a5ade32bff57f))
* **deps:** update uvicorn requirement from &gt;=0.32.0 to &gt;=0.48.0 ([#141](https://github.com/deslicer/mcp-for-splunk/issues/141)) ([3bf6e7e](https://github.com/deslicer/mcp-for-splunk/commit/3bf6e7e3be1d96abcb70c9c221c5b950a4a96419))

## [0.6.3](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.2...v0.6.3) (2026-05-30)


### Bug Fixes

* **ci:** unblock Dependabot PRs for Cursor review and Gitleaks ([#151](https://github.com/deslicer/mcp-for-splunk/issues/151)) ([0a9806e](https://github.com/deslicer/mcp-for-splunk/commit/0a9806e63ba0627b197120d19386bc0e33a77f46))
* replace ResultsReader with JSONResultsReader for splunk-sdk 2.x compatibility (closes [#147](https://github.com/deslicer/mcp-for-splunk/issues/147)) ([#150](https://github.com/deslicer/mcp-for-splunk/issues/150)) ([ee88729](https://github.com/deslicer/mcp-for-splunk/commit/ee887294eebbba31142c89235e5b12b2d5eb36c2))

## [0.6.2](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.1...v0.6.2) (2026-05-08)


### Bug Fixes

* **release:** unblock auto-publish chain and itsi PyPI metadata ([#132](https://github.com/deslicer/mcp-for-splunk/issues/132)) ([9256d75](https://github.com/deslicer/mcp-for-splunk/commit/9256d75d08da1742542953968d61679ed0e37b77))

## [0.6.1](https://github.com/deslicer/mcp-for-splunk/compare/v0.6.0...v0.6.1) (2026-05-08)


### Features

* per-client toolset selection via X-MCP-Toolsets (ITSI plugin) ([#131](https://github.com/deslicer/mcp-for-splunk/issues/131)) ([a0638d7](https://github.com/deslicer/mcp-for-splunk/commit/a0638d7abce1be8ee00fce204e5f5e534c35603a))


### Bug Fixes

* **ci:** sync release-please manifest with the released v0.6.0 ([#129](https://github.com/deslicer/mcp-for-splunk/issues/129)) ([12edca7](https://github.com/deslicer/mcp-for-splunk/commit/12edca71f3a54aa3104e0b747a99f636b1609fce))

## [0.6.0](https://github.com/deslicer/mcp-for-splunk/compare/v0.5.3...v0.6.0) (2026-05-06)


### Features

* **auth:** support Splunk bearer / access token authentication ([#118](https://github.com/deslicer/mcp-for-splunk/issues/118)) ([5091c1c](https://github.com/deslicer/mcp-for-splunk/commit/5091c1c0cdd8eccef179b4ee04ff8387d19a6a02))
* **dashboards:** add theme param to create_dashboard for Studio ([#122](https://github.com/deslicer/mcp-for-splunk/issues/122)) ([b5a0597](https://github.com/deslicer/mcp-for-splunk/commit/b5a0597414147561fbd5edf3e20b4c10b035a61d))
* **itsi:** add Splunk IT Service Intelligence MCP server (`mcp_itsi`) ([#121](https://github.com/deslicer/mcp-for-splunk/issues/121)) ([675c2ee](https://github.com/deslicer/mcp-for-splunk/commit/675c2eed6519c1ac3394dda8ac185a81bada3a9a))


### Bug Fixes

* resolve PR 117 lifespan merge ([#124](https://github.com/deslicer/mcp-for-splunk/issues/124)) ([1458864](https://github.com/deslicer/mcp-for-splunk/commit/1458864ac79b387e83d4eaeb745bfe861ce90bd9))


### Dependencies

* **deps-dev:** update pre-commit requirement from &gt;=4.5.1 to &gt;=4.6.0 ([#109](https://github.com/deslicer/mcp-for-splunk/issues/109)) ([dc9a962](https://github.com/deslicer/mcp-for-splunk/commit/dc9a96210e69ea24877730b3abe18e37322bfef8))
* **deps:** update openinference-instrumentation-mcp requirement from &gt;=1.3.3 to &gt;=2.0.0 ([#115](https://github.com/deslicer/mcp-for-splunk/issues/115)) ([8823c1c](https://github.com/deslicer/mcp-for-splunk/commit/8823c1cfa26827a37ee067107f5ffd2d4ff6c3b4))
* **deps:** update opentelemetry-exporter-otlp-proto-http requirement ([#111](https://github.com/deslicer/mcp-for-splunk/issues/111)) ([98f6554](https://github.com/deslicer/mcp-for-splunk/commit/98f6554b8e22eecfb47ccda42161855ec63c71b2))
* **deps:** update splunk-sdk requirement from &gt;=2.1.0 to &gt;=2.1.1 ([#106](https://github.com/deslicer/mcp-for-splunk/issues/106)) ([40922d8](https://github.com/deslicer/mcp-for-splunk/commit/40922d8bd0f8ab62a742b662f14626f5133f1339))

## [0.5.3](https://github.com/deslicer/mcp-for-splunk/compare/v0.5.2...v0.5.3) (2026-03-24)


### Bug Fixes

* resolve dashboard-studio template resource registration error ([#99](https://github.com/deslicer/mcp-for-splunk/issues/99)) ([c0f93db](https://github.com/deslicer/mcp-for-splunk/commit/c0f93dba211e13f069d70dfe72097dd656640e8a))

## [0.5.2](https://github.com/deslicer/mcp-for-splunk/compare/v0.5.1...v0.5.2) (2026-03-24)


### Bug Fixes

* add id-token write permission for release workflow chaining ([#98](https://github.com/deslicer/mcp-for-splunk/issues/98)) ([61e02ac](https://github.com/deslicer/mcp-for-splunk/commit/61e02acfad0357ce66c3ed7ddb55d66a562edbcf))
* chain release workflow from release-please to ensure PyPI publish ([#97](https://github.com/deslicer/mcp-for-splunk/issues/97)) ([dee4a0d](https://github.com/deslicer/mcp-for-splunk/commit/dee4a0d2ffe0ef1d9875855dc76485fd81744822))
* resolve code scanning vulnerabilities and upgrade dependencies ([#87](https://github.com/deslicer/mcp-for-splunk/issues/87)) ([68979c2](https://github.com/deslicer/mcp-for-splunk/commit/68979c2c363cb9ab57fc2f94415b18ef115c4499))

## [0.5.1](https://github.com/deslicer/mcp-for-splunk/compare/v0.5.0...v0.5.1) (2026-03-12)


### Bug Fixes

* unify Docker networks and update FastMCP v3 client compat ([#85](https://github.com/deslicer/mcp-for-splunk/issues/85)) ([feac977](https://github.com/deslicer/mcp-for-splunk/commit/feac977da75d3ac0c6c5db3951f63ec928540549))

## [0.4.0](https://github.com/deslicer/mcp-for-splunk/compare/v0.3.1...v0.4.0) (2025-12-09)


### Features

* Add security scanning and query validation ([#68](https://github.com/deslicer/mcp-for-splunk/issues/68)) ([26cca05](https://github.com/deslicer/mcp-for-splunk/commit/26cca0590d9e6ddde999babb01af6fb2f608d8e9))

## [0.3.0](https://github.com/deslicer/mcp-for-splunk/compare/v0.2.1...v0.3.0) (2025-11-03)


### Features

* Add create_dashboard tool for programmatic dashboard creation ([#53](https://github.com/deslicer/mcp-for-splunk/issues/53)) ([fbd11d4](https://github.com/deslicer/mcp-for-splunk/commit/fbd11d436e92ad2a91c649572e4ed1ff84db563c))
* Add Lookup and Dashboard Management Tools with Studio Detection ([#51](https://github.com/deslicer/mcp-for-splunk/issues/51)) ([2205c47](https://github.com/deslicer/mcp-for-splunk/commit/2205c4740c46ad25a437640fc30ecfa65972b339))
* Add Splunk Configuration Spec Reference Resources ([#52](https://github.com/deslicer/mcp-for-splunk/issues/52)) ([8a2b57d](https://github.com/deslicer/mcp-for-splunk/commit/8a2b57d8dc20c530d9ef180a681d1829df6d219d))
* **docs:** Add CIM, Dashboard Studio, and Config Spec documentation tools ([#55](https://github.com/deslicer/mcp-for-splunk/issues/55)) ([6eafbe4](https://github.com/deslicer/mcp-for-splunk/commit/6eafbe41b292b8ef36b71a77f984cb6fc5d70081))
* Ensure Studio dashboards wrap JSON in XML &lt;definition&gt; CDATA + tests/docs ([#56](https://github.com/deslicer/mcp-for-splunk/issues/56)) ([a8cd171](https://github.com/deslicer/mcp-for-splunk/commit/a8cd1712233d94ac842a7e16e563079e7fa567ac))
* **server:** add entry-point plugin loader and generic plugins guide ([#58](https://github.com/deslicer/mcp-for-splunk/issues/58)) ([5b33709](https://github.com/deslicer/mcp-for-splunk/commit/5b33709a7f2d2db831cd35f2cc131074aaedc097))
* **workflows:** dynamic MCP tool mapping for workflow tasks + alias support ([#27](https://github.com/deslicer/mcp-for-splunk/issues/27)) ([126d64d](https://github.com/deslicer/mcp-for-splunk/commit/126d64dbbdbc96d28f28fd4efe8bee137dc06f20))


### Bug Fixes

* Header Configuration, Session Management, and MCP Testing ([#50](https://github.com/deslicer/mcp-for-splunk/issues/50)) ([9afc2bf](https://github.com/deslicer/mcp-for-splunk/commit/9afc2bf0c4d25e0fefe5b168a252019c14b12636))
* resolve FastMCP **kwargs compatibility issues ([#35](https://github.com/deslicer/mcp-for-splunk/issues/35)) ([06479db](https://github.com/deslicer/mcp-for-splunk/commit/06479db09eec79ba5b2ca07e865d74151162656d))
* Traefik/Inspector connectivity and MCP bind address in dev compose ([#37](https://github.com/deslicer/mcp-for-splunk/issues/37)) ([cccf01a](https://github.com/deslicer/mcp-for-splunk/commit/cccf01a2492a9eca2bed9830c002091813e42b7c))
* workflow prompts, lint, tests ([#38](https://github.com/deslicer/mcp-for-splunk/issues/38)) ([d1bb949](https://github.com/deslicer/mcp-for-splunk/commit/d1bb949a28f5e3c2c012fa5e1d822e60bc608cc9))


### Documentation

* switch clone URLs to HTTPS and update cd to mcp-for-splunk ([#31](https://github.com/deslicer/mcp-for-splunk/issues/31)) ([5266150](https://github.com/deslicer/mcp-for-splunk/commit/526615030247b306a8302ce72485049a3c6c080a))
* **workflows:** Add missing_data_troubleshooting workflow README ([#33](https://github.com/deslicer/mcp-for-splunk/issues/33)) ([3e31285](https://github.com/deslicer/mcp-for-splunk/commit/3e31285e00f10c48aca6b650d3e936252095eaaa))

## [0.2.1](https://github.com/deslicer/mcp-for-splunk/compare/v0.2.0...v0.2.1) (2025-08-20)

### Bug Fixes

* **readme:** correct logo image attribute for proper rendering ([#18](https://github.com/deslicer/mcp-for-splunk/issues/18)) ([d1c2e6b](https://github.com/deslicer/mcp-for-splunk/commit/d1c2e6bf66446657a09efbed2e919f13fb7f8d91))

## [0.3.0](https://github.com/deslicer/mcp-for-splunk/compare/v0.2.0...v0.3.0) (2025-08-20)

### Features

* add advanced multi-agent troubleshooting prompt with research-based patterns ([b5993ea](https://github.com/deslicer/mcp-for-splunk/commit/b5993ea17adf768f5bf699a097726343f803d29e))
* add client-provided Splunk configuration support ([237dbf7](https://github.com/deslicer/mcp-for-splunk/commit/237dbf7d9b1efd8cb983f44d298b79129f2e5594))
* add comprehensive advanced multi-agent prompt demo ([c58084b](https://github.com/deslicer/mcp-for-splunk/commit/c58084be17eecd454e19f554ed3a9f497bc32491))
* add comprehensive FastMCP client testing and fix workflow mapping ([02ac354](https://github.com/deslicer/mcp-for-splunk/commit/02ac3545fd0868fad3a2674021d1de462bee4ac2))
* Add comprehensive indexing performance troubleshooting prompt ([0f1c9a5](https://github.com/deslicer/mcp-for-splunk/commit/0f1c9a5e841a63037dfe9a30c4cca321b503eb07))
* Add comprehensive indexing performance troubleshooting prompt ([ec86611](https://github.com/deslicer/mcp-for-splunk/commit/ec86611c8149ddd505887bf83868e577515c3690))
* Add comprehensive parameter logging and validation to dynamic troubleshoot agent ([92e5987](https://github.com/deslicer/mcp-for-splunk/commit/92e5987a1a4af1d5e36bc0523fbc7c88eca78fa2))
* Add comprehensive prerequisites section and verification scripts ([8832202](https://github.com/deslicer/mcp-for-splunk/commit/883220208d835f40606a63430bfd2dc96970c250))
* Add comprehensive prerequisites section and verification scripts ([ecce3ba](https://github.com/deslicer/mcp-for-splunk/commit/ecce3ba46288d314339d8e9b0139382ec7eb3419))
* add comprehensive progress reporting to dynamic agent tool calls ([b4f59b0](https://github.com/deslicer/mcp-for-splunk/commit/b4f59b000ec34ee7d79475b4a5a1ca041ea7195c))
* add comprehensive progress reporting to dynamic agents ([a69efff](https://github.com/deslicer/mcp-for-splunk/commit/a69efff3b17ce967d45c139a209667858aeb3b99))
* Add comprehensive progress reporting to Splunk triage agent ([c471ee4](https://github.com/deslicer/mcp-for-splunk/commit/c471ee474f410c96ca95d93231906f6df397809b))
* add comprehensive prompt system demo ([3172535](https://github.com/deslicer/mcp-for-splunk/commit/3172535507fe91473e5129a77529637df1bbe3f9))
* Add comprehensive saved search functionality tools ([8f601a5](https://github.com/deslicer/mcp-for-splunk/commit/8f601a5a4fec3f7129c40215333764a96c8f79be))
* Add comprehensive Splunk documentation resources ([5c78342](https://github.com/deslicer/mcp-for-splunk/commit/5c78342f3bd32036df8761fa134f8e73712596ed))
* Add comprehensive step-by-step summary to Splunk triage agent ([d465f6d](https://github.com/deslicer/mcp-for-splunk/commit/d465f6df6ccff84cede975c3c5088cf69672c1fe))
* add comprehensive test suite for MCP server ([6b61bf1](https://github.com/deslicer/mcp-for-splunk/commit/6b61bf1d1f4b73f201da3cabd12a52bf8b693aca))
* Add comprehensive transport mode testing script ([7c88146](https://github.com/deslicer/mcp-for-splunk/commit/7c8814655eea57d83827cfe375157a449765a151))
* Add comprehensive Windows support with PowerShell and batch scripts ([51e3d94](https://github.com/deslicer/mcp-for-splunk/commit/51e3d9474ea027bb7741ecf606b9e78e74d4cf21))
* add dynamic troubleshoot agent with direct coordinator routing ([fc0ae30](https://github.com/deslicer/mcp-for-splunk/commit/fc0ae30caeae925f5e6a52cd2e41928a84252145))
* add enhanced Docker hot reload with watch and module reloading ([2e87249](https://github.com/deslicer/mcp-for-splunk/commit/2e87249c6a0fd5b73710473f588e57ca134e1e3b))
* Add focus_sourcetype parameter to dynamic troubleshoot agent ([d478d01](https://github.com/deslicer/mcp-for-splunk/commit/d478d011447a8521eb40093713ac53d98efbbb41))
* add Splunk documentation resources with static cheat sheet and dynamic troubleshooting docs ([129ed91](https://github.com/deslicer/mcp-for-splunk/commit/129ed916fd5e605853e9dee7f5d521bb5f773a5d))
* Add Splunk documentation resources with version-aware LLM-optimized content ([0152f37](https://github.com/deslicer/mcp-for-splunk/commit/0152f37c935ace2374a8f9689954def6c75112a9))
* **admin:** REST-first Splunk config retrieval with JSON and app/owner filters ([10fedbc](https://github.com/deslicer/mcp-for-splunk/commit/10fedbc0cb5116ed7270735c28611aeaa4569d54))
* clean up agents directory and remove excess code ([46facb2](https://github.com/deslicer/mcp-for-splunk/commit/46facb20513b67798f7f04c11fe8fef9f77f0124))
* clean up generated SDK files and finalize alerts tool implementation ([3fefce5](https://github.com/deslicer/mcp-for-splunk/commit/3fefce52d64ae4025591283a66a2394e9a4808b9))
* Complete Client SDK Development with multi-language support ([697a619](https://github.com/deslicer/mcp-for-splunk/commit/697a61948bca2817e6a87d204978e06964891423))
* complete resource registration system with troubleshooting handler ([39c771d](https://github.com/deslicer/mcp-for-splunk/commit/39c771d4945c8c73f025fcacaa5d53c47b8f6163))
* comprehensive workflow building documentation and flowcharts ([0a51590](https://github.com/deslicer/mcp-for-splunk/commit/0a51590f2c3a53e8e682008def288f9cf87aec4d))
* create comprehensive test suite with FastMCP in-memory testing ([df2825a](https://github.com/deslicer/mcp-for-splunk/commit/df2825a66ffe06f044ccb1e57d0c0b5e29e29908))
* create list_workflows tool for comprehensive workflow discovery ([9ab4dc8](https://github.com/deslicer/mcp-for-splunk/commit/9ab4dc848fa86dca5c265bda59cb4c3a5e0c0685))
* enhance missing data workflow with complete 10-step analysis and switch to run_splunk_search ([c96bcd5](https://github.com/deslicer/mcp-for-splunk/commit/c96bcd5598dd509cc2c665654f863332df8ab8ad))
* enhance saved search and health tool descriptions with detailed parameter docs ([570aeef](https://github.com/deslicer/mcp-for-splunk/commit/570aeef609b37b62674422890bbe5ac9872eddfc))
* enhance tool descriptions and documentation ([7df342b](https://github.com/deslicer/mcp-for-splunk/commit/7df342b469435d75f0a8061d8a1d5d9d30d6f63e))
* enhance tool metadata descriptions with detailed parameter docs ([29cc1c7](https://github.com/deslicer/mcp-for-splunk/commit/29cc1c7699ca2d84b3ec455fc2d9c4800a9fc975))
* Enhanced Dynamic Troubleshoot Agent with Orchestration and Tracing ([7e5c9a9](https://github.com/deslicer/mcp-for-splunk/commit/7e5c9a92c0a0b3ce3644e0b623fb274bb1fdf849))
* Enhanced MCP Server with Dual Transport Support and Comprehensive Testing ([51151f8](https://github.com/deslicer/mcp-for-splunk/commit/51151f8086a9d16da879650fb513b073809c0bc4))
* Enhanced search tools and resource management integration ([4d15951](https://github.com/deslicer/mcp-for-splunk/commit/4d159510705ec66ffcc5f81771f82b5b4f302ba7))
* fix register_all_resources to register all 6 documentation resources ([bb4051c](https://github.com/deslicer/mcp-for-splunk/commit/bb4051ccb9e81fee30798ff45ecc25206cc0ffa7))
* Fix resource names to use metadata instead of generic patterns ([e24b626](https://github.com/deslicer/mcp-for-splunk/commit/e24b62636773e4a331cf0d0b08900cbc8e79970a))
* Fix resource names to use metadata instead of generic patterns ([8bf95e1](https://github.com/deslicer/mcp-for-splunk/commit/8bf95e11efab8b290b83fc4505f80cdc63084ffd))
* generate comprehensive API documentation with OpenAPI specification ([fde13c1](https://github.com/deslicer/mcp-for-splunk/commit/fde13c152d8e3ae2407e5ef818d9a44171ed06a9))
* Implement alerts tool and fix Collection object error ([10f844d](https://github.com/deslicer/mcp-for-splunk/commit/10f844d8e6cad9359444fb879bda5f1d6caaf3c1))
* implement comprehensive prompt system with troubleshoot_inputs workflow ([4cb4824](https://github.com/deslicer/mcp-for-splunk/commit/4cb4824d66d081c66f199216de36e0d60ae02694))
* implement comprehensive tracing for dynamic troubleshoot agent system ([75fd4c0](https://github.com/deslicer/mcp-for-splunk/commit/75fd4c00a59b0cb744c90f6e970a16973a93f917))
* implement dynamic micro-agents architecture ([2219238](https://github.com/deslicer/mcp-for-splunk/commit/2219238972b106a08f17c0f6283fb0fc60ec134a))
* implement fallback to environment variables for MCP resources ([c05d649](https://github.com/deslicer/mcp-for-splunk/commit/c05d649367b5c6dedfdde124ebbaa964e5eb9d63))
* implement handoff-based troubleshooting agent with comprehensive tracing ([e33c704](https://github.com/deslicer/mcp-for-splunk/commit/e33c704c8050958a0dbbfb247ca88d80d51d3d58))
* implement parallel agent execution system ([0b0fccb](https://github.com/deslicer/mcp-for-splunk/commit/0b0fccb11f164c3d18c881439d85198f829a037f))
* implement workflow builder process mode for finished workflows ([f3a4504](https://github.com/deslicer/mcp-for-splunk/commit/f3a4504734bdd48353ebf4719a6d1fbcd1267e0e))
* improve custom parameter collection in generate_tool.py ([b956a59](https://github.com/deslicer/mcp-for-splunk/commit/b956a59b1b4613016d301dc3e986694c455db4a5))
* Integrate 'me' tool into Splunk triage agent system ([1b8018a](https://github.com/deslicer/mcp-for-splunk/commit/1b8018aedc55fce664d7ed888352acc498ba9a05))
* integrate OpenAI Agents SDK into dynamic micro-agents for instruction following ([822e027](https://github.com/deslicer/mcp-for-splunk/commit/822e02724eedd88ac185403beefcfca200168037))
* integrate workflow tools with loader system ([947c6bb](https://github.com/deslicer/mcp-for-splunk/commit/947c6bb6c561c0604d5e96a9b760f77a49f6fee9))
* prompt system + header sessionization + http client scripts\n\n- Add Anthropic-aligned prompts (mcp_overview, workflow_creation_guide, tool_usage_guide) and register explicit wrappers\n- Prioritize per-request header config in check_splunk_available; fix None handling\n- Update list_indexes to use standard get_splunk_service path\n- Add HTTP and in-memory FastMCP scripts for header testing\n- Update tests to new prompts and Me metadata\n- CI workflow tweaks ([fd05c59](https://github.com/deslicer/mcp-for-splunk/commit/fd05c59b7ae095a714c015bc95b9d664f5ab7580))
* prompts, header sessionization, and HTTP client scripts ([00aba3c](https://github.com/deslicer/mcp-for-splunk/commit/00aba3cdd9fbf39d91037a29622acc432b2de3ad))
* refactor health routes to modular template system ([390c08e](https://github.com/deslicer/mcp-for-splunk/commit/390c08e6ced3ff400bc1f512c63f0ae1601531a2))
* reorganize health monitoring tool to proper directory structure ([efcc63c](https://github.com/deslicer/mcp-for-splunk/commit/efcc63c84284f25ec216c52d41fa2045bcae7b5a))
* reorganize workflow tools to core system ([273d01a](https://github.com/deslicer/mcp-for-splunk/commit/273d01af1a8515333aeeb90702fee17b33754209))
* restructure resources directory and add comprehensive documentation ([4fdd504](https://github.com/deslicer/mcp-for-splunk/commit/4fdd504de0350f698eeb4a78d02b49474e53b59f))
* restructure resources directory to match tools pattern ([fcd874a](https://github.com/deslicer/mcp-for-splunk/commit/fcd874aefd3979121f12c0a6938dff91092f95b6))
* **server:** respect MCP_LOG_LEVEL env var for logging and uvicorn ([4b6d700](https://github.com/deslicer/mcp-for-splunk/commit/4b6d70042f2642a380829ac0b3a732ed0c7a7a6a))
* Transform monolithic MCP server into modular, community-friendly architecture ([db85012](https://github.com/deslicer/mcp-for-splunk/commit/db8501213f55a7cd0ae86e23a9ac915e5670de98))
* Update Splunk documentation URLs to use new help.splunk.com structure ([fa87e13](https://github.com/deslicer/mcp-for-splunk/commit/fa87e13ddc0c9746243a2f2d971e799badd4ba27))
* update test suite to use FastMCP in-memory testing patterns ([94671d5](https://github.com/deslicer/mcp-for-splunk/commit/94671d546ea3b23d04f58d506e19a0d4ff489316))
* update troubleshooting workflows and agent descriptions ([cee425f](https://github.com/deslicer/mcp-for-splunk/commit/cee425f0e018d5e4f40df288849c7138f0161a0f))
* upgrade Splunk SDK to v2.1.0 and improve code quality ([943e67b](https://github.com/deslicer/mcp-for-splunk/commit/943e67bfef47860a06e9ac6714a9059fba5fd971))

### Bug Fixes

* add comprehensive debugging and troubleshooting handler registration ([1c21b85](https://github.com/deslicer/mcp-for-splunk/commit/1c21b85324eb514e791d7ec0afad8364f90b10b7))
* Add missing METADATA attributes to Splunk documentation template resources ([85f1086](https://github.com/deslicer/mcp-for-splunk/commit/85f10869e34c757e0e6b1dd89a77e5005465979e))
* add parameter type validation and formatting in generate_tool.py ([6437b6b](https://github.com/deslicer/mcp-for-splunk/commit/6437b6bd38367868cf25bd250b7a54a0cb1e0375))
* Complete status determination improvements ([f328cc3](https://github.com/deslicer/mcp-for-splunk/commit/f328cc3e7da2d99f4518b1d03af483fe91dbc330))
* **compose:** add default for MCP_SERVER_PORT in mcp-server port mapping to avoid invalid :8001 when unset ([b23a9a9](https://github.com/deslicer/mcp-for-splunk/commit/b23a9a9b7d76910b835ae9ee85ccbee985cb75c7))
* **compose:** point Inspector to internal MCP server port 8001 for inter-container connectivity (dev and prod) ([48f1fbc](https://github.com/deslicer/mcp-for-splunk/commit/48f1fbc5244977f31e9a0e138751b151e391cefb))
* correct dynamic signature generation for number parameters ([01ce4ac](https://github.com/deslicer/mcp-for-splunk/commit/01ce4acbe9ca3b993fa7b9246ffc08ac499d1794))
* correct metadata command syntax in server.py for sourcetypes and sources ([ae635da](https://github.com/deslicer/mcp-for-splunk/commit/ae635daabc7a0c6277a6ce263ffb2c3b2b76edbc))
* correct stanza parameter initialization in GetConfigurationsParameters ([b254db7](https://github.com/deslicer/mcp-for-splunk/commit/b254db7f6ba552fb9672333d430300b4ac2de36d))
* correctly disable MCP Inspector when Node.js/npx not available (initialize $inspectorSupported=false) ([db1edf6](https://github.com/deslicer/mcp-for-splunk/commit/db1edf68c22f4b157d7a918875a29634a9e3f6b6))
* correctly disable MCP Inspector when Node.js/npx not available (initialize $inspectorSupported=false) ([07aa71a](https://github.com/deslicer/mcp-for-splunk/commit/07aa71ab8805e7ff3fec0f896fa1d4eec6a6f020))
* Enable automatic redirect following in HTTP client for documentation fetching ([1a155dc](https://github.com/deslicer/mcp-for-splunk/commit/1a155dc3bdb863db7112571906e5d1b46c15b620))
* enable contrib workflows in workflow_runner ([67d4402](https://github.com/deslicer/mcp-for-splunk/commit/67d440239da3cb156c7889e7c841a87b77c0a767))
* enable contrib workflows in workflow_runner ([28e73a1](https://github.com/deslicer/mcp-for-splunk/commit/28e73a1339e5c167251ff887f424a1fa55fc2f93))
* Enhance build scripts with comprehensive troubleshooting guidance and improved port detection ([0b6bc24](https://github.com/deslicer/mcp-for-splunk/commit/0b6bc24af1e82ae364ecfb3254f13ff3899c50eb))
* Enhance build scripts with troubleshooting guidance and port detection ([b76ea60](https://github.com/deslicer/mcp-for-splunk/commit/b76ea60a4ea51e9d99ced9a9a40c8fd75ba30d43))
* ensure per-session Splunk client config and logging via ctx.get_state ([9fbb8e0](https://github.com/deslicer/mcp-for-splunk/commit/9fbb8e0090b92d28eff66a7355a241734db1fb65))
* Handle string messages in job search error handling ([0e4b66b](https://github.com/deslicer/mcp-for-splunk/commit/0e4b66b306c68272a8dd1e05d7331d542168140d))
* implement proper FastMCP 2.0 middleware for client configuration extraction ([61d6115](https://github.com/deslicer/mcp-for-splunk/commit/61d61157f2a8e0c6836ac733ec0c8de19cc1c60e))
* improve collection name validation in create_kvstore_collection ([4e1e731](https://github.com/deslicer/mcp-for-splunk/commit/4e1e731afb81783d6f9e1f9f609f67465013a5f9))
* Improve middleware HTTP header extraction and Docker env var handling ([7d50978](https://github.com/deslicer/mcp-for-splunk/commit/7d5097825cb8202f8fb9791ace66ba45ed641a54))
* improve multiline input UX in tool generator ([ad47fbc](https://github.com/deslicer/mcp-for-splunk/commit/ad47fbc521e0ad53230e5c8ef5b93e44f210ed19))
* Improve status determination logic and clean up parameter logging ([d27da32](https://github.com/deslicer/mcp-for-splunk/commit/d27da320ead429e90807cbbb62755039ef6bb0e2))
* Improve step summary parsing for OpenAI agents conversation format ([9d604ea](https://github.com/deslicer/mcp-for-splunk/commit/9d604eaa90be4dbb651ac3549191c7b42ee8c316))
* **py310:** support tomllib via tomli fallback in health route ([a5ddf09](https://github.com/deslicer/mcp-for-splunk/commit/a5ddf09303d2dbd87b4e3e99de862af72425ed03))
* remove accidentally committed duplicate splunk_connector.py ([0a003f5](https://github.com/deslicer/mcp-for-splunk/commit/0a003f579c10a2456bc8b5e926925361a38b4d37))
* Remove extra quotes from default time values in RunOneshotSearchParameters and RunSplunkSearchParameters ([f858377](https://github.com/deslicer/mcp-for-splunk/commit/f85837739d93d6ea65f7519af6d4c736d9216db5))
* Remove unreachable condition in format_version_for_help_url method ([28e0568](https://github.com/deslicer/mcp-for-splunk/commit/28e056873ea81bf1e6ecfa09ea6f1d6b4c059b0f))
* remove whitespace linting issues in loader.py ([6f81748](https://github.com/deslicer/mcp-for-splunk/commit/6f81748e8baec37d4c3ea2a2e2788cbea53deacf))
* Replace **kwargs with explicit parameters in ManageApps tool for FastMCP compatibility ([b6206d4](https://github.com/deslicer/mcp-for-splunk/commit/b6206d40c6a6e76145ba3ca7d864aff53800e256))
* replace mocked tools with real MCP tool integration ([b14f153](https://github.com/deslicer/mcp-for-splunk/commit/b14f153dadaba093bcc247cb5b67d79c6899b816))
* Resolve all tool parameter issues for FastMCP compatibility ([4b732cc](https://github.com/deslicer/mcp-for-splunk/commit/4b732cca2a8f27dfc651dd1d30553b8e2cd98b18))
* resolve circular import dependency between enhanced_config_extractor and server_new ([5012dbd](https://github.com/deslicer/mcp-for-splunk/commit/5012dbd6d0ff202e4ad510372a4c20800f88175b))
* resolve Collection object not callable error in list_triggered_alerts ([c405035](https://github.com/deslicer/mcp-for-splunk/commit/c405035c54efb4d1df5a9008255c94865901c61a))
* resolve FastMCP API compatibility issues and implement modular resources ([0c25945](https://github.com/deslicer/mcp-for-splunk/commit/0c259450384a4e503f5317558e650e315f81f1de))
* resolve FastMCP lifespan initialization error in Docker ([3c9327f](https://github.com/deslicer/mcp-for-splunk/commit/3c9327f2bbdd3edb9f3ee39fdec282edc4e9fe0a))
* resolve GetSplunkHealth instantiation and response parsing bugs ([dc7288a](https://github.com/deslicer/mcp-for-splunk/commit/dc7288af82fd5031868422e177ad4599fed0e1e5))
* Resolve Google Vertex AI schema validation error in hello_world tool ([642bf86](https://github.com/deslicer/mcp-for-splunk/commit/642bf8623f7f8a01c29fab8f933b7b6eb51a8f60))
* resolve JSON schema additionalProperties errors in dynamic agents ([6807047](https://github.com/deslicer/mcp-for-splunk/commit/6807047c252a21814bb00a4336d1e6dd39728a5f))
* resolve OpenAI Agents SDK Pydantic schema and time range issues ([6ef3af2](https://github.com/deslicer/mcp-for-splunk/commit/6ef3af2475d804d32e34ae6827701547674f0b52))
* resolve OpenAI Agents SDK span compatibility issues ([dd2f3fe](https://github.com/deslicer/mcp-for-splunk/commit/dd2f3fefe393b63e39284a50f24688faf02b169f))
* resolve OpenAI Agents SDK tracing and JSON schema validation issues ([668b238](https://github.com/deslicer/mcp-for-splunk/commit/668b23890610b399bdf844710d1150618ba89350))
* resolve remaining tracing issues and improve trace metadata ([b6659ce](https://github.com/deslicer/mcp-for-splunk/commit/b6659ce73718a7234f0613faa249b8545e1e7a46))
* resolve summarization tool data structure compatibility issues ([2b0d418](https://github.com/deslicer/mcp-for-splunk/commit/2b0d4186da8bec50862ca906f884a0b283babd11))
* resolve template resource loading errors ([6d8a561](https://github.com/deslicer/mcp-for-splunk/commit/6d8a561dcb19064f5eda5755090726bcb5c621c6))
* resolve URL encoding issue in configuration tool ([c4119f4](https://github.com/deslicer/mcp-for-splunk/commit/c4119f4572f096e1b9286edc1d31fbb580be0e1f))
* **resources:** register file-backed resource instances to preserve file_path; loader uses registry metadata fallback ([#9](https://github.com/deslicer/mcp-for-splunk/issues/9)) ([d8da25b](https://github.com/deslicer/mcp-for-splunk/commit/d8da25b9907c9cfcdfba09ae43becaa4d8a31179))
* **resources:** resolve Ruff findings; clean whitespace, reorder imports, proper exception chaining, and rename unused loop vars in embedded resources ([d4c9780](https://github.com/deslicer/mcp-for-splunk/commit/d4c978098a1ba078c2de2eda4f945629d2b3a39f))
* restore parameter support for prompts like mcp_overview, workflow_creation_guide, and tool_usage_guide ([aa2e48f](https://github.com/deslicer/mcp-for-splunk/commit/aa2e48f39856bdd50205a5515344203da998347d))
* restore parameter support for prompts like mcp_overview, workflow_creation_guide, and tool_usage_guide ([7883dfe](https://github.com/deslicer/mcp-for-splunk/commit/7883dfe4ca9fbbb5fb93d4160ac9dc993d89c53c))
* **security:** correct gitleaks allowlist regex syntax ([edb8a3e](https://github.com/deslicer/mcp-for-splunk/commit/edb8a3e8edc697b113a7af5e8e3f69c7fe1c7797))
* Simplify hello_world tool to eliminate Google Vertex AI anyOf schema issues ([cc0408d](https://github.com/deslicer/mcp-for-splunk/commit/cc0408dce642e6954c85668e37cb8f52a97f8856))
* **tests:** stabilize suite for real Splunk + CallToolResult ([afee87c](https://github.com/deslicer/mcp-for-splunk/commit/afee87cdcdce1944030a24fe77e02d91623fd6fd))
* **tests:** stabilize tests for real Splunk data and CallToolResult; align health tool description; relax workflow progress assertions ([a4d73ea](https://github.com/deslicer/mcp-for-splunk/commit/a4d73ea022d80aa878ce7c27121082585aec2347))
* update metadata commands in server.py to include all indexes ([d5addcb](https://github.com/deslicer/mcp-for-splunk/commit/d5addcba1368825ca78f691ec324415268fbc2a9))
* update metadata commands in server.py to include all indexes ([ddca781](https://github.com/deslicer/mcp-for-splunk/commit/ddca7813271b5a5a8140985552ba8c1ba5d254a1))
* Update Splunk documentation URLs to use help.splunk.com ([7a62c54](https://github.com/deslicer/mcp-for-splunk/commit/7a62c54b6e5eccb476b0390e020cdabb72537d60))
* Update test fixtures to use proper FastMCP patterns ([ff0b505](https://github.com/deslicer/mcp-for-splunk/commit/ff0b505f1d685c9415efb46b01cda0605123770d))
* update test to use existing mcp_overview prompt instead of non-existent troubleshoot_inputs ([e31d859](https://github.com/deslicer/mcp-for-splunk/commit/e31d85997d19ac7251a9e264fb5f54f2d9b5aedf))

### Documentation

* add comprehensive resources section to README ([f172b69](https://github.com/deslicer/mcp-for-splunk/commit/f172b69f1d64587e319021b46c30b8ef1449fba1))
* add comprehensive summary of tracing fixes ([ed52980](https://github.com/deslicer/mcp-for-splunk/commit/ed52980dbe76333b3a89330eb670e8a7da52c800))
* add comprehensive tracing implementation summary ([b061617](https://github.com/deslicer/mcp-for-splunk/commit/b0616172bb5eefc842e0f9eaeadea5ac7cee2be5))
* Add comprehensive Windows setup guide and update README links ([5c0b153](https://github.com/deslicer/mcp-for-splunk/commit/5c0b153dcc47f19229b124e7f756383c5a64395d))
* **docker:** clarify Splunk license requirement; comment out license mount in compose files; add notes in README and docs ([d4e14d9](https://github.com/deslicer/mcp-for-splunk/commit/d4e14d9701704d7e7cc020bcf4e56e8631a15242))
* finalize parallel execution implementation documentation ([904d5c7](https://github.com/deslicer/mcp-for-splunk/commit/904d5c70d014514b2d99c92efd7186275a6312e1))
* finalize parallel execution implementation with error resolution ([2cb79a1](https://github.com/deslicer/mcp-for-splunk/commit/2cb79a10e2996e8d4f29e2ef285f80644a3afe9a))
* improve README with table of contents and AI workflows focus ([975e71d](https://github.com/deslicer/mcp-for-splunk/commit/975e71d0e3442e36fef2cda8726832bd40b054e3))
* **labs:** move hands-on lab to docs/labs and restructure sections ([241835a](https://github.com/deslicer/mcp-for-splunk/commit/241835aba560462d243087410f7a5f7cbbd7822d))
* mark parallel execution implementation as complete ([bb89ed6](https://github.com/deslicer/mcp-for-splunk/commit/bb89ed6d08b47d84a173399891d48114938dfb2b))
* normalize Python invocations to 'uv run' across guides and getting-started ([98f11f5](https://github.com/deslicer/mcp-for-splunk/commit/98f11f533eecd2f99de617550ed7510db80a9b45))
* **oss:** add LICENSE (Apache-2.0), NOTICE, CoC, SECURITY, CONTRIBUTING, templates; add license metadata ([dabf775](https://github.com/deslicer/mcp-for-splunk/commit/dabf775950003952aaac86f08dc9a6dc9b1c21d0))
* **readme:** add company logo to hero section ([255718b](https://github.com/deslicer/mcp-for-splunk/commit/255718b45448d482c1c9b1056e22e96f141e58ad))
* **readme:** add explicit HTML anchors for all ToC targets to ensure stable links with emoji headings ([1eb9ac2](https://github.com/deslicer/mcp-for-splunk/commit/1eb9ac2a9e529b2ad0b0ef94c39f3b2f4aab5c31))
* **readme:** add license badge and links to CONTRIBUTING, CoC, SECURITY, LICENSE ([ba5ca8b](https://github.com/deslicer/mcp-for-splunk/commit/ba5ca8b273d87b66c0d1043c7c79e79b2189d003))
* update plan.md to reflect completed testing work; refresh README quickstart and badges for stabilized test suite ([a1a694e](https://github.com/deslicer/mcp-for-splunk/commit/a1a694e2115357d03567dfe01d46a4e3d6a4d319))
* update README for modular architecture and add comprehensive documentation ([8c2712c](https://github.com/deslicer/mcp-for-splunk/commit/8c2712c4ed3f00e932c6bdbedb844575a6ae19d9))
* update READMEs to highlight improved contributor experience ([02a5d01](https://github.com/deslicer/mcp-for-splunk/commit/02a5d01cc3c243966ace6a2fe9d578b08866d36b))
* update refactoring summary with FastMCP API resolution ([2751efe](https://github.com/deslicer/mcp-for-splunk/commit/2751efecc84dcae73650564aeec3c75ebb56781e))
* **workflows:** add AI Workflows Hands‑On Lab and link; improve workflows docs ([9280a29](https://github.com/deslicer/mcp-for-splunk/commit/9280a29d5f510b3fb68b5348db1216a15e8f93bf))
* **workflows:** consolidate to workflow tools, add OpenAI prereqs, deprecate legacy agent docs ([365c721](https://github.com/deslicer/mcp-for-splunk/commit/365c721b8fca89de0e6c031263ad3e38b8c18340))
* **workflows:** consolidate workflow docs, add OpenAI prereqs, deprecate legacy agent guides; fix root README ToC and links ([a174368](https://github.com/deslicer/mcp-for-splunk/commit/a17436858b5159a15c70efce6a71fcbe21b76af7))
* **workflows:** update workflows guide and requirements tool to reflect JSON workflows + workflow_runner flow ([429a8db](https://github.com/deslicer/mcp-for-splunk/commit/429a8db628a4693c119703bc3e6cd65c8ce7a469))

## [0.2.0](https://github.com/deslicer/mcp-for-splunk/compare/v0.1.0...v0.2.0) (2025-08-20)

### Features

* add advanced multi-agent troubleshooting prompt with research-based patterns ([b5993ea](https://github.com/deslicer/mcp-for-splunk/commit/b5993ea17adf768f5bf699a097726343f803d29e))
* add client-provided Splunk configuration support ([237dbf7](https://github.com/deslicer/mcp-for-splunk/commit/237dbf7d9b1efd8cb983f44d298b79129f2e5594))
* add comprehensive advanced multi-agent prompt demo ([c58084b](https://github.com/deslicer/mcp-for-splunk/commit/c58084be17eecd454e19f554ed3a9f497bc32491))
* add comprehensive FastMCP client testing and fix workflow mapping ([02ac354](https://github.com/deslicer/mcp-for-splunk/commit/02ac3545fd0868fad3a2674021d1de462bee4ac2))
* Add comprehensive indexing performance troubleshooting prompt ([ec86611](https://github.com/deslicer/mcp-for-splunk/commit/ec86611c8149ddd505887bf83868e577515c3690))
* Add comprehensive parameter logging and validation to dynamic troubleshoot agent ([92e5987](https://github.com/deslicer/mcp-for-splunk/commit/92e5987a1a4af1d5e36bc0523fbc7c88eca78fa2))
* Add comprehensive prerequisites section and verification scripts ([ecce3ba](https://github.com/deslicer/mcp-for-splunk/commit/ecce3ba46288d314339d8e9b0139382ec7eb3419))
* add comprehensive progress reporting to dynamic agent tool calls ([b4f59b0](https://github.com/deslicer/mcp-for-splunk/commit/b4f59b000ec34ee7d79475b4a5a1ca041ea7195c))
* add comprehensive progress reporting to dynamic agents ([a69efff](https://github.com/deslicer/mcp-for-splunk/commit/a69efff3b17ce967d45c139a209667858aeb3b99))
* Add comprehensive progress reporting to Splunk triage agent ([c471ee4](https://github.com/deslicer/mcp-for-splunk/commit/c471ee474f410c96ca95d93231906f6df397809b))
* add comprehensive prompt system demo ([3172535](https://github.com/deslicer/mcp-for-splunk/commit/3172535507fe91473e5129a77529637df1bbe3f9))
* Add comprehensive saved search functionality tools ([8f601a5](https://github.com/deslicer/mcp-for-splunk/commit/8f601a5a4fec3f7129c40215333764a96c8f79be))
* Add comprehensive Splunk documentation resources ([5c78342](https://github.com/deslicer/mcp-for-splunk/commit/5c78342f3bd32036df8761fa134f8e73712596ed))
* Add comprehensive step-by-step summary to Splunk triage agent ([d465f6d](https://github.com/deslicer/mcp-for-splunk/commit/d465f6df6ccff84cede975c3c5088cf69672c1fe))
* add comprehensive test suite for MCP server ([6b61bf1](https://github.com/deslicer/mcp-for-splunk/commit/6b61bf1d1f4b73f201da3cabd12a52bf8b693aca))
* Add comprehensive transport mode testing script ([7c88146](https://github.com/deslicer/mcp-for-splunk/commit/7c8814655eea57d83827cfe375157a449765a151))
* Add comprehensive Windows support with PowerShell and batch scripts ([51e3d94](https://github.com/deslicer/mcp-for-splunk/commit/51e3d9474ea027bb7741ecf606b9e78e74d4cf21))
* add dynamic troubleshoot agent with direct coordinator routing ([fc0ae30](https://github.com/deslicer/mcp-for-splunk/commit/fc0ae30caeae925f5e6a52cd2e41928a84252145))
* add enhanced Docker hot reload with watch and module reloading ([2e87249](https://github.com/deslicer/mcp-for-splunk/commit/2e87249c6a0fd5b73710473f588e57ca134e1e3b))
* Add focus_sourcetype parameter to dynamic troubleshoot agent ([d478d01](https://github.com/deslicer/mcp-for-splunk/commit/d478d011447a8521eb40093713ac53d98efbbb41))
* add Splunk documentation resources with static cheat sheet and dynamic troubleshooting docs ([129ed91](https://github.com/deslicer/mcp-for-splunk/commit/129ed916fd5e605853e9dee7f5d521bb5f773a5d))
* Add Splunk documentation resources with version-aware LLM-optimized content ([0152f37](https://github.com/deslicer/mcp-for-splunk/commit/0152f37c935ace2374a8f9689954def6c75112a9))
* clean up agents directory and remove excess code ([46facb2](https://github.com/deslicer/mcp-for-splunk/commit/46facb20513b67798f7f04c11fe8fef9f77f0124))
* clean up generated SDK files and finalize alerts tool implementation ([3fefce5](https://github.com/deslicer/mcp-for-splunk/commit/3fefce52d64ae4025591283a66a2394e9a4808b9))
* Complete Client SDK Development with multi-language support ([697a619](https://github.com/deslicer/mcp-for-splunk/commit/697a61948bca2817e6a87d204978e06964891423))
* complete resource registration system with troubleshooting handler ([39c771d](https://github.com/deslicer/mcp-for-splunk/commit/39c771d4945c8c73f025fcacaa5d53c47b8f6163))
* comprehensive workflow building documentation and flowcharts ([0a51590](https://github.com/deslicer/mcp-for-splunk/commit/0a51590f2c3a53e8e682008def288f9cf87aec4d))
* create comprehensive test suite with FastMCP in-memory testing ([df2825a](https://github.com/deslicer/mcp-for-splunk/commit/df2825a66ffe06f044ccb1e57d0c0b5e29e29908))
* create list_workflows tool for comprehensive workflow discovery ([9ab4dc8](https://github.com/deslicer/mcp-for-splunk/commit/9ab4dc848fa86dca5c265bda59cb4c3a5e0c0685))
* enhance missing data workflow with complete 10-step analysis and switch to run_splunk_search ([c96bcd5](https://github.com/deslicer/mcp-for-splunk/commit/c96bcd5598dd509cc2c665654f863332df8ab8ad))
* enhance saved search and health tool descriptions with detailed parameter docs ([570aeef](https://github.com/deslicer/mcp-for-splunk/commit/570aeef609b37b62674422890bbe5ac9872eddfc))
* enhance tool descriptions and documentation ([7df342b](https://github.com/deslicer/mcp-for-splunk/commit/7df342b469435d75f0a8061d8a1d5d9d30d6f63e))
* enhance tool metadata descriptions with detailed parameter docs ([29cc1c7](https://github.com/deslicer/mcp-for-splunk/commit/29cc1c7699ca2d84b3ec455fc2d9c4800a9fc975))
* Enhanced Dynamic Troubleshoot Agent with Orchestration and Tracing ([7e5c9a9](https://github.com/deslicer/mcp-for-splunk/commit/7e5c9a92c0a0b3ce3644e0b623fb274bb1fdf849))
* fix register_all_resources to register all 6 documentation resources ([bb4051c](https://github.com/deslicer/mcp-for-splunk/commit/bb4051ccb9e81fee30798ff45ecc25206cc0ffa7))
* Fix resource names to use metadata instead of generic patterns ([8bf95e1](https://github.com/deslicer/mcp-for-splunk/commit/8bf95e11efab8b290b83fc4505f80cdc63084ffd))
* generate comprehensive API documentation with OpenAPI specification ([fde13c1](https://github.com/deslicer/mcp-for-splunk/commit/fde13c152d8e3ae2407e5ef818d9a44171ed06a9))
* implement comprehensive prompt system with troubleshoot_inputs workflow ([4cb4824](https://github.com/deslicer/mcp-for-splunk/commit/4cb4824d66d081c66f199216de36e0d60ae02694))
* implement comprehensive tracing for dynamic troubleshoot agent system ([75fd4c0](https://github.com/deslicer/mcp-for-splunk/commit/75fd4c00a59b0cb744c90f6e970a16973a93f917))
* implement dynamic micro-agents architecture ([2219238](https://github.com/deslicer/mcp-for-splunk/commit/2219238972b106a08f17c0f6283fb0fc60ec134a))
* implement fallback to environment variables for MCP resources ([c05d649](https://github.com/deslicer/mcp-for-splunk/commit/c05d649367b5c6dedfdde124ebbaa964e5eb9d63))
* implement handoff-based troubleshooting agent with comprehensive tracing ([e33c704](https://github.com/deslicer/mcp-for-splunk/commit/e33c704c8050958a0dbbfb247ca88d80d51d3d58))
* implement parallel agent execution system ([0b0fccb](https://github.com/deslicer/mcp-for-splunk/commit/0b0fccb11f164c3d18c881439d85198f829a037f))
* implement workflow builder process mode for finished workflows ([f3a4504](https://github.com/deslicer/mcp-for-splunk/commit/f3a4504734bdd48353ebf4719a6d1fbcd1267e0e))
* improve custom parameter collection in generate_tool.py ([b956a59](https://github.com/deslicer/mcp-for-splunk/commit/b956a59b1b4613016d301dc3e986694c455db4a5))
* Integrate 'me' tool into Splunk triage agent system ([1b8018a](https://github.com/deslicer/mcp-for-splunk/commit/1b8018aedc55fce664d7ed888352acc498ba9a05))
* integrate OpenAI Agents SDK into dynamic micro-agents for instruction following ([822e027](https://github.com/deslicer/mcp-for-splunk/commit/822e02724eedd88ac185403beefcfca200168037))
* integrate workflow tools with loader system ([947c6bb](https://github.com/deslicer/mcp-for-splunk/commit/947c6bb6c561c0604d5e96a9b760f77a49f6fee9))
* prompt system + header sessionization + http client scripts\n\n- Add Anthropic-aligned prompts (mcp_overview, workflow_creation_guide, tool_usage_guide) and register explicit wrappers\n- Prioritize per-request header config in check_splunk_available; fix None handling\n- Update list_indexes to use standard get_splunk_service path\n- Add HTTP and in-memory FastMCP scripts for header testing\n- Update tests to new prompts and Me metadata\n- CI workflow tweaks ([fd05c59](https://github.com/deslicer/mcp-for-splunk/commit/fd05c59b7ae095a714c015bc95b9d664f5ab7580))
* refactor health routes to modular template system ([390c08e](https://github.com/deslicer/mcp-for-splunk/commit/390c08e6ced3ff400bc1f512c63f0ae1601531a2))
* reorganize health monitoring tool to proper directory structure ([efcc63c](https://github.com/deslicer/mcp-for-splunk/commit/efcc63c84284f25ec216c52d41fa2045bcae7b5a))
* reorganize workflow tools to core system ([273d01a](https://github.com/deslicer/mcp-for-splunk/commit/273d01af1a8515333aeeb90702fee17b33754209))
* restructure resources directory to match tools pattern ([fcd874a](https://github.com/deslicer/mcp-for-splunk/commit/fcd874aefd3979121f12c0a6938dff91092f95b6))
* **server:** respect MCP_LOG_LEVEL env var for logging and uvicorn ([4b6d700](https://github.com/deslicer/mcp-for-splunk/commit/4b6d70042f2642a380829ac0b3a732ed0c7a7a6a))
* Transform monolithic MCP server into modular, community-friendly architecture ([db85012](https://github.com/deslicer/mcp-for-splunk/commit/db8501213f55a7cd0ae86e23a9ac915e5670de98))
* Update Splunk documentation URLs to use new help.splunk.com structure ([fa87e13](https://github.com/deslicer/mcp-for-splunk/commit/fa87e13ddc0c9746243a2f2d971e799badd4ba27))
* update test suite to use FastMCP in-memory testing patterns ([94671d5](https://github.com/deslicer/mcp-for-splunk/commit/94671d546ea3b23d04f58d506e19a0d4ff489316))
* update troubleshooting workflows and agent descriptions ([cee425f](https://github.com/deslicer/mcp-for-splunk/commit/cee425f0e018d5e4f40df288849c7138f0161a0f))
* upgrade Splunk SDK to v2.1.0 and improve code quality ([943e67b](https://github.com/deslicer/mcp-for-splunk/commit/943e67bfef47860a06e9ac6714a9059fba5fd971))

### Bug Fixes

* add comprehensive debugging and troubleshooting handler registration ([1c21b85](https://github.com/deslicer/mcp-for-splunk/commit/1c21b85324eb514e791d7ec0afad8364f90b10b7))
* Add missing METADATA attributes to Splunk documentation template resources ([85f1086](https://github.com/deslicer/mcp-for-splunk/commit/85f10869e34c757e0e6b1dd89a77e5005465979e))
* add parameter type validation and formatting in generate_tool.py ([6437b6b](https://github.com/deslicer/mcp-for-splunk/commit/6437b6bd38367868cf25bd250b7a54a0cb1e0375))
* Complete status determination improvements ([f328cc3](https://github.com/deslicer/mcp-for-splunk/commit/f328cc3e7da2d99f4518b1d03af483fe91dbc330))
* **compose:** add default for MCP_SERVER_PORT in mcp-server port mapping to avoid invalid :8001 when unset ([b23a9a9](https://github.com/deslicer/mcp-for-splunk/commit/b23a9a9b7d76910b835ae9ee85ccbee985cb75c7))
* **compose:** point Inspector to internal MCP server port 8001 for inter-container connectivity (dev and prod) ([48f1fbc](https://github.com/deslicer/mcp-for-splunk/commit/48f1fbc5244977f31e9a0e138751b151e391cefb))
* correct dynamic signature generation for number parameters ([01ce4ac](https://github.com/deslicer/mcp-for-splunk/commit/01ce4acbe9ca3b993fa7b9246ffc08ac499d1794))
* correct metadata command syntax in server.py for sourcetypes and sources ([ae635da](https://github.com/deslicer/mcp-for-splunk/commit/ae635daabc7a0c6277a6ce263ffb2c3b2b76edbc))
* correct stanza parameter initialization in GetConfigurationsParameters ([b254db7](https://github.com/deslicer/mcp-for-splunk/commit/b254db7f6ba552fb9672333d430300b4ac2de36d))
* correctly disable MCP Inspector when Node.js/npx not available (initialize $inspectorSupported=false) ([db1edf6](https://github.com/deslicer/mcp-for-splunk/commit/db1edf68c22f4b157d7a918875a29634a9e3f6b6))
* correctly disable MCP Inspector when Node.js/npx not available (initialize $inspectorSupported=false) ([07aa71a](https://github.com/deslicer/mcp-for-splunk/commit/07aa71ab8805e7ff3fec0f896fa1d4eec6a6f020))
* Enable automatic redirect following in HTTP client for documentation fetching ([1a155dc](https://github.com/deslicer/mcp-for-splunk/commit/1a155dc3bdb863db7112571906e5d1b46c15b620))
* enable contrib workflows in workflow_runner ([28e73a1](https://github.com/deslicer/mcp-for-splunk/commit/28e73a1339e5c167251ff887f424a1fa55fc2f93))
* Enhance build scripts with troubleshooting guidance and port detection ([b76ea60](https://github.com/deslicer/mcp-for-splunk/commit/b76ea60a4ea51e9d99ced9a9a40c8fd75ba30d43))
* Handle string messages in job search error handling ([0e4b66b](https://github.com/deslicer/mcp-for-splunk/commit/0e4b66b306c68272a8dd1e05d7331d542168140d))
* implement proper FastMCP 2.0 middleware for client configuration extraction ([61d6115](https://github.com/deslicer/mcp-for-splunk/commit/61d61157f2a8e0c6836ac733ec0c8de19cc1c60e))
* improve collection name validation in create_kvstore_collection ([4e1e731](https://github.com/deslicer/mcp-for-splunk/commit/4e1e731afb81783d6f9e1f9f609f67465013a5f9))
* Improve middleware HTTP header extraction and Docker env var handling ([7d50978](https://github.com/deslicer/mcp-for-splunk/commit/7d5097825cb8202f8fb9791ace66ba45ed641a54))
* improve multiline input UX in tool generator ([ad47fbc](https://github.com/deslicer/mcp-for-splunk/commit/ad47fbc521e0ad53230e5c8ef5b93e44f210ed19))
* Improve status determination logic and clean up parameter logging ([d27da32](https://github.com/deslicer/mcp-for-splunk/commit/d27da320ead429e90807cbbb62755039ef6bb0e2))
* Improve step summary parsing for OpenAI agents conversation format ([9d604ea](https://github.com/deslicer/mcp-for-splunk/commit/9d604eaa90be4dbb651ac3549191c7b42ee8c316))
* **py310:** support tomllib via tomli fallback in health route ([a5ddf09](https://github.com/deslicer/mcp-for-splunk/commit/a5ddf09303d2dbd87b4e3e99de862af72425ed03))
* remove accidentally committed duplicate splunk_connector.py ([0a003f5](https://github.com/deslicer/mcp-for-splunk/commit/0a003f579c10a2456bc8b5e926925361a38b4d37))
* Remove extra quotes from default time values in RunOneshotSearchParameters and RunSplunkSearchParameters ([f858377](https://github.com/deslicer/mcp-for-splunk/commit/f85837739d93d6ea65f7519af6d4c736d9216db5))
* Remove unreachable condition in format_version_for_help_url method ([28e0568](https://github.com/deslicer/mcp-for-splunk/commit/28e056873ea81bf1e6ecfa09ea6f1d6b4c059b0f))
* remove whitespace linting issues in loader.py ([6f81748](https://github.com/deslicer/mcp-for-splunk/commit/6f81748e8baec37d4c3ea2a2e2788cbea53deacf))
* Replace **kwargs with explicit parameters in ManageApps tool for FastMCP compatibility ([b6206d4](https://github.com/deslicer/mcp-for-splunk/commit/b6206d40c6a6e76145ba3ca7d864aff53800e256))
* replace mocked tools with real MCP tool integration ([b14f153](https://github.com/deslicer/mcp-for-splunk/commit/b14f153dadaba093bcc247cb5b67d79c6899b816))
* Resolve all tool parameter issues for FastMCP compatibility ([4b732cc](https://github.com/deslicer/mcp-for-splunk/commit/4b732cca2a8f27dfc651dd1d30553b8e2cd98b18))
* resolve circular import dependency between enhanced_config_extractor and server_new ([5012dbd](https://github.com/deslicer/mcp-for-splunk/commit/5012dbd6d0ff202e4ad510372a4c20800f88175b))
* resolve Collection object not callable error in list_triggered_alerts ([c405035](https://github.com/deslicer/mcp-for-splunk/commit/c405035c54efb4d1df5a9008255c94865901c61a))
* resolve FastMCP API compatibility issues and implement modular resources ([0c25945](https://github.com/deslicer/mcp-for-splunk/commit/0c259450384a4e503f5317558e650e315f81f1de))
* resolve FastMCP lifespan initialization error in Docker ([3c9327f](https://github.com/deslicer/mcp-for-splunk/commit/3c9327f2bbdd3edb9f3ee39fdec282edc4e9fe0a))
* resolve GetSplunkHealth instantiation and response parsing bugs ([dc7288a](https://github.com/deslicer/mcp-for-splunk/commit/dc7288af82fd5031868422e177ad4599fed0e1e5))
* Resolve Google Vertex AI schema validation error in hello_world tool ([642bf86](https://github.com/deslicer/mcp-for-splunk/commit/642bf8623f7f8a01c29fab8f933b7b6eb51a8f60))
* resolve JSON schema additionalProperties errors in dynamic agents ([6807047](https://github.com/deslicer/mcp-for-splunk/commit/6807047c252a21814bb00a4336d1e6dd39728a5f))
* resolve OpenAI Agents SDK Pydantic schema and time range issues ([6ef3af2](https://github.com/deslicer/mcp-for-splunk/commit/6ef3af2475d804d32e34ae6827701547674f0b52))
* resolve OpenAI Agents SDK span compatibility issues ([dd2f3fe](https://github.com/deslicer/mcp-for-splunk/commit/dd2f3fefe393b63e39284a50f24688faf02b169f))
* resolve OpenAI Agents SDK tracing and JSON schema validation issues ([668b238](https://github.com/deslicer/mcp-for-splunk/commit/668b23890610b399bdf844710d1150618ba89350))
* resolve remaining tracing issues and improve trace metadata ([b6659ce](https://github.com/deslicer/mcp-for-splunk/commit/b6659ce73718a7234f0613faa249b8545e1e7a46))
* resolve summarization tool data structure compatibility issues ([2b0d418](https://github.com/deslicer/mcp-for-splunk/commit/2b0d4186da8bec50862ca906f884a0b283babd11))
* resolve template resource loading errors ([6d8a561](https://github.com/deslicer/mcp-for-splunk/commit/6d8a561dcb19064f5eda5755090726bcb5c621c6))
* resolve URL encoding issue in configuration tool ([c4119f4](https://github.com/deslicer/mcp-for-splunk/commit/c4119f4572f096e1b9286edc1d31fbb580be0e1f))
* **resources:** register file-backed resource instances to preserve file_path; loader uses registry metadata fallback ([#9](https://github.com/deslicer/mcp-for-splunk/issues/9)) ([d8da25b](https://github.com/deslicer/mcp-for-splunk/commit/d8da25b9907c9cfcdfba09ae43becaa4d8a31179))
* **resources:** resolve Ruff findings; clean whitespace, reorder imports, proper exception chaining, and rename unused loop vars in embedded resources ([d4c9780](https://github.com/deslicer/mcp-for-splunk/commit/d4c978098a1ba078c2de2eda4f945629d2b3a39f))
* restore parameter support for prompts like mcp_overview, workflow_creation_guide, and tool_usage_guide ([7883dfe](https://github.com/deslicer/mcp-for-splunk/commit/7883dfe4ca9fbbb5fb93d4160ac9dc993d89c53c))
* **security:** correct gitleaks allowlist regex syntax ([edb8a3e](https://github.com/deslicer/mcp-for-splunk/commit/edb8a3e8edc697b113a7af5e8e3f69c7fe1c7797))
* Simplify hello_world tool to eliminate Google Vertex AI anyOf schema issues ([cc0408d](https://github.com/deslicer/mcp-for-splunk/commit/cc0408dce642e6954c85668e37cb8f52a97f8856))
* **tests:** stabilize tests for real Splunk data and CallToolResult; align health tool description; relax workflow progress assertions ([a4d73ea](https://github.com/deslicer/mcp-for-splunk/commit/a4d73ea022d80aa878ce7c27121082585aec2347))
* update metadata commands in server.py to include all indexes ([ddca781](https://github.com/deslicer/mcp-for-splunk/commit/ddca7813271b5a5a8140985552ba8c1ba5d254a1))
* Update Splunk documentation URLs to use help.splunk.com ([7a62c54](https://github.com/deslicer/mcp-for-splunk/commit/7a62c54b6e5eccb476b0390e020cdabb72537d60))
* Update test fixtures to use proper FastMCP patterns ([ff0b505](https://github.com/deslicer/mcp-for-splunk/commit/ff0b505f1d685c9415efb46b01cda0605123770d))
* update test to use existing mcp_overview prompt instead of non-existent troubleshoot_inputs ([e31d859](https://github.com/deslicer/mcp-for-splunk/commit/e31d85997d19ac7251a9e264fb5f54f2d9b5aedf))

### Documentation

* add comprehensive resources section to README ([f172b69](https://github.com/deslicer/mcp-for-splunk/commit/f172b69f1d64587e319021b46c30b8ef1449fba1))
* add comprehensive summary of tracing fixes ([ed52980](https://github.com/deslicer/mcp-for-splunk/commit/ed52980dbe76333b3a89330eb670e8a7da52c800))
* add comprehensive tracing implementation summary ([b061617](https://github.com/deslicer/mcp-for-splunk/commit/b0616172bb5eefc842e0f9eaeadea5ac7cee2be5))
* Add comprehensive Windows setup guide and update README links ([5c0b153](https://github.com/deslicer/mcp-for-splunk/commit/5c0b153dcc47f19229b124e7f756383c5a64395d))
* **docker:** clarify Splunk license requirement; comment out license mount in compose files; add notes in README and docs ([d4e14d9](https://github.com/deslicer/mcp-for-splunk/commit/d4e14d9701704d7e7cc020bcf4e56e8631a15242))
* finalize parallel execution implementation documentation ([904d5c7](https://github.com/deslicer/mcp-for-splunk/commit/904d5c70d014514b2d99c92efd7186275a6312e1))
* finalize parallel execution implementation with error resolution ([2cb79a1](https://github.com/deslicer/mcp-for-splunk/commit/2cb79a10e2996e8d4f29e2ef285f80644a3afe9a))
* mark parallel execution implementation as complete ([bb89ed6](https://github.com/deslicer/mcp-for-splunk/commit/bb89ed6d08b47d84a173399891d48114938dfb2b))
* normalize Python invocations to 'uv run' across guides and getting-started ([98f11f5](https://github.com/deslicer/mcp-for-splunk/commit/98f11f533eecd2f99de617550ed7510db80a9b45))
* **oss:** add LICENSE (Apache-2.0), NOTICE, CoC, SECURITY, CONTRIBUTING, templates; add license metadata ([dabf775](https://github.com/deslicer/mcp-for-splunk/commit/dabf775950003952aaac86f08dc9a6dc9b1c21d0))
* **readme:** add company logo to hero section ([255718b](https://github.com/deslicer/mcp-for-splunk/commit/255718b45448d482c1c9b1056e22e96f141e58ad))
* **readme:** add explicit HTML anchors for all ToC targets to ensure stable links with emoji headings ([1eb9ac2](https://github.com/deslicer/mcp-for-splunk/commit/1eb9ac2a9e529b2ad0b0ef94c39f3b2f4aab5c31))
* **readme:** add license badge and links to CONTRIBUTING, CoC, SECURITY, LICENSE ([ba5ca8b](https://github.com/deslicer/mcp-for-splunk/commit/ba5ca8b273d87b66c0d1043c7c79e79b2189d003))
* update plan.md to reflect completed testing work; refresh README quickstart and badges for stabilized test suite ([a1a694e](https://github.com/deslicer/mcp-for-splunk/commit/a1a694e2115357d03567dfe01d46a4e3d6a4d319))
* update README for modular architecture and add comprehensive documentation ([8c2712c](https://github.com/deslicer/mcp-for-splunk/commit/8c2712c4ed3f00e932c6bdbedb844575a6ae19d9))
* update READMEs to highlight improved contributor experience ([02a5d01](https://github.com/deslicer/mcp-for-splunk/commit/02a5d01cc3c243966ace6a2fe9d578b08866d36b))
* update refactoring summary with FastMCP API resolution ([2751efe](https://github.com/deslicer/mcp-for-splunk/commit/2751efecc84dcae73650564aeec3c75ebb56781e))
* **workflows:** consolidate workflow docs, add OpenAI prereqs, deprecate legacy agent guides; fix root README ToC and links ([a174368](https://github.com/deslicer/mcp-for-splunk/commit/a17436858b5159a15c70efce6a71fcbe21b76af7))
* **workflows:** update workflows guide and requirements tool to reflect JSON workflows + workflow_runner flow ([429a8db](https://github.com/deslicer/mcp-for-splunk/commit/429a8db628a4693c119703bc3e6cd65c8ce7a469))

## 0.1.0 (2025-08-20)

### Features

* add advanced multi-agent troubleshooting prompt with research-based patterns ([b5993ea](https://github.com/deslicer/mcp-for-splunk/commit/b5993ea17adf768f5bf699a097726343f803d29e))
* add client-provided Splunk configuration support ([237dbf7](https://github.com/deslicer/mcp-for-splunk/commit/237dbf7d9b1efd8cb983f44d298b79129f2e5594))
* add comprehensive advanced multi-agent prompt demo ([c58084b](https://github.com/deslicer/mcp-for-splunk/commit/c58084be17eecd454e19f554ed3a9f497bc32491))
* add comprehensive FastMCP client testing and fix workflow mapping ([02ac354](https://github.com/deslicer/mcp-for-splunk/commit/02ac3545fd0868fad3a2674021d1de462bee4ac2))
* Add comprehensive indexing performance troubleshooting prompt ([ec86611](https://github.com/deslicer/mcp-for-splunk/commit/ec86611c8149ddd505887bf83868e577515c3690))
* Add comprehensive parameter logging and validation to dynamic troubleshoot agent ([92e5987](https://github.com/deslicer/mcp-for-splunk/commit/92e5987a1a4af1d5e36bc0523fbc7c88eca78fa2))
* Add comprehensive prerequisites section and verification scripts ([ecce3ba](https://github.com/deslicer/mcp-for-splunk/commit/ecce3ba46288d314339d8e9b0139382ec7eb3419))
* add comprehensive progress reporting to dynamic agent tool calls ([b4f59b0](https://github.com/deslicer/mcp-for-splunk/commit/b4f59b000ec34ee7d79475b4a5a1ca041ea7195c))
* add comprehensive progress reporting to dynamic agents ([a69efff](https://github.com/deslicer/mcp-for-splunk/commit/a69efff3b17ce967d45c139a209667858aeb3b99))
* Add comprehensive progress reporting to Splunk triage agent ([c471ee4](https://github.com/deslicer/mcp-for-splunk/commit/c471ee474f410c96ca95d93231906f6df397809b))
* add comprehensive prompt system demo ([3172535](https://github.com/deslicer/mcp-for-splunk/commit/3172535507fe91473e5129a77529637df1bbe3f9))
* Add comprehensive saved search functionality tools ([8f601a5](https://github.com/deslicer/mcp-for-splunk/commit/8f601a5a4fec3f7129c40215333764a96c8f79be))
* Add comprehensive Splunk documentation resources ([5c78342](https://github.com/deslicer/mcp-for-splunk/commit/5c78342f3bd32036df8761fa134f8e73712596ed))
* Add comprehensive step-by-step summary to Splunk triage agent ([d465f6d](https://github.com/deslicer/mcp-for-splunk/commit/d465f6df6ccff84cede975c3c5088cf69672c1fe))
* add comprehensive test suite for MCP server ([6b61bf1](https://github.com/deslicer/mcp-for-splunk/commit/6b61bf1d1f4b73f201da3cabd12a52bf8b693aca))
* Add comprehensive transport mode testing script ([7c88146](https://github.com/deslicer/mcp-for-splunk/commit/7c8814655eea57d83827cfe375157a449765a151))
* Add comprehensive Windows support with PowerShell and batch scripts ([51e3d94](https://github.com/deslicer/mcp-for-splunk/commit/51e3d9474ea027bb7741ecf606b9e78e74d4cf21))
* add dynamic troubleshoot agent with direct coordinator routing ([fc0ae30](https://github.com/deslicer/mcp-for-splunk/commit/fc0ae30caeae925f5e6a52cd2e41928a84252145))
* add enhanced Docker hot reload with watch and module reloading ([2e87249](https://github.com/deslicer/mcp-for-splunk/commit/2e87249c6a0fd5b73710473f588e57ca134e1e3b))
* Add focus_sourcetype parameter to dynamic troubleshoot agent ([d478d01](https://github.com/deslicer/mcp-for-splunk/commit/d478d011447a8521eb40093713ac53d98efbbb41))
* add Splunk documentation resources with static cheat sheet and dynamic troubleshooting docs ([129ed91](https://github.com/deslicer/mcp-for-splunk/commit/129ed916fd5e605853e9dee7f5d521bb5f773a5d))
* Add Splunk documentation resources with version-aware LLM-optimized content ([0152f37](https://github.com/deslicer/mcp-for-splunk/commit/0152f37c935ace2374a8f9689954def6c75112a9))
* clean up agents directory and remove excess code ([46facb2](https://github.com/deslicer/mcp-for-splunk/commit/46facb20513b67798f7f04c11fe8fef9f77f0124))
* clean up generated SDK files and finalize alerts tool implementation ([3fefce5](https://github.com/deslicer/mcp-for-splunk/commit/3fefce52d64ae4025591283a66a2394e9a4808b9))
* Complete Client SDK Development with multi-language support ([697a619](https://github.com/deslicer/mcp-for-splunk/commit/697a61948bca2817e6a87d204978e06964891423))
* complete resource registration system with troubleshooting handler ([39c771d](https://github.com/deslicer/mcp-for-splunk/commit/39c771d4945c8c73f025fcacaa5d53c47b8f6163))
* comprehensive workflow building documentation and flowcharts ([0a51590](https://github.com/deslicer/mcp-for-splunk/commit/0a51590f2c3a53e8e682008def288f9cf87aec4d))
* create comprehensive test suite with FastMCP in-memory testing ([df2825a](https://github.com/deslicer/mcp-for-splunk/commit/df2825a66ffe06f044ccb1e57d0c0b5e29e29908))
* create list_workflows tool for comprehensive workflow discovery ([9ab4dc8](https://github.com/deslicer/mcp-for-splunk/commit/9ab4dc848fa86dca5c265bda59cb4c3a5e0c0685))
* enhance missing data workflow with complete 10-step analysis and switch to run_splunk_search ([c96bcd5](https://github.com/deslicer/mcp-for-splunk/commit/c96bcd5598dd509cc2c665654f863332df8ab8ad))
* enhance saved search and health tool descriptions with detailed parameter docs ([570aeef](https://github.com/deslicer/mcp-for-splunk/commit/570aeef609b37b62674422890bbe5ac9872eddfc))
* enhance tool descriptions and documentation ([7df342b](https://github.com/deslicer/mcp-for-splunk/commit/7df342b469435d75f0a8061d8a1d5d9d30d6f63e))
* enhance tool metadata descriptions with detailed parameter docs ([29cc1c7](https://github.com/deslicer/mcp-for-splunk/commit/29cc1c7699ca2d84b3ec455fc2d9c4800a9fc975))
* Enhanced Dynamic Troubleshoot Agent with Orchestration and Tracing ([7e5c9a9](https://github.com/deslicer/mcp-for-splunk/commit/7e5c9a92c0a0b3ce3644e0b623fb274bb1fdf849))
* fix register_all_resources to register all 6 documentation resources ([bb4051c](https://github.com/deslicer/mcp-for-splunk/commit/bb4051ccb9e81fee30798ff45ecc25206cc0ffa7))
* Fix resource names to use metadata instead of generic patterns ([8bf95e1](https://github.com/deslicer/mcp-for-splunk/commit/8bf95e11efab8b290b83fc4505f80cdc63084ffd))
* generate comprehensive API documentation with OpenAPI specification ([fde13c1](https://github.com/deslicer/mcp-for-splunk/commit/fde13c152d8e3ae2407e5ef818d9a44171ed06a9))
* implement comprehensive prompt system with troubleshoot_inputs workflow ([4cb4824](https://github.com/deslicer/mcp-for-splunk/commit/4cb4824d66d081c66f199216de36e0d60ae02694))
* implement comprehensive tracing for dynamic troubleshoot agent system ([75fd4c0](https://github.com/deslicer/mcp-for-splunk/commit/75fd4c00a59b0cb744c90f6e970a16973a93f917))
* implement dynamic micro-agents architecture ([2219238](https://github.com/deslicer/mcp-for-splunk/commit/2219238972b106a08f17c0f6283fb0fc60ec134a))
* implement fallback to environment variables for MCP resources ([c05d649](https://github.com/deslicer/mcp-for-splunk/commit/c05d649367b5c6dedfdde124ebbaa964e5eb9d63))
* implement handoff-based troubleshooting agent with comprehensive tracing ([e33c704](https://github.com/deslicer/mcp-for-splunk/commit/e33c704c8050958a0dbbfb247ca88d80d51d3d58))
* implement parallel agent execution system ([0b0fccb](https://github.com/deslicer/mcp-for-splunk/commit/0b0fccb11f164c3d18c881439d85198f829a037f))
* implement workflow builder process mode for finished workflows ([f3a4504](https://github.com/deslicer/mcp-for-splunk/commit/f3a4504734bdd48353ebf4719a6d1fbcd1267e0e))
* improve custom parameter collection in generate_tool.py ([b956a59](https://github.com/deslicer/mcp-for-splunk/commit/b956a59b1b4613016d301dc3e986694c455db4a5))
* Integrate 'me' tool into Splunk triage agent system ([1b8018a](https://github.com/deslicer/mcp-for-splunk/commit/1b8018aedc55fce664d7ed888352acc498ba9a05))
* integrate OpenAI Agents SDK into dynamic micro-agents for instruction following ([822e027](https://github.com/deslicer/mcp-for-splunk/commit/822e02724eedd88ac185403beefcfca200168037))
* integrate workflow tools with loader system ([947c6bb](https://github.com/deslicer/mcp-for-splunk/commit/947c6bb6c561c0604d5e96a9b760f77a49f6fee9))
* prompt system + header sessionization + http client scripts\n\n- Add Anthropic-aligned prompts (mcp_overview, workflow_creation_guide, tool_usage_guide) and register explicit wrappers\n- Prioritize per-request header config in check_splunk_available; fix None handling\n- Update list_indexes to use standard get_splunk_service path\n- Add HTTP and in-memory FastMCP scripts for header testing\n- Update tests to new prompts and Me metadata\n- CI workflow tweaks ([fd05c59](https://github.com/deslicer/mcp-for-splunk/commit/fd05c59b7ae095a714c015bc95b9d664f5ab7580))
* refactor health routes to modular template system ([390c08e](https://github.com/deslicer/mcp-for-splunk/commit/390c08e6ced3ff400bc1f512c63f0ae1601531a2))
* reorganize health monitoring tool to proper directory structure ([efcc63c](https://github.com/deslicer/mcp-for-splunk/commit/efcc63c84284f25ec216c52d41fa2045bcae7b5a))
* reorganize workflow tools to core system ([273d01a](https://github.com/deslicer/mcp-for-splunk/commit/273d01af1a8515333aeeb90702fee17b33754209))
* restructure resources directory to match tools pattern ([fcd874a](https://github.com/deslicer/mcp-for-splunk/commit/fcd874aefd3979121f12c0a6938dff91092f95b6))
* **server:** respect MCP_LOG_LEVEL env var for logging and uvicorn ([4b6d700](https://github.com/deslicer/mcp-for-splunk/commit/4b6d70042f2642a380829ac0b3a732ed0c7a7a6a))
* Transform monolithic MCP server into modular, community-friendly architecture ([db85012](https://github.com/deslicer/mcp-for-splunk/commit/db8501213f55a7cd0ae86e23a9ac915e5670de98))
* Update Splunk documentation URLs to use new help.splunk.com structure ([fa87e13](https://github.com/deslicer/mcp-for-splunk/commit/fa87e13ddc0c9746243a2f2d971e799badd4ba27))
* update test suite to use FastMCP in-memory testing patterns ([94671d5](https://github.com/deslicer/mcp-for-splunk/commit/94671d546ea3b23d04f58d506e19a0d4ff489316))
* update troubleshooting workflows and agent descriptions ([cee425f](https://github.com/deslicer/mcp-for-splunk/commit/cee425f0e018d5e4f40df288849c7138f0161a0f))
* upgrade Splunk SDK to v2.1.0 and improve code quality ([943e67b](https://github.com/deslicer/mcp-for-splunk/commit/943e67bfef47860a06e9ac6714a9059fba5fd971))

### Bug Fixes

* add comprehensive debugging and troubleshooting handler registration ([1c21b85](https://github.com/deslicer/mcp-for-splunk/commit/1c21b85324eb514e791d7ec0afad8364f90b10b7))
* Add missing METADATA attributes to Splunk documentation template resources ([85f1086](https://github.com/deslicer/mcp-for-splunk/commit/85f10869e34c757e0e6b1dd89a77e5005465979e))
* add parameter type validation and formatting in generate_tool.py ([6437b6b](https://github.com/deslicer/mcp-for-splunk/commit/6437b6bd38367868cf25bd250b7a54a0cb1e0375))
* Complete status determination improvements ([f328cc3](https://github.com/deslicer/mcp-for-splunk/commit/f328cc3e7da2d99f4518b1d03af483fe91dbc330))
* **compose:** add default for MCP_SERVER_PORT in mcp-server port mapping to avoid invalid :8001 when unset ([b23a9a9](https://github.com/deslicer/mcp-for-splunk/commit/b23a9a9b7d76910b835ae9ee85ccbee985cb75c7))
* **compose:** point Inspector to internal MCP server port 8001 for inter-container connectivity (dev and prod) ([48f1fbc](https://github.com/deslicer/mcp-for-splunk/commit/48f1fbc5244977f31e9a0e138751b151e391cefb))
* correct dynamic signature generation for number parameters ([01ce4ac](https://github.com/deslicer/mcp-for-splunk/commit/01ce4acbe9ca3b993fa7b9246ffc08ac499d1794))
* correct metadata command syntax in server.py for sourcetypes and sources ([ae635da](https://github.com/deslicer/mcp-for-splunk/commit/ae635daabc7a0c6277a6ce263ffb2c3b2b76edbc))
* correct stanza parameter initialization in GetConfigurationsParameters ([b254db7](https://github.com/deslicer/mcp-for-splunk/commit/b254db7f6ba552fb9672333d430300b4ac2de36d))
* correctly disable MCP Inspector when Node.js/npx not available (initialize $inspectorSupported=false) ([db1edf6](https://github.com/deslicer/mcp-for-splunk/commit/db1edf68c22f4b157d7a918875a29634a9e3f6b6))
* correctly disable MCP Inspector when Node.js/npx not available (initialize $inspectorSupported=false) ([07aa71a](https://github.com/deslicer/mcp-for-splunk/commit/07aa71ab8805e7ff3fec0f896fa1d4eec6a6f020))
* Enable automatic redirect following in HTTP client for documentation fetching ([1a155dc](https://github.com/deslicer/mcp-for-splunk/commit/1a155dc3bdb863db7112571906e5d1b46c15b620))
* enable contrib workflows in workflow_runner ([28e73a1](https://github.com/deslicer/mcp-for-splunk/commit/28e73a1339e5c167251ff887f424a1fa55fc2f93))
* Enhance build scripts with troubleshooting guidance and port detection ([b76ea60](https://github.com/deslicer/mcp-for-splunk/commit/b76ea60a4ea51e9d99ced9a9a40c8fd75ba30d43))
* Handle string messages in job search error handling ([0e4b66b](https://github.com/deslicer/mcp-for-splunk/commit/0e4b66b306c68272a8dd1e05d7331d542168140d))
* implement proper FastMCP 2.0 middleware for client configuration extraction ([61d6115](https://github.com/deslicer/mcp-for-splunk/commit/61d61157f2a8e0c6836ac733ec0c8de19cc1c60e))
* improve collection name validation in create_kvstore_collection ([4e1e731](https://github.com/deslicer/mcp-for-splunk/commit/4e1e731afb81783d6f9e1f9f609f67465013a5f9))
* Improve middleware HTTP header extraction and Docker env var handling ([7d50978](https://github.com/deslicer/mcp-for-splunk/commit/7d5097825cb8202f8fb9791ace66ba45ed641a54))
* improve multiline input UX in tool generator ([ad47fbc](https://github.com/deslicer/mcp-for-splunk/commit/ad47fbc521e0ad53230e5c8ef5b93e44f210ed19))
* Improve status determination logic and clean up parameter logging ([d27da32](https://github.com/deslicer/mcp-for-splunk/commit/d27da320ead429e90807cbbb62755039ef6bb0e2))
* Improve step summary parsing for OpenAI agents conversation format ([9d604ea](https://github.com/deslicer/mcp-for-splunk/commit/9d604eaa90be4dbb651ac3549191c7b42ee8c316))
* **py310:** support tomllib via tomli fallback in health route ([a5ddf09](https://github.com/deslicer/mcp-for-splunk/commit/a5ddf09303d2dbd87b4e3e99de862af72425ed03))
* remove accidentally committed duplicate splunk_connector.py ([0a003f5](https://github.com/deslicer/mcp-for-splunk/commit/0a003f579c10a2456bc8b5e926925361a38b4d37))
* Remove extra quotes from default time values in RunOneshotSearchParameters and RunSplunkSearchParameters ([f858377](https://github.com/deslicer/mcp-for-splunk/commit/f85837739d93d6ea65f7519af6d4c736d9216db5))
* Remove unreachable condition in format_version_for_help_url method ([28e0568](https://github.com/deslicer/mcp-for-splunk/commit/28e056873ea81bf1e6ecfa09ea6f1d6b4c059b0f))
* remove whitespace linting issues in loader.py ([6f81748](https://github.com/deslicer/mcp-for-splunk/commit/6f81748e8baec37d4c3ea2a2e2788cbea53deacf))
* Replace **kwargs with explicit parameters in ManageApps tool for FastMCP compatibility ([b6206d4](https://github.com/deslicer/mcp-for-splunk/commit/b6206d40c6a6e76145ba3ca7d864aff53800e256))
* replace mocked tools with real MCP tool integration ([b14f153](https://github.com/deslicer/mcp-for-splunk/commit/b14f153dadaba093bcc247cb5b67d79c6899b816))
* Resolve all tool parameter issues for FastMCP compatibility ([4b732cc](https://github.com/deslicer/mcp-for-splunk/commit/4b732cca2a8f27dfc651dd1d30553b8e2cd98b18))
* resolve circular import dependency between enhanced_config_extractor and server_new ([5012dbd](https://github.com/deslicer/mcp-for-splunk/commit/5012dbd6d0ff202e4ad510372a4c20800f88175b))
* resolve Collection object not callable error in list_triggered_alerts ([c405035](https://github.com/deslicer/mcp-for-splunk/commit/c405035c54efb4d1df5a9008255c94865901c61a))
* resolve FastMCP API compatibility issues and implement modular resources ([0c25945](https://github.com/deslicer/mcp-for-splunk/commit/0c259450384a4e503f5317558e650e315f81f1de))
* resolve FastMCP lifespan initialization error in Docker ([3c9327f](https://github.com/deslicer/mcp-for-splunk/commit/3c9327f2bbdd3edb9f3ee39fdec282edc4e9fe0a))
* resolve GetSplunkHealth instantiation and response parsing bugs ([dc7288a](https://github.com/deslicer/mcp-for-splunk/commit/dc7288af82fd5031868422e177ad4599fed0e1e5))
* Resolve Google Vertex AI schema validation error in hello_world tool ([642bf86](https://github.com/deslicer/mcp-for-splunk/commit/642bf8623f7f8a01c29fab8f933b7b6eb51a8f60))
* resolve JSON schema additionalProperties errors in dynamic agents ([6807047](https://github.com/deslicer/mcp-for-splunk/commit/6807047c252a21814bb00a4336d1e6dd39728a5f))
* resolve OpenAI Agents SDK Pydantic schema and time range issues ([6ef3af2](https://github.com/deslicer/mcp-for-splunk/commit/6ef3af2475d804d32e34ae6827701547674f0b52))
* resolve OpenAI Agents SDK span compatibility issues ([dd2f3fe](https://github.com/deslicer/mcp-for-splunk/commit/dd2f3fefe393b63e39284a50f24688faf02b169f))
* resolve OpenAI Agents SDK tracing and JSON schema validation issues ([668b238](https://github.com/deslicer/mcp-for-splunk/commit/668b23890610b399bdf844710d1150618ba89350))
* resolve remaining tracing issues and improve trace metadata ([b6659ce](https://github.com/deslicer/mcp-for-splunk/commit/b6659ce73718a7234f0613faa249b8545e1e7a46))
* resolve summarization tool data structure compatibility issues ([2b0d418](https://github.com/deslicer/mcp-for-splunk/commit/2b0d4186da8bec50862ca906f884a0b283babd11))
* resolve template resource loading errors ([6d8a561](https://github.com/deslicer/mcp-for-splunk/commit/6d8a561dcb19064f5eda5755090726bcb5c621c6))
* resolve URL encoding issue in configuration tool ([c4119f4](https://github.com/deslicer/mcp-for-splunk/commit/c4119f4572f096e1b9286edc1d31fbb580be0e1f))
* **resources:** register file-backed resource instances to preserve file_path; loader uses registry metadata fallback ([#9](https://github.com/deslicer/mcp-for-splunk/issues/9)) ([d8da25b](https://github.com/deslicer/mcp-for-splunk/commit/d8da25b9907c9cfcdfba09ae43becaa4d8a31179))
* **resources:** resolve Ruff findings; clean whitespace, reorder imports, proper exception chaining, and rename unused loop vars in embedded resources ([d4c9780](https://github.com/deslicer/mcp-for-splunk/commit/d4c978098a1ba078c2de2eda4f945629d2b3a39f))
* restore parameter support for prompts like mcp_overview, workflow_creation_guide, and tool_usage_guide ([7883dfe](https://github.com/deslicer/mcp-for-splunk/commit/7883dfe4ca9fbbb5fb93d4160ac9dc993d89c53c))
* **security:** correct gitleaks allowlist regex syntax ([edb8a3e](https://github.com/deslicer/mcp-for-splunk/commit/edb8a3e8edc697b113a7af5e8e3f69c7fe1c7797))
* Simplify hello_world tool to eliminate Google Vertex AI anyOf schema issues ([cc0408d](https://github.com/deslicer/mcp-for-splunk/commit/cc0408dce642e6954c85668e37cb8f52a97f8856))
* **tests:** stabilize tests for real Splunk data and CallToolResult; align health tool description; relax workflow progress assertions ([a4d73ea](https://github.com/deslicer/mcp-for-splunk/commit/a4d73ea022d80aa878ce7c27121082585aec2347))
* update metadata commands in server.py to include all indexes ([ddca781](https://github.com/deslicer/mcp-for-splunk/commit/ddca7813271b5a5a8140985552ba8c1ba5d254a1))
* Update Splunk documentation URLs to use help.splunk.com ([7a62c54](https://github.com/deslicer/mcp-for-splunk/commit/7a62c54b6e5eccb476b0390e020cdabb72537d60))
* Update test fixtures to use proper FastMCP patterns ([ff0b505](https://github.com/deslicer/mcp-for-splunk/commit/ff0b505f1d685c9415efb46b01cda0605123770d))
* update test to use existing mcp_overview prompt instead of non-existent troubleshoot_inputs ([e31d859](https://github.com/deslicer/mcp-for-splunk/commit/e31d85997d19ac7251a9e264fb5f54f2d9b5aedf))

### Documentation

* add comprehensive resources section to README ([f172b69](https://github.com/deslicer/mcp-for-splunk/commit/f172b69f1d64587e319021b46c30b8ef1449fba1))
* add comprehensive summary of tracing fixes ([ed52980](https://github.com/deslicer/mcp-for-splunk/commit/ed52980dbe76333b3a89330eb670e8a7da52c800))
* add comprehensive tracing implementation summary ([b061617](https://github.com/deslicer/mcp-for-splunk/commit/b0616172bb5eefc842e0f9eaeadea5ac7cee2be5))
* Add comprehensive Windows setup guide and update README links ([5c0b153](https://github.com/deslicer/mcp-for-splunk/commit/5c0b153dcc47f19229b124e7f756383c5a64395d))
* **docker:** clarify Splunk license requirement; comment out license mount in compose files; add notes in README and docs ([d4e14d9](https://github.com/deslicer/mcp-for-splunk/commit/d4e14d9701704d7e7cc020bcf4e56e8631a15242))
* finalize parallel execution implementation documentation ([904d5c7](https://github.com/deslicer/mcp-for-splunk/commit/904d5c70d014514b2d99c92efd7186275a6312e1))
* finalize parallel execution implementation with error resolution ([2cb79a1](https://github.com/deslicer/mcp-for-splunk/commit/2cb79a10e2996e8d4f29e2ef285f80644a3afe9a))
* mark parallel execution implementation as complete ([bb89ed6](https://github.com/deslicer/mcp-for-splunk/commit/bb89ed6d08b47d84a173399891d48114938dfb2b))
* normalize Python invocations to 'uv run' across guides and getting-started ([98f11f5](https://github.com/deslicer/mcp-for-splunk/commit/98f11f533eecd2f99de617550ed7510db80a9b45))
* **oss:** add LICENSE (Apache-2.0), NOTICE, CoC, SECURITY, CONTRIBUTING, templates; add license metadata ([dabf775](https://github.com/deslicer/mcp-for-splunk/commit/dabf775950003952aaac86f08dc9a6dc9b1c21d0))
* **readme:** add company logo to hero section ([255718b](https://github.com/deslicer/mcp-for-splunk/commit/255718b45448d482c1c9b1056e22e96f141e58ad))
* **readme:** add explicit HTML anchors for all ToC targets to ensure stable links with emoji headings ([1eb9ac2](https://github.com/deslicer/mcp-for-splunk/commit/1eb9ac2a9e529b2ad0b0ef94c39f3b2f4aab5c31))
* **readme:** add license badge and links to CONTRIBUTING, CoC, SECURITY, LICENSE ([ba5ca8b](https://github.com/deslicer/mcp-for-splunk/commit/ba5ca8b273d87b66c0d1043c7c79e79b2189d003))
* update plan.md to reflect completed testing work; refresh README quickstart and badges for stabilized test suite ([a1a694e](https://github.com/deslicer/mcp-for-splunk/commit/a1a694e2115357d03567dfe01d46a4e3d6a4d319))
* update README for modular architecture and add comprehensive documentation ([8c2712c](https://github.com/deslicer/mcp-for-splunk/commit/8c2712c4ed3f00e932c6bdbedb844575a6ae19d9))
* update READMEs to highlight improved contributor experience ([02a5d01](https://github.com/deslicer/mcp-for-splunk/commit/02a5d01cc3c243966ace6a2fe9d578b08866d36b))
* update refactoring summary with FastMCP API resolution ([2751efe](https://github.com/deslicer/mcp-for-splunk/commit/2751efecc84dcae73650564aeec3c75ebb56781e))
* **workflows:** consolidate workflow docs, add OpenAI prereqs, deprecate legacy agent guides; fix root README ToC and links ([a174368](https://github.com/deslicer/mcp-for-splunk/commit/a17436858b5159a15c70efce6a71fcbe21b76af7))
* **workflows:** update workflows guide and requirements tool to reflect JSON workflows + workflow_runner flow ([429a8db](https://github.com/deslicer/mcp-for-splunk/commit/429a8db628a4693c119703bc3e6cd65c8ce7a469))
