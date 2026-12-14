# V0.20 preparation (not a completed game codegen milestone)
Host compiler and host validation passed runs 49385343405 and 49385343410.
Local XEX SHA-256 rechecked against the title profile.
Local inventory: 453 .psc, 453 .vsc, 209 .xbx, 95 .ddf, 51 .fsb, 26 .wmv, 9 .fev. Sample shader headers 102a1100 and 102a1101, sample FSB4. Format semantics not yet verified.
Ported renderer bridge and public dependency workflows from Vilgax-NX; no Vilgax guest function addresses or binary patches intentionally imported. Review renderer for remaining title-specific assumptions before game linking.
DevkitA64 build tool discovers source units rather than requiring 119. Runtime/GPU CI must pass. Game codegen, GPU integration with generated app, full link and device tests remain pending. Keep proprietary resources and generated code local.
