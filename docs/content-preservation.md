# Content-preserving update policy (V0.51 and later)

Keep the complete original game data, including missions, enemies, bosses, transformations, scripts, shaders, videos, voices and music. Do not modify or omit resources to bypass a boot problem. Keep saves and original game_root untouched when replacing the NRO/config. Discarding invisible GPU draws must follow actual Xenos semantics, not a game-specific content bypass. A rendering path that ignores visible effects is not an acceptable gameplay fix.

Local verification: opened full V0.43 private checkpoint, checked ZIP CRC, all 108 ELF64 little-endian AArch64 relocatable object headers, manifest sizes and SHA256 values; zero mismatches. Inspected actual V0.43, V0.44 and V0.45 update ZIPs: each contains exactly Cosmic-NX.nro and cosmicnx.toml, valid NRO0 signature and CRC. This proves the packages do not include replacement game assets; it does not prove the installed SD game_root is complete or every scene renders. No mounted extracted game_root in current session.

New local-only read-only guard: tools/content_guard.py. Run with Python 3.11+:
- Snapshot a known complete original dump: python tools/content_guard.py snapshot /path/to/game_root /private/original-content.json
- Check after an update: python tools/content_guard.py verify /path/to/game_root /private/original-content.json
- Before distribution: python tools/content_guard.py update /path/to/update.zip

Manifest belongs outside game_root and remains local. Snapshot validates the supported XEX hash and records all files, but cannot independently establish completeness of the original dump. The update check is a packaging preflight, not runtime sandboxing or proof of gameplay compatibility. The helper never deletes or writes any game resource.

Actual local tests: 11 checks passed (unchanged, modified, missing, added, symlink rejection, three actual prior update ZIPs, and rejection of synthetic resource-overwrite, duplicate-entry and invalid-NRO packages). Tested helper functions, not full CLI against a complete extracted game. V0.49 and V0.50 host/runtime/renderer CI all passed; V0.51 runtime/renderer pending at first check. No new NRO generated in this turn. Freeze remains unresolved.
