# SAUD System UI -- build extension (ps3recomp templates/project cmake/PortExtensions.cmake).
#
# Opt-in. Nothing here is compiled unless BOTH are given on the cmake command line:
#
#   -DPORT_EXTENSIONS=<this file>   -DSAUD_SYSTEM_UI=ON      (or =1)
#
# Without them the game build is byte-for-byte the build it was before: this file only adds its own
# object library to the game target; it changes no compile flag, include directory or definition of
# any other translation unit (the lifted PPU code, stubs.cpp and the SAUD runtime layer are untouched).
#
# At run time the exe built with it can still switch the whole module off with SAUD_SYSTEM_UI=0.
if(NOT SAUD_SYSTEM_UI)
    message(STATUS "SAUD System UI: off (configure with -DSAUD_SYSTEM_UI=ON to build it in)")
    return()
endif()

set(SAUD_SYSUI_DIR "${CMAKE_CURRENT_LIST_DIR}")
set(SAUD_SYSUI_SOURCES
    "${SAUD_SYSUI_DIR}/src/sysui_core.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_hle.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_ui.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_draw.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_settings.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_platform.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_saves.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_trophy.cpp"
    "${SAUD_SYSUI_DIR}/src/sysui_logic.cpp"
)
foreach(f IN LISTS SAUD_SYSUI_SOURCES)
    if(NOT EXISTS "${f}")
        message(FATAL_ERROR "SAUD System UI: missing source ${f}")
    endif()
endforeach()

# Its own object library: own flags, and every object is linked (the static registration in
# sysui_core.cpp would be dropped from a static library because nothing references it).
add_library(saud_system_ui OBJECT ${SAUD_SYSUI_SOURCES})
target_include_directories(saud_system_ui PRIVATE
    "${SAUD_SYSUI_DIR}/src"
    "${CMAKE_CURRENT_SOURCE_DIR}"                 # port_extension.h of the game project
    "${PS3RECOMP_DIR}/include"
    "${PS3RECOMP_DIR}/runtime/ppu")
target_compile_definitions(saud_system_ui PRIVATE
    SAUD_SYSTEM_UI=1 UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN _CRT_SECURE_NO_WARNINGS)
if(MSVC)
    target_compile_options(saud_system_ui PRIVATE /W3 /EHsc /utf-8)
endif()

target_sources(${PORT_TARGET} PRIVATE $<TARGET_OBJECTS:saud_system_ui>)
target_link_libraries(${PORT_TARGET} PRIVATE
    user32 gdi32 msimg32 ole32 oleaut32 uuid windowscodecs shell32 dwmapi shcore)
message(STATUS "SAUD System UI: ON (${PORT_TARGET}; switch off at run time with SAUD_SYSTEM_UI=0)")
