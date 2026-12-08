# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.packages.openblas.package import Openblas as BuiltinOpenblas
from spack_repo.builtin.packages.openblas.package import MakefileBuilder as BuiltinMakefileBuilder

from spack.package import *

class Openblas(BuiltinOpenblas):
    # CMake build: same vendor misdetection in f_check.cmake.
    patch("openblas-cmake-cray.patch", when="build_system=cmake %cce")

    # Makefile build: f_check.pl misclassifies "crayftn" as PGI (CCE >= 19
    # has no "Cray" asm banner), and the CRAY branch of Makefile.system
    # selects -DF_INTERFACE_INTEL (hidden result pointer) although CCE >= 19
    # returns complex values by value -> segfault in all complex BLAS/LAPACK
    # calls. Restores the Makefile.system hunk of upstream commit 760bf7aa,
    # accidentally reverted on develop by d04686ac (absent from all releases
    # including 0.3.34).
    patch("openblas-cce19-fcheck-crayfc.patch", when="@0.3.34 %cce")
