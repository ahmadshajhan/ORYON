cmake_minimum_required(VERSION 3.16)
project(oryon_world LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(oryon_world SHARED world_sim.cpp)
set_target_properties(oryon_world PROPERTIES
    PREFIX ""
    OUTPUT_NAME "oryon_world"
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
)
