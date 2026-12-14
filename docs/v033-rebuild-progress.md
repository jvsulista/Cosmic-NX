# V0.33 rebuild progress — 38 of 108 ARM64 game units

Resumed the six preserved soft-TLS game objects. Compiled numbered partitions 4–35 (32 additional units) locally with devkitA64 GCC 15.2.0, -O1, -mtp=soft, Switch headers and four parallel workers. All completed successfully; validated ELF64 little-endian AArch64 relocatable headers.

Cumulative: 36/106 numbered partitions plus init/register = 38/108 (35.19%), 34,815,640 bytes. 70 numbered partitions remain (36–105). The original V0.32 objects were not used.

Partial relocatable link using target ld -r on all 38 objects succeeded: 14,663,208 bytes, valid AArch64 relocatable. nm -u: 14,227 undefined symbols including 13,837 sub_ references; expected unresolved references with incomplete partition set. __aarch64_read_tp remains an unresolved external pending final link to libnx. This is not a complete executable or a verified TLS fix on hardware.

CI at last check: host validation 49420752151 passed; runtime 49420752090 and renderer 49420752315 in progress. Final NRO pending. Keep invasive perfil_pilas.flag absent and do not retest V0.32. No proprietary game code or compiled objects committed.
