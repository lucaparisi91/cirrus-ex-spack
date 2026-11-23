# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.build_systems.makefile import MakefilePackage
from spack_repo.builtin.packages.openblas.package import (
    MakefileBuilder as BuiltinMakefileBuilder,
    Openblas as BuiltinOpenblas,
)

from spack.package import *


class Openblas(BuiltinOpenblas):
    """OpenBLAS: An optimized BLAS library.

    Cirrus-ex override for CCE builds.

    OpenBLAS's ``f_check`` can misidentify Cray ``ftn`` as PGI.  That makes the
    OpenBLAS makefile pass PGI-only Fortran flags such as ``-tp`` and
    ``-Kieee`` to CCE, which CCE rejects.  This override forces the makefile to
    use the CRAY compiler path for ``+fortran`` builds with CCE (see
    :class:`MakefileBuilder`).
    """


class MakefileBuilder(BuiltinMakefileBuilder):
    """Fixes CCE ``+fortran`` builds and skips the in-build test suite for CCE.

    The definitions must live on the builder (not the package class), since
    Spack 1.x resolves ``make_defs`` and the build phase from the
    ``MakefileBuilder`` used by the build phase.
    """

    @property
    def make_defs(self):
        make_defs = list(super().make_defs)

        if self.spec.satisfies("%cce") and "+fortran" in self.spec:
            make_defs.append("F_COMPILER=CRAY")

        return make_defs

    def build(self, pkg: MakefilePackage, spec: Spec, prefix: Prefix) -> None:
        """Build OpenBLAS, skipping the test suite for CCE builds.

        The default goal ``all`` double-colon-depends on ``tests``.  Test
        executables linked against the CCE-built library segfault at process
        exit *after* every test has printed PASS (a CCE runtime exit-time
        issue, not a BLAS correctness issue), which aborts the build.

        For CCE we therefore build the ``shared`` target instead: it builds
        the complete library set (``libs netlib $(RELA)`` plus the shared
        library) and is all the ``install`` target requires (its only
        prerequisite, ``lib.grd``, is created by ``libs``).  All other
        compilers keep the default ``make all`` (tests included).
        """
        with working_dir(self.build_directory):
            targets = ["shared"] if self.spec.satisfies("%cce") else []
            make("-s", *targets, *self.make_defs)
