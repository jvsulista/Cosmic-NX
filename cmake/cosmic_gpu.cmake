# Include after the pinned SDK has been added by the consumer.
function(cosmic_add_gpu target source_dir)
    if(NOT REXGLUE_PLATFORM_SWITCH OR NOT REXGLUE_SWITCH_DEKO3D)
        message(FATAL_ERROR "Cosmic GPU requires the Switch deko3d build")
    endif()
    if(NOT REXSDK_DIR)
        message(FATAL_ERROR "Set REXSDK_DIR to the pinned SDK source")
    endif()
    # XenosRecomp GLSL implementation and raw-microcode adapter from pinned xbox360-nx.
    if(NOT COSMIC_XENOS_DIR OR NOT EXISTS "${COSMIC_XENOS_DIR}/halo3/src/halo3_traductor.cpp")
        message(FATAL_ERROR "Set COSMIC_XENOS_DIR to the pinned xbox360-nx source checkout (see docs/v018.md)")
    endif()
    set(prelude "${COSMIC_XENOS_DIR}/shaders/XenosRecomp/shader_common.glsl")
    file(READ "${prelude}" COSMIC_PRELUDE)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${prelude}")
    file(CONFIGURE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/cosmic-translator/halo3_preludio_glsl.h"
        CONTENT "#pragma once\ninline constexpr char kPreludioGlsl[] = R\"preludio(@COSMIC_PRELUDE@)preludio\";\n" @ONLY)
    target_sources(${target} PRIVATE "${COSMIC_XENOS_DIR}/halo3/src/halo3_traductor.cpp")
    target_include_directories(${target} PRIVATE
        "${COSMIC_XENOS_DIR}/halo3/src"
        "${CMAKE_CURRENT_BINARY_DIR}/cosmic-translator"
        "${REXSDK_DIR}/thirdparty/xxHash")
    target_sources(${target} PRIVATE "${source_dir}/cosmic_gpu.cpp")
    target_include_directories(${target} PRIVATE
        "${source_dir}"
        "${REXSDK_DIR}/thirdparty/imgui"
        "${REXSDK_DIR}/switch_compat")
    target_link_libraries(${target} PRIVATE rex::runtime rexgpu-xenos rex::switch_gpu)
    rexglue_switch_add_deko3d(${target})
endfunction()
