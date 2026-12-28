cmake_minimum_required(VERSION 3.16)
project(ic705_wide_ssb VERSION 0.1.0 LANGUAGES C)

add_library(ssb_filter STATIC ssb_filter.c)
target_compile_features(ssb_filter PUBLIC c_std_11)
target_include_directories(ssb_filter PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
if(UNIX)
    target_link_libraries(ssb_filter PUBLIC m)
endif()

add_executable(ssb_process ssb_process.c)
target_link_libraries(ssb_process PRIVATE ssb_filter)

include(CTest)
if(BUILD_TESTING)
    add_executable(test_ssb test_ssb.c)
    target_link_libraries(test_ssb PRIVATE ssb_filter)
    add_test(NAME passband_response COMMAND test_ssb)
endif()
