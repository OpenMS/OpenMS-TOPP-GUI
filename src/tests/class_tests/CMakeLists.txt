# Copyright (c) 2002-present, OpenMS Inc. -- EKU Tuebingen, ETH Zurich, and FU Berlin
# SPDX-License-Identifier: BSD-3-Clause
#
# --------------------------------------------------------------------------
# $Maintainer: Stephan Aiche $
# $Authors: Stephan Aiche $
# --------------------------------------------------------------------------

project("OpenMS_GUI_class_tests")

#------------------------------------------------------------------------------
# Every class test links OpenMS::OpenMSTestSupport of the OpenMS core (package component
# TestFramework): the class-test framework plus the libOpenMS half of the test setup, a
# fixed UniqueIdGenerator seed and an OpenMS exception translator. The target compiles
# that setup into each test executable, with the flags of the test (see openms_gui/).

#------------------------------------------------------------------------------
# the class tests of the GUI library
add_subdirectory(openms_gui)
