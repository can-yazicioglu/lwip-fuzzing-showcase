# Build the lwIP fuzzing harness against one lwIP tree.
#
# Configure once per tree, in separate build directories:
#   cmake -S . -B build/upstream -DLWIP_FLAVOR=upstream
#   cmake -S . -B build/master   -DLWIP_FLAVOR=master
#   cmake -S . -B build/nxp      -DLWIP_FLAVOR=nxp
# scripts/build.sh does exactly this.
#
# Targets per tree:
#   fuzz_lwip   libFuzzer + AddressSanitizer + UndefinedBehaviorSanitizer
#   repro_lwip  the same sanitizers without libFuzzer (standalone main), for
#               replaying crashes on a build that has no fuzzer runtime
#   cov_lwip    source-based coverage (llvm-cov), no sanitizers
#   msan_lwip   libFuzzer + MemorySanitizer, only with -DFUZZ_ENABLE_MSAN=ON
#   selftest_*  deliberately broken test-only variants, only with
#               -DFUZZ_SELFTEST=ON (scripts/selftest.sh)
#
# With -DFUZZ_OSS_FUZZ=ON only fuzz_lwip and fuzz_lwip_igmp are built, with
# the compiler, flags and fuzzing engine that OSS-Fuzz or ClusterFuzzLite
# put in the environment (oss-fuzz/build.sh).
cmake_minimum_required(VERSION 3.20)
project(lwip_fuzzing C)

if(NOT CMAKE_C_COMPILER_ID MATCHES "Clang")
  message(FATAL_ERROR "This project needs clang (libFuzzer and #pragma clang section). Configure with -DCMAKE_C_COMPILER=clang.")
endif()

set(LWIP_FLAVOR "upstream" CACHE STRING "Which lwIP tree to build: upstream (2.2.1), master or nxp")
set_property(CACHE LWIP_FLAVOR PROPERTY STRINGS upstream master nxp)
option(FUZZ_ENABLE_MSAN "Also build the MemorySanitizer fuzzer" OFF)
option(FUZZ_SELFTEST "Also build the test-only variants that scripts/selftest.sh uses" OFF)
option(FUZZ_OSS_FUZZ "Build only the fuzzers, with the compiler, flags and fuzzing engine of OSS-Fuzz's environment" OFF)

set(LWIP_DIR "${CMAKE_SOURCE_DIR}/third_party/lwip-${LWIP_FLAVOR}")
if(NOT EXISTS "${LWIP_DIR}/src/core/init.c")
  message(FATAL_ERROR "${LWIP_DIR} is missing. Run scripts/fetch_third_party.sh first.")
endif()

# The lwIP sources the harness needs. Listed by hand instead of including
# lwIP's own Filelists.cmake: third-party build scripts are not executed,
# and this list documents exactly what is compiled. All three trees have
# the same file names.
set(LWIP_SOURCES
  src/core/init.c src/core/def.c src/core/dns.c src/core/inet_chksum.c
  src/core/ip.c src/core/mem.c src/core/memp.c src/core/netif.c
  src/core/pbuf.c src/core/raw.c src/core/stats.c src/core/sys.c
  src/core/tcp.c src/core/tcp_in.c src/core/tcp_out.c src/core/timeouts.c
  src/core/udp.c
  src/core/ipv4/acd.c src/core/ipv4/autoip.c src/core/ipv4/dhcp.c
  src/core/ipv4/etharp.c src/core/ipv4/icmp.c src/core/ipv4/igmp.c
  src/core/ipv4/ip4_frag.c src/core/ipv4/ip4.c src/core/ipv4/ip4_addr.c
  src/core/ipv6/dhcp6.c src/core/ipv6/ethip6.c src/core/ipv6/icmp6.c
  src/core/ipv6/inet6.c src/core/ipv6/ip6.c src/core/ipv6/ip6_addr.c
  src/core/ipv6/ip6_frag.c src/core/ipv6/mld6.c src/core/ipv6/nd6.c
  src/netif/ethernet.c
  src/apps/mdns/mdns.c src/apps/mdns/mdns_out.c src/apps/mdns/mdns_domain.c
)
list(TRANSFORM LWIP_SOURCES PREPEND "${LWIP_DIR}/")

set(SECTIONS_HEADER "${CMAKE_SOURCE_DIR}/src/config/fuzz_sections.h")
set(COMMON_INCLUDES
  "${CMAKE_SOURCE_DIR}/src/config"
  "${CMAKE_SOURCE_DIR}/src/port/include"
  "${CMAKE_SOURCE_DIR}/src/harness"
  "${LWIP_DIR}/src/include"
)
if(LWIP_FLAVOR STREQUAL "nxp")
  set(FLAVOR_DEFINES FUZZ_LWIP_NXP=1)
else()
  set(FLAVOR_DEFINES FUZZ_LWIP_NXP=0)
endif()

# Strict warnings, as errors, for code written in this repository only.
set(OWN_WARNINGS -Wall -Wextra -Werror)

