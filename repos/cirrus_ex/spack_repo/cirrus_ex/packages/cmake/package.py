# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import os
import pathlib
import re
import sys

from spack_repo.builtin.packages.cmake.package import Cmake as BuiltinCmake

from spack.package import *


class Cmake(BuiltinCmake):
    """A cross-platform, open-source build system. CMake is a family of
    tools designed to build, test and package software.
    """
    
    version(
        "4.1.2",
        sha256="643f04182b7ba323ab31f526f785134fb79cba3188a852206ef0473fee282a15")

    # CCE driver appends implicit libs after a link line that CMake >= 3.30
    # may end in -Wl,-Bstatic; lld then fails. Disable the link-type flags.
    patch("cce-no-link-type-flags.patch", when="%cce")
    
    def bootstrap_args(self):
        args = super().bootstrap_args()
        # CMake's FindCURL uses find_library(), which on this NFS site has
        # intermittently selected the static libcurl.a instead of libcurl.so
        # from the same prefix (both builds otherwise identical). A static
        # system curl leaves OpenSSL symbols undefined when linking
        # cmake/ccmake, because FindCURL does not propagate OpenSSL to the
        # imported target's link line. Pre-seed the shared library so the
        # selection is deterministic (FindCURL skips find_library when
        # CURL_LIBRARY is already set).
        if self.spec.satisfies("^curl"):
            curl_prefix = self.spec["curl"].prefix
            for libdir in (curl_prefix.lib, curl_prefix.lib64):
                shared = os.path.join(str(libdir), "libcurl.so")
                if os.path.exists(shared):
                    args.append("-DCURL_LIBRARY={0}".format(shared))
                    break
        return args
    