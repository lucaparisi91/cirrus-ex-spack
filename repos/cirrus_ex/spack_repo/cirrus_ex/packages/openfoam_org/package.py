from spack_repo.builtin.packages.openfoam_org.package import OpenfoamOrg as OpenfoamOrgBuiltin
from spack.package import *


class OpenfoamOrg(OpenfoamOrgBuiltin):
    """OpenFOAM-org with version 14.

    ``package_dir`` is pointed at the *builtin* package's directory.  The
    builtin ``patch()`` phase copies ``assets`` files (``assets/bin/foamEtcFile``)
    from ``self.package_dir`` (``add_extra_files``, builtin ``openfoam``
    package); for a subclass that directory is where *this* ``package.py``
    lives, which does not carry the assets.  Local *patch* files are
    unaffected: spack resolves them by walking the class MRO and already
    falls back to the builtin package directory (``spack/patch.py``,
    ``FilePatch``).
    """

    version("14", sha256="f9eaa89b1f1986ff8b7ce04cf5aaf11ceeeb05bd0c4e4fc3d4bfd199d56f82e9")

    @classproperty
    def package_dir(cls):
        return OpenfoamOrgBuiltin.package_dir