# add_variant(<name> <compile flags> <link flags> <main source or "">)
# Builds lwIP and the harness with one set of instrumentation flags.
function(add_variant name cflags lflags main_src)
  # lwIP itself: third-party code, so no -Werror. Every file gets the
  # snapshot section pragma.
  add_library(${name}_lwip OBJECT ${LWIP_SOURCES})
  target_include_directories(${name}_lwip PRIVATE ${COMMON_INCLUDES})
  target_compile_definitions(${name}_lwip PRIVATE ${FLAVOR_DEFINES})
  target_compile_options(${name}_lwip PRIVATE ${cflags} -include "${SECTIONS_HEADER}")

  # Harness state shared with lwIP: our code, but inside the snapshot.
  add_library(${name}_state OBJECT src/harness/fuzz_state.c)
  target_include_directories(${name}_state PRIVATE ${COMMON_INCLUDES})
  target_compile_definitions(${name}_state PRIVATE ${FLAVOR_DEFINES})
  target_compile_options(${name}_state PRIVATE ${cflags} ${OWN_WARNINGS} -include "${SECTIONS_HEADER}")

  set(harness_sources src/harness/fuzz_lwip.c src/harness/fuzz_port.c src/harness/snapshot.c)
  if(main_src)
    list(APPEND harness_sources ${main_src})
  endif()
  add_executable(${name} ${harness_sources} $<TARGET_OBJECTS:${name}_lwip> $<TARGET_OBJECTS:${name}_state>)
  target_include_directories(${name} PRIVATE ${COMMON_INCLUDES})
  target_compile_definitions(${name} PRIVATE ${FLAVOR_DEFINES})
  target_compile_options(${name} PRIVATE ${cflags} ${OWN_WARNINGS})
  target_link_options(${name} PRIVATE ${lflags})
endfunction()

set(BASE_FLAGS -g -O1 -fno-omit-frame-pointer)
# UBSan must abort on the first report, otherwise libFuzzer would not see it.
set(ASAN_UBSAN address,undefined)
set(NO_RECOVER -fno-sanitize-recover=all)
# UBSan checks turned off in single lwIP functions, for undefined behaviour
# triaged as not a memory-safety issue. The file explains each entry.
set(UBSAN_IGNORELIST "-fsanitize-ignorelist=${CMAKE_SOURCE_DIR}/src/config/ubsan_ignorelist.txt")

if(FUZZ_OSS_FUZZ)
  # OSS-Fuzz and ClusterFuzzLite choose the sanitizer and the coverage
  # instrumentation. They pass them in CFLAGS and CXXFLAGS, which CMake reads
  # into CMAKE_C_FLAGS and CMAKE_CXX_FLAGS when the build is configured, and
  # name the fuzzing engine in LIB_FUZZING_ENGINE. libFuzzer is C++, so the
  # fuzzers link with the C++ compiler. -Werror is left out, because their
  # compiler is newer than the one this project pins and may warn about more.
  if(NOT DEFINED ENV{LIB_FUZZING_ENGINE})
    message(FATAL_ERROR "FUZZ_OSS_FUZZ needs LIB_FUZZING_ENGINE in the environment, as OSS-Fuzz sets it.")
  endif()
  enable_language(CXX)
  separate_arguments(FUZZING_ENGINE UNIX_COMMAND "$ENV{LIB_FUZZING_ENGINE}")
  set(OWN_WARNINGS -Wall -Wextra)
  add_variant(fuzz_lwip "${UBSAN_IGNORELIST}" "${FUZZING_ENGINE}" "")
  # The custom mutator gets no coverage instrumentation, as in the project's
  # own build, so the fuzzer's feedback comes from the code under test only.
  add_library(igmp_mutator OBJECT src/harness/mutator_igmp.c)
  target_include_directories(igmp_mutator PRIVATE ${COMMON_INCLUDES})
  target_compile_options(igmp_mutator PRIVATE -fno-sanitize=fuzzer-no-link ${OWN_WARNINGS})
  add_executable(fuzz_lwip_igmp
    src/harness/fuzz_lwip.c src/harness/fuzz_port.c src/harness/snapshot.c
    $<TARGET_OBJECTS:igmp_mutator> $<TARGET_OBJECTS:fuzz_lwip_lwip> $<TARGET_OBJECTS:fuzz_lwip_state>)
  target_include_directories(fuzz_lwip_igmp PRIVATE ${COMMON_INCLUDES})
  target_compile_definitions(fuzz_lwip_igmp PRIVATE ${FLAVOR_DEFINES})
  target_compile_options(fuzz_lwip_igmp PRIVATE ${UBSAN_IGNORELIST} ${OWN_WARNINGS})
  target_link_options(fuzz_lwip_igmp PRIVATE ${FUZZING_ENGINE})
  set_target_properties(fuzz_lwip fuzz_lwip_igmp PROPERTIES LINKER_LANGUAGE CXX)
  return()
endif()

add_variant(fuzz_lwip
  "${BASE_FLAGS};-fsanitize=fuzzer-no-link,${ASAN_UBSAN};${NO_RECOVER};${UBSAN_IGNORELIST}"
  "-fsanitize=fuzzer,${ASAN_UBSAN}"
  "")

# Structure-aware variant (Phase 5): the same fuzz target, linked from the
# same lwIP objects as fuzz_lwip, plus a custom mutator that repairs IGMP
# checksums after seven mutations in eight (src/harness/mutator_igmp.c).
# The mutator has no coverage instrumentation, so libFuzzer's feedback still
# comes from the code under test alone. igmp_repair_tool tests the repair on
# its own, with the sanitizers and without libFuzzer (tools/check_mutator.py).
add_library(igmp_mutator OBJECT src/harness/mutator_igmp.c)
target_include_directories(igmp_mutator PRIVATE ${COMMON_INCLUDES})
target_compile_options(igmp_mutator PRIVATE ${BASE_FLAGS} -fsanitize=${ASAN_UBSAN} ${NO_RECOVER} ${OWN_WARNINGS})
add_executable(fuzz_lwip_igmp
  src/harness/fuzz_lwip.c src/harness/fuzz_port.c src/harness/snapshot.c
  $<TARGET_OBJECTS:igmp_mutator> $<TARGET_OBJECTS:fuzz_lwip_lwip> $<TARGET_OBJECTS:fuzz_lwip_state>)
target_include_directories(fuzz_lwip_igmp PRIVATE ${COMMON_INCLUDES})
target_compile_definitions(fuzz_lwip_igmp PRIVATE ${FLAVOR_DEFINES})
target_compile_options(fuzz_lwip_igmp PRIVATE ${BASE_FLAGS} -fsanitize=fuzzer-no-link,${ASAN_UBSAN}
  ${NO_RECOVER} ${UBSAN_IGNORELIST} ${OWN_WARNINGS})
target_link_options(fuzz_lwip_igmp PRIVATE -fsanitize=fuzzer,${ASAN_UBSAN})
add_executable(igmp_repair_tool tests/harness/igmp_repair_tool.c $<TARGET_OBJECTS:igmp_mutator>)
target_include_directories(igmp_repair_tool PRIVATE ${COMMON_INCLUDES})
target_compile_options(igmp_repair_tool PRIVATE ${BASE_FLAGS} -fsanitize=${ASAN_UBSAN} ${NO_RECOVER} ${OWN_WARNINGS})
target_link_options(igmp_repair_tool PRIVATE -fsanitize=${ASAN_UBSAN})

add_variant(repro_lwip
  "${BASE_FLAGS};-fsanitize=${ASAN_UBSAN};${NO_RECOVER};${UBSAN_IGNORELIST}"
  "-fsanitize=${ASAN_UBSAN}"
  src/harness/standalone_main.c)

# Coverage build: no sanitizers and no libFuzzer, so llvm-cov reports only
# what the inputs executed.
add_variant(cov_lwip
  "-g;-O1;-fprofile-instr-generate;-fcoverage-mapping"
  "-fprofile-instr-generate"
  src/harness/standalone_main.c)

# Test-only variants, never shipped. Each one is broken on purpose, and a
# check must notice it.
if(FUZZ_SELFTEST)
  # Skips the snapshot restore, so tools/check_determinism.py must fail.
  add_variant(selftest_norestore_cov
    "-g;-O1;-fprofile-instr-generate;-fcoverage-mapping;-DFUZZ_SELFTEST_NO_RESTORE=1"
    "-fprofile-instr-generate"
    src/harness/standalone_main.c)

  # Fault-injection ground truth (scripts/selftest.sh). Two standalone
  # libFuzzer + AddressSanitizer targets built from the same self-contained
  # source: the faulty one has one deliberate off-by-one read, the clean one
  # does not. They do not use lwIP or the snapshot. The fuzzer must find the
  # bug in the faulty target fast and find nothing in the clean one.
  # add_selftest_dns(<name> <extra defines>)
  function(add_selftest_dns name extra_defines)
    add_executable(${name} src/harness/selftest_dns.c)
    target_compile_options(${name} PRIVATE ${BASE_FLAGS} -fsanitize=fuzzer,address
      ${NO_RECOVER} ${OWN_WARNINGS} ${extra_defines})
    target_link_options(${name} PRIVATE -fsanitize=fuzzer,address)
  endfunction()
  add_selftest_dns(selftest_dns_faulty -DSELFTEST_FAULT=1)
  add_selftest_dns(selftest_dns_clean "")
endif()

if(FUZZ_ENABLE_MSAN)
  add_variant(msan_lwip
    "${BASE_FLAGS};-fsanitize=fuzzer-no-link,memory;-fsanitize-memory-track-origins=2;${NO_RECOVER}"
    "-fsanitize=fuzzer,memory"
    "")
endif()
