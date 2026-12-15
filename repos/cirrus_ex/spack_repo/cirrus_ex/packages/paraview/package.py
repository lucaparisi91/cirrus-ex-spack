from spack_repo.builtin.packages.paraview.package import Paraview as ParaviewBuiltin
from spack.package import *


class Paraview(ParaviewBuiltin):
    """ParaView with a fix for the `~hdf5` VTK/HDF5 leak.

    Even with `~hdf5`, hdf5 is in the dependency tree (via netcdf-c), and in this
    environment it is pinned to hdf5@1.8.23 (conduit +hdf5_compat, unified across the
    env). VTK's `VTK_MODULE_USE_EXTERNAL_VTK_hdf5` defaults to ON, so the bundled VTK
    compiles its IO/HDF modules against the 1.8 headers and fails (conflicting
    `hid_t`, missing `H5Pset_virtual`). Force VTK's vendored internal HDF5 instead:
    the 1.14.6 sources are already in the tarball (VTK/ThirdParty/hdf5/vtkhdf5), so
    no download is needed. Upstream spack acknowledges the leak in the builtin
    package.py comment (vtk_alias_hdf5.patch) but never sets this flag.
    """

    def cmake_args(self):
        args = super().cmake_args()
        if "~hdf5" in self.spec:
            args.append("-DVTK_MODULE_USE_EXTERNAL_VTK_hdf5:BOOL=OFF")
        return args
