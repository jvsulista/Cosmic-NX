# Cosmic-NX — V0.10
Static recompilation project for Ben 10 Ultimate Alien: Cosmic Destruction (Xbox 360 to Nintendo Switch 1).
Not playable yet. Original game files, generated proprietary code and game binaries must stay local.

## Local workflow
1. Extract RAR volumes locally and locate the GOD .data folder.
2. Run `python tools/extract_game.py /path/to/backup.data --output game_root`.
3. Run `python tools/verify_xex.py game_root/default.xex`.
4. Run `python tools/inspect_imports.py game_root/default.xex`.
5. Install the pinned ReXGlue host compiler and run `python tools/prepare_codegen.py --game game_root --project ../CosmicNX-generated`.

Reference: https://github.com/jvsulista/Vilgax-NX . No title-specific addresses from Vilgax are reused.
See config/cosmic.json and docs/v010.md. Host CI builds SDK only, not a playable game.
