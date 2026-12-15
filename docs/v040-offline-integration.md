# V0.40 offline integration

The original V0.32 NRO was verified again (SHA-256 949e0f800d40fbe46f24d74daa9d6e18d6e866b8110ff703ad5371be44b897c6). The exact old intermediate objects/link map are not available in the local reconstruction directory. Do not claim to have relinked the byte-identical V0.32 baseline.

Integrated the previously compiled native fence guard (nucleo.o) and guest WAIT_REG_MEM guard (command_processor.o) into the V0.33 soft-TLS object set for offline link verification. Removed only nucleo.cpp.obj from a copy of libcosmic_gpu.a and command_processor.cpp.obj from a copy of librexgpu-xenos.a. Reused all 108 game objects, 10 startup/UI objects, remaining original V0.33 libraries, and Switch linker specs and wrappers. Did not recompile game units.

Final ELF link exit 0, ELF64 little-endian AArch64 ET_DYN, 47013936 bytes, SHA256 214471d09a878222071ae6b700d1aa9d97bec7bbd7bae776be7725157d8e6b4b. nm -u empty; linker map confirms both replacement objects loaded; both timeout diagnostic literals appear exactly once. This demonstrates integration, not boot or rendering correctness. V0.33 startup regressions are unresolved in this offline candidate. No new NRO distributed, no hardware test; repeated hard freezes make another unvalidated hardware trial inappropriate. V0.32 remains the behavioral reference. No proprietary objects or binaries committed.
