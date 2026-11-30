# Copyright (c) 2002-present, OpenMS Inc. -- EKU Tuebingen, ETH Zurich, and FU Berlin
# SPDX-License-Identifier: BSD-3-Clause

## Code signing for the install rules of the macOS package (cmake/package_mac_productbuild.cmake,
## src/openms_gui/add_mac_bundle.cmake). Not used at configure time: those install rules include
## this file when CPack installs a component.
##
## openms_gui_codesign(<path> IDENTITY <identity> [IDENTIFIER <id>] [TIMESTAMP] [OPTIONS <opt>...])
##   Signs <path> (a file or a bundle) with the hardened runtime. TIMESTAMP requests a secure
##   timestamp from Apple's timestamp service, over the network; a single request of a nightly's
##   many can fail. A failed codesign is therefore tried again (3 attempts, 10 s apart), and the
##   last failure stops the installation with the output of codesign, which CPack otherwise does
##   not show (it hides the STATUS messages of install rules).
function(openms_gui_codesign _path)
  cmake_parse_arguments(PARSE_ARGV 1 _cs "TIMESTAMP" "IDENTITY;IDENTIFIER" "OPTIONS")
  set(_cmd codesign --force --options runtime ${_cs_OPTIONS})
  if(_cs_TIMESTAMP)
    list(APPEND _cmd --timestamp)
  endif()
  if(_cs_IDENTIFIER)
    list(APPEND _cmd -i "${_cs_IDENTIFIER}")
  endif()
  list(APPEND _cmd --sign "${_cs_IDENTITY}" "${_path}")
  set(_attempts 3)
  foreach(_attempt RANGE 1 ${_attempts})
    execute_process(COMMAND ${_cmd} RESULT_VARIABLE _result OUTPUT_VARIABLE _out ERROR_VARIABLE _out)
    if(_result EQUAL 0)
      return()
    endif()
    string(STRIP "${_out}" _out)
    if(_attempt LESS _attempts)
      message(WARNING "codesign failed for ${_path} (attempt ${_attempt} of ${_attempts}, exit code ${_result}), trying again: ${_out}")
      execute_process(COMMAND sleep 10)
    endif()
  endforeach()
  message(FATAL_ERROR "codesign failed for ${_path} (exit code ${_result}): ${_out}")
endfunction()

## openms_gui_codesign_dir(<dir> IDENTITY <identity> IDENTIFIER_PREFIX <prefix> [TIMESTAMP])
##   Signs what <dir> holds, with the identifiers <prefix>.<name>:
##   - each framework as a bundle: its versions (Versions/A), which seals the binary and, as
##     resources, everything else in it (Info.plist, Headers/). One request per framework, not one
##     per header, and the signature macOS expects of a framework;
##   - every other file on its own (libraries, plugins), except symbolic links.
function(openms_gui_codesign_dir _dir)
  cmake_parse_arguments(PARSE_ARGV 1 _cs "TIMESTAMP" "IDENTITY;IDENTIFIER_PREFIX" "")
  set(_timestamp "")
  if(_cs_TIMESTAMP)
    set(_timestamp TIMESTAMP)
  endif()
  ## Not into linked folders (Versions/Current): the install script sets no policies.
  cmake_policy(PUSH)
  cmake_policy(SET CMP0009 NEW)
  file(GLOB_RECURSE _entries LIST_DIRECTORIES true "${_dir}/*")
  cmake_policy(POP)
  set(_frameworks "")
  set(_files "")
  foreach(_entry IN LISTS _entries)
    if(IS_SYMLINK "${_entry}")
      continue()
    endif()
    file(RELATIVE_PATH _relative "${_dir}" "${_entry}")
    if(_relative MATCHES "^(.*/)?[^/]+[.]framework$")
      list(APPEND _frameworks "${_entry}")
    elseif(NOT IS_DIRECTORY "${_entry}" AND NOT _relative MATCHES "[.]framework/")
      list(APPEND _files "${_entry}")
    endif()
  endforeach()

  foreach(_file IN LISTS _files)
    get_filename_component(_name "${_file}" NAME)
    openms_gui_codesign("${_file}" IDENTITY "${_cs_IDENTITY}" IDENTIFIER "${_cs_IDENTIFIER_PREFIX}.${_name}" ${_timestamp})
  endforeach()

  foreach(_framework IN LISTS _frameworks)
    get_filename_component(_name "${_framework}" NAME_WE)
    file(GLOB _versions LIST_DIRECTORIES true "${_framework}/Versions/*")
    set(_signed FALSE)
    foreach(_version IN LISTS _versions)
      ## Versions/Current is a link to one of them
      if(IS_SYMLINK "${_version}" OR NOT IS_DIRECTORY "${_version}")
        continue()
      endif()
      openms_gui_codesign("${_version}" IDENTITY "${_cs_IDENTITY}" IDENTIFIER "${_cs_IDENTIFIER_PREFIX}.${_name}" ${_timestamp})
      set(_signed TRUE)
    endforeach()
    if(NOT _signed)
      message(FATAL_ERROR "${_framework} has no Versions/<version> folder to sign")
    endif()
  endforeach()
endfunction()
