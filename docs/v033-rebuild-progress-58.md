# V0.33 rebuild progress — 58/108 ARM64 game units

Resumed the 38 previously compiled objects. Compiled partitions 36–55 (20 additional units), devkitA64 GCC, -O1, -mtp=soft, four workers, all succeeded. Verified ELF64 little-endian AArch64 relocatable headers. Cumulative 58/108 (53.70%), 51,250,464 bytes; 50 numbered partitions remain (56–105). Partial ld -r succeeded, 20,604,184 bytes, verified ARM64 relocatable.

CI runtime run 49420752090 and GPU run 49420752315 both completed successfully for efee805; host checks also passed. Downloaded new switch-link-libraries artifact 16822348963 and cosmic-gpu-libraries artifact 16823967811, verified ZIP CRC and archive listings locally. Final library ABI audit and full linking still pending. No new NRO, no Switch test, no proof of freeze fix. Keep perfil_pilas.flag absent. No proprietary objects committed.
