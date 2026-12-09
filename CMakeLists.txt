cmake_minimum_required(VERSION 3.21)
project(memories_host_tests LANGUAGES C)

# Portable host tests for the shared native runtime: save files, save states,
# the mod loader and guest memory. The game itself is built for the Switch by
# tools/switch/build.py; this tree never builds a PC executable.

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
include(CTest)
option(MEMORIES_SANITIZERS "Enable host address/undefined behavior checks" OFF)

add_library(memories_host_core STATIC
    src/pc/compat/gte.c
    src/pc/compat/pgxp.c
    src/pc/compat/libgs_ot.c
    src/pc/memory.c
    src/pc/mod_packets.c
    src/pc/render/packets.c
    src/pc/render/soft_gpu.c
    src/pc/render/texture_dump.c
    src/pc/rng.c
    src/game/rand_get_interval.c
    src/game/util_compare_s16.c)
target_include_directories(memories_host_core PUBLIC src)
# Only the game unit sees these aliases; host libc and the SDK keep their names.
set_source_files_properties(src/game/rand_get_interval.c PROPERTIES
    COMPILE_DEFINITIONS "rand=Memories_Rand;srand=Memories_Srand")
if(MSVC)
    target_compile_options(memories_host_core PRIVATE /W4 /WX)
else()
    target_compile_options(memories_host_core PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(MEMORIES_SANITIZERS)
    if(MSVC)
        message(FATAL_ERROR "Use GCC or Clang for MEMORIES_SANITIZERS")
    endif()
    target_compile_options(memories_host_core PUBLIC -fsanitize=address,undefined -fno-omit-frame-pointer)
    target_link_options(memories_host_core PUBLIC -fsanitize=address,undefined)
endif()

if(BUILD_TESTING)
    function(memories_host_test name)
        add_executable(memories_host_${name}_test ${ARGN})
        target_include_directories(memories_host_${name}_test PRIVATE src tests/host)
        if(NOT MSVC)
            target_compile_options(memories_host_${name}_test PRIVATE -Wall -Wextra -Wpedantic -Werror)
        endif()
        if(MEMORIES_SANITIZERS)
            target_compile_options(memories_host_${name}_test PRIVATE -fsanitize=address,undefined -fno-omit-frame-pointer)
            target_link_options(memories_host_${name}_test PRIVATE -fsanitize=address,undefined)
        endif()
        add_test(NAME host_${name} COMMAND memories_host_${name}_test)
    endfunction()

    # Guest memory, packets, the software GPU and the RNG.
    add_executable(memories_host_core_test tests/host/core_test.c)
    target_link_libraries(memories_host_core_test PRIVATE memories_host_core)
    add_test(NAME host_core COMMAND memories_host_core_test)

    # The frame-interval histogram behind MEMORIES_TRACE=frames' percentiles.
    memories_host_test(frame_histogram tests/host/frame_histogram_test.c)

    # Save files and menus.
    memories_host_test(save_slots
        tests/host/save_slots_test.c src/pc/saves/save_slots.c src/pc/platform/paths.c)
    memories_host_test(save_menu
        tests/host/save_menu_test.c src/pc/saves/save_menu.c src/pc/saves/save_slots.c
        src/pc/platform/paths.c)

    # Save-state chunks, remapping and the translated-build symbol table.
    memories_host_test(state_io tests/host/state_io_test.c src/pc/guest/state_io.c)
    memories_host_test(state_remap tests/host/state_remap_test.c src/pc/guest/state_remap.c)
    memories_host_test(state_symbols
        tests/host/translated_state_symbols_test.c src/pc/guest/translated_state_symbols.c)

    # The mod loader and its JSON manifests.
    set(MOD_TEST_SOURCES
        src/pc/platform/loading.c src/pc/mods/mods.c src/pc/mods/manager.c
        src/pc/mods/overlap.c src/pc/mods/events.c src/pc/mods/hooks.c
        src/pc/mods/mod_libc.c src/pc/mods/object_loader.c src/pc/mods/json.c
        src/pc/mods/mod_budget.c
        src/pc/guest/branch_thunks.c src/pc/mod_packets.c src/pc/mods/model_rows.c
        src/pc/guest/sha256.c src/pc/platform/paths.c src/pc/platform/settings.c)
    find_package(Threads REQUIRED)
    find_package(PNG REQUIRED)
    add_executable(memories_host_mods_test tests/host/mods_test.c ${MOD_TEST_SOURCES})
    target_include_directories(memories_host_mods_test PRIVATE src tests/host)
    target_link_libraries(memories_host_mods_test PRIVATE m Threads::Threads PNG::PNG)
    if(NOT MSVC)
        target_compile_options(memories_host_mods_test PRIVATE -Wall -Wextra -Wpedantic -Werror)
    endif()
    add_test(NAME host_mods COMMAND memories_host_mods_test)

    memories_host_test(json tests/host/json_test.c src/pc/mods/json.c)

    # The port-only rule that carries a fusion's or ritual's origin through
    # the card staging in Duel_SetupCardRecord.
    memories_host_test(duel_card_origin tests/host/duel_card_origin_test.c)
    target_compile_definitions(memories_host_duel_card_origin_test PRIVATE MEMORIES_PC)

    # The guardian star helper's marks (stars.h, notes/guardian-star-helper.md).
    memories_host_test(stars_marks
        tests/host/stars_marks_test.c src/pc/cards/stars_marks.c)

    # Shared-runtime tests imported with the 2026-12-08 upstream sync.
    # Desktop-only tests (box art, the card-art cache, Android's replay list,
    # the replay remote) stay out: the Switch has no such surface.
    memories_host_test(state_pages
        tests/host/state_pages_test.c src/pc/guest/state_pages.c)
    memories_host_test(mod_budget
        tests/host/mod_budget_test.c src/pc/mods/mod_budget.c)
    memories_host_test(json_oom tests/host/json_oom_test.c)
    memories_host_test(update_version
        tests/host/update_version_test.c src/pc/platform/update.c src/pc/mods/json.c)

    add_executable(memories_host_mods_refused_test
        tests/host/mods_refused_test.c ${MOD_TEST_SOURCES})
    target_include_directories(memories_host_mods_refused_test PRIVATE src tests/host)
    target_compile_definitions(memories_host_mods_refused_test PRIVATE MEMORIES_PC)
    target_link_libraries(memories_host_mods_refused_test PRIVATE m Threads::Threads PNG::PNG)
    if(NOT MSVC)
        target_compile_options(memories_host_mods_refused_test PRIVATE -Wall -Wextra -Wpedantic -Werror)
    endif()
    foreach(refusal budget replay-budget restart replay unwritable)
        add_test(NAME host_mods_refused_${refusal}
            COMMAND memories_host_mods_refused_test ${refusal})
    endforeach()

    # A replay's checkpoints: the budget, the thinning and the way out of a
    # store that runs out of memory.
    memories_host_test(replay_seek
        tests/host/replay_seek_test.c src/pc/debug/replay_seek.c
        src/pc/debug/replay_folders.c src/pc/guest/state_pages.c)
    target_link_libraries(memories_host_replay_seek_test PRIVATE Threads::Threads)

    # Issues #567 and #573: a mod's globals, and the blocks only a static holds,
    # across a state from another process.
    memories_host_test(state_mod_globals
        tests/host/state_mod_globals_test.c
        src/pc/guest/translated_state_memory.c src/pc/guest/translated_state_symbols.c
        src/pc/guest/translated_runtime.c src/pc/guest/state_io.c src/pc/memory.c)
    target_compile_definitions(memories_host_state_mod_globals_test PRIVATE _DEFAULT_SOURCE)
    target_link_libraries(memories_host_state_mod_globals_test PRIVATE Threads::Threads)

    memories_host_test(state_host_heap
        tests/host/state_host_heap_test.c
        src/pc/guest/translated_state_memory.c src/pc/guest/translated_state_symbols.c
        src/pc/guest/translated_runtime.c src/pc/guest/state_io.c src/pc/memory.c)
    target_compile_definitions(memories_host_state_host_heap_test PRIVATE _DEFAULT_SOURCE)
    target_link_libraries(memories_host_state_host_heap_test PRIVATE Threads::Threads)

    memories_host_test(translated_forbid
        tests/host/translated_forbid_test.c
        src/pc/guest/translated_runtime.c src/pc/guest/translated_alloc.c src/pc/memory.c)
    target_compile_definitions(memories_host_translated_forbid_test
        PRIVATE _DEFAULT_SOURCE MEMORIES_TEST_HOOKS)
    target_link_libraries(memories_host_translated_forbid_test PRIVATE Threads::Threads)

    # The SPU's reverb against psx-spx's presets and golden responses; -fwrapv
    # as the game builds, and the psyq header is Shift-JIS.
    memories_host_test(spu_reverb
        tests/host/spu_reverb_test.c src/pc/audio/spu.c src/pc/audio/spu_reverb.c
        src/pc/sdk/libspu.c src/pc/guest/sha256.c)
    target_compile_definitions(memories_host_spu_reverb_test PRIVATE _POSIX_C_SOURCE=200809L)
    if(NOT MSVC)
        target_compile_options(memories_host_spu_reverb_test PRIVATE -O2 -fwrapv -Wno-invalid-utf8)
    endif()
    target_link_libraries(memories_host_spu_reverb_test PRIVATE Threads::Threads)
endif()
