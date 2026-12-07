# Copyright (c) 2002-present, OpenMS Inc. -- EKU Tuebingen, ETH Zurich, and FU Berlin
# SPDX-License-Identifier: BSD-3-Clause
#
# --------------------------------------------------------------------------
# $Maintainer: Timo Sachsenberg $
# $Authors: Stephan Aiche, Timo Sachsenberg $
# --------------------------------------------------------------------------

project("OpenMS_TOPP_GUI_src")

#------------------------------------------------------------------------------
# The GUI library, the GUI applications and the GUI TOPP tools
#------------------------------------------------------------------------------
# Declarations accumulate in the cache, so drop what an earlier configure of this build
# directory left behind before any tool is declared.
openms_reset_topp_tools()
add_subdirectory(openms_gui)

#------------------------------------------------------------------------------
# The tool registry of the GUI layer, OpenMS-GUI.tsv, generated from the
# openms_topp_tool() declarations of src/openms_gui. It is installed next to the
# registry of the OpenMS core (OpenMS.tsv), into the directory that OpenMS
# installation keeps its registries in (OPENMS_TOOL_REGISTRY_DESTINATION of its CMake
# package, share/OpenMS/TOOLS by default), whatever the INSTALL_SHARE_DIR of this
# build: ToolHandler reads only the first directory that holds a registry, so
# OpenMS-GUI.tsv anywhere else would not be read. That directory holds registry
# files and nothing else.
#------------------------------------------------------------------------------
openms_write_tool_registry("${OPENMS_TOOL_REGISTRY_BUILD_FILE}")
openms_install_tool_registry("${OPENMS_TOOL_REGISTRY_BUILD_FILE}" COMPONENT ${OPENMS_GUI_APPLICATIONS_COMPONENT})

#------------------------------------------------------------------------------
# Desktop integration (Linux). The GUI layer installs no other shared data: the style
# sheet of the applications is compiled into libOpenMS_GUI (source/VISUAL/STYLE).
#------------------------------------------------------------------------------
include(${OPENMS_HOST_DIRECTORY}/cmake/install_desktop.cmake)

#------------------------------------------------------------------------------
# Tests (class tests of the GUI library, tests of the GUI TOPP tools, TOPPAS
# pipeline tests, installed-consumer test)
#------------------------------------------------------------------------------
if(ENABLE_CLASS_TESTING OR ENABLE_TOPP_TESTING OR ENABLE_PIPELINE_TESTING OR OPENMS_TEST_INSTALLED_CONSUMER)
  add_subdirectory(tests)
endif()
