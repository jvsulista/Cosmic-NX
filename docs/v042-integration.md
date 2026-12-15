# V0.42 — offline integrated GPU tracing

Reopened the actual V0.41 boot log: eight IssueDraw calls returned true, last line 22:23:50.500 is a successful shader file open. No guest copy/swap marker or timeout marker. The full console freeze remains unexplained.

Local files recovered: 108 fPIE soft-TLS game objects, 10 startup objects, the V0.41 CI's 14 static libraries, and both V0.42 trace objects. Copied libcosmic_gpu.a and removed nucleo.cpp.obj and dibujos.cpp.obj, linked replacements directly with the V0.41 library set, whole-archive runtime, Switch specs and SDK wrappers. Link exit 0; ELF size 47,014,720 bytes; SHA256 5d621b51285ec581606c8bff89917c77a9d5c7850ef5e0338483fa9c5bc8f0a5. Target nm -u empty. Map contains both replacement objects. Draw entry/record completion/submit-return strings and both existing guard strings each appear once. This is a successful offline integration, not proof of a working boot or GPU fix. No NRO distributed or hardware test requested.

CI runtime and GPU workflows now apply the trace patch after both prerequisite guards, with a separate git apply --check and a trigger for the trace patch. CI results pending. Diagnostics still cannot bound driver calls which never return; repeated hardware freezes warrant keeping the candidate offline. No proprietary objects, game binary or assets committed.
