# Repository Guidelines

## Project Structure & Module Organization
Home Assistant logic lives in `custom_components/virtual`, mirroring the platform split (`binary_sensor.py`, `light.py`, `config_flow.py`, etc.) while shared helpers sit in `const.py`, `cfg.py`, and `entity.py`. Assets such as icons belong in `images/`, long-form docs remain in `README.md` and `info.md`, and version notes stay in `changelog`. Use the `install` script to copy the component into a Home Assistant `/config`, and extend localization strings under `custom_components/virtual/translations` whenever user-visible text changes.

## Build, Test, and Development Commands
Dry-run deployment with `./install /path/to/config`; add `go` (`./install go /path/to/config`) to actually sync files. Validate manifests locally via `python3 -m script.hassfest` if you have the Home Assistant core toolchain checked out. Run `hass --script check_config --config /path/to/config` after each change, then start a dev instance using `python3 -m homeassistant --config /path/to/config --debug` so you can exercise config flows, services, and individual entities.

## Coding Style & Naming Conventions
Stick to Home Assistant norms: 4-space indentation, type-hinted async functions (`async_setup_entry`, `async_unload_entry`), and constants defined in `const.py` using uppercase snake case. Prefer f-strings, guard clauses, and Home Assistant helper utilities (`verify_domain_control`, `ConfigEntry`, `HomeAssistant`) over custom plumbing. Entity IDs should stay under `virtual.<descriptor>`, config keys belong in `cfg.py`, and translation keys must match the JSON hierarchy inside `translations/`.

## Testing Guidelines
There is no dedicated `tests/` tree, so rely on manual verification inside a local Home Assistant profile. Keep a minimal `/config` containing `virtual.yaml`, reload the integration, and toggle every platform you touched (switch, sensor, cover, etc.) through Developer Tools or automations. Capture logs at the `virtual` logger level when reporting regressions, and include reproduction YAML snippets in PR descriptions for reviewer parity.

## Commit & Pull Request Guidelines
History favors short, imperative commit subjects that cite the tracking issue or PR, e.g. `Fix deprecated warnings (#170)`. Update `changelog` whenever behavior shifts and include screenshots when UI copy or icons change. Pull requests should link related issues, summarize testing performed (`hassfest`, `check_config`, live HA run), and call out breaking changes or migration steps.

## Security & Configuration Tips
Never check real `/config`, tokens, or cloud endpoints into the repo; demonstrate features with redacted examples only. Store secrets in your personal `secrets.yaml`, and scrub device IDs from logs before attaching them to issues. Validate all user input through `voluptuous` schemas (see `cfg.py`) so malicious values cannot leak into Home Assistant core processes.
