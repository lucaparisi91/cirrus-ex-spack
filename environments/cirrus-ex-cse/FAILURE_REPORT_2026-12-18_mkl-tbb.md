# FAILURE REPORT — `petsc` / `wannier90` (intel-stack) MKL-TBB failure, 2026-12-18

**Date:** 2026-12-18 · **Env:** `0.3/environments/cirrus-ex-cse` · **Spack:** 1.2.2 (3e19345b6e)
**Companion docs:** `FIX_PLAN_2026-12-18_mkl-tbb.md` (fix), `PROGRESS_2026-12-18.md` (session log).
Supersedes the *mechanism* section of `FAILURE_REPORT_2026-12-15_mkl-tbb.md` (same failure
signature, different root cause — see §5). **No builds were run during this investigation.**

---

## 1. What failed

The latest build (2026-12-18, stage activity ~12:25–13:38) failed on exactly two specs, both
in the `intel-stack` group, both failing **twice** (12:33 wave and 13:23/13:24 wave):

| spec | hash | stage logs (`.spack-0.3/spack-stage/`) | error |
|---|---|---|---|
| `petsc@3.26.0 %intel-oneapi-compilers@2025.0.4` | `ziksw7y3i6va3nwze52vidrahf2zz3b3` | `...-nu5mamhf.log` (12:33), `...-dngkf4op.log` (13:24) | configure **UNABLE**: `--with-blaslapack-lib` list incl. `libmkl_tbb_thread.so` "cannot be used" (its link-test fails) |
| `wannier90@4.0.2 %intel-oneapi-compilers@2025.0.4` | `n6qfms3pmwiftemanrqmexd7knlel7je` | `...-7_ceabnh.log` (12:33), `...-zbb53ulw.log` (13:23) | `ld: libmkl_tbb_thread.so: undefined reference to 'tbb::detail::r1::*'` (~25 symbols) when linking `postw90.x` |

**The build was also interrupted, not completed:** at ~13:38 the install processes died with
`KeyboardInterrupt: Installation interrupted` (`new_installer.py:457 handle_sigterm`, SIGTERM)
while `llvm`, `cp2k`, `openfoam` were mid-build. The build script's `tee` log was untouched
(`spack_install_benchmarks.log` mtime still Dec 17 21:00), so this run was launched outside
`build_cse_environment.sh`; how it was stopped (walltime/manual) is not determinable from the
remaining artifacts.

## 2. Not failures — interrupted / incomplete

8 lock specs are absent from the env DB. Two are the true failures above; the other six were
**still building when the run was killed** (gcc-stack, no MKL involvement — unaffected by the
root cause below; they just need to finish):

```
petsc     @3.26.0  ziksw7y3i6va3nwze52vidrahf2zz3b3   <- FAILED (this report)
wannier90 @4.0.2  n6qfms3pmwiftemanrqmexd7knlel7je    <- FAILED (this report)
cp2k      @2026.2 7wuqduq3xlpanjx3kwc6xvok2xvty7jl    <- interrupted (was building)
openfoam  @2606   fq6c274577kh4ddudka3hbxgbx4med2e    <- interrupted (was building)
paraview  @6.2.0  wfr4mjgiwramctc3npeamdq37io2yvv7    <- interrupted (not reached)
glx       @1.4    rypa5hgcjsa6s3xergpbhfrppkbjyw65    <- interrupted (not reached)
mesa      @25.0.5 xlhsdfrddh2lwnoyhwso6ep3m3nutn36    <- interrupted (not reached)
llvm      @23.1.2 6ysabnumldp3wogjunatpny6p6lkszop    <- interrupted (was building)
```

(env DB: 410 lock nodes, 402 installed.)

## 3. Direct cause — the two failed builds linked the attrs-less MKL node

The failed specs depend on MKL external node **`vj6yck6evkaj2ncxnhsmeqzvsurd62qd`**
(`threads=[openmp,tbb]`, `extra_attributes` **EMPTY** — see §4). Consequences, verified in the
stage dirs `spack-stage-petsc-...-ziksw7y3i.../` and `spack-stage-wannier90-...-n6qfms3pm.../`:

- `spack-build-env.txt`: `LD_LIBRARY_PATH` = `LIBRARY_PATH` = `/opt/intel/oneapi/mkl/2025.0/lib`
  **only** — zero `tbb` mentions. The Option-D TBB path injection never happened, because that
  injection is carried by the *node's* `extra_attributes.environment`, and this node has none.
- The MKL link line therefore contains `libmkl_tbb_thread.so` (recipe `_find_mkl_libs`:
  `threads=tbb` → `libmkl_tbb_thread`, see §6), whose `DT_NEEDED libtbb.so.12` resolves nowhere:
  `ldd /opt/intel/oneapi/mkl/2025.0/lib/libmkl_tbb_thread.so` → `libtbb.so.12 => not found`
  (the lib exists at `/opt/intel/oneapi/tbb/2022.0/lib/libtbb.so.12`, just not on any build path).
- wannier90: undefined `tbb::detail::r1::*` references at link time.
  petsc: its configure link-test against the BLAS lib list fails → "cannot be used".

With the *other* MKL node (`yiuok4pwn...`, attrs set) the identical builds **succeeded** —
Dec 15 (`qcx4fsk7tkno...`/`q65ztpqk2hcq...`) and Dec 17 (`pv2lfcgkbw5h...`/`hr4v6k2p5xes...`)
installs are in the DB. So the Option-D mechanism itself is sound; the failure is purely
*a binding to the wrong node*.

## 4. Structural cause — two "identical" MKL externals, one stale

`extra_attributes` is part of the spec hash (`to_node_dict`), so the single packages.yaml entry
(`0.3/config/cirrus-ex-user/packages.yaml:326-334`, `threads:=openmp,tbb` + TBB env attrs)
corresponds to **two** node identities, both registered as installed externals in the env DB:

| node | attrs | registered | fate |
|---|---|---|---|
| `vj6yck6evkaj2ncxnhsmeqzvsurd62qd` | EMPTY | 2026-12-14 16:13 UTC (pre-Option-D) | the node the Dec-18 solve picked → failures |
| `yiuok4pwn2y5zmmfolc44oexi7rfj3ot` | TBB env attrs | 2026-12-15 10:32 UTC (Option D) | all successful Dec-15/17 MKL builds |

Because `extra_attributes` do not affect spec *satisfaction*, both nodes satisfy the packages.yaml
external spec string, both are in the store's reuse pool (`reuse.py:_is_reusable` accepts any
installed external matching the packages.yaml entry), and the concretizer may bind **any** MKL
dependent to **either**. Which one wins is a solver tie-break that depends on the solve context —
and it has flipped across runs:

| date | intel petsc / wannier90 | MKL node | outcome |
|---|---|---|---|
| Dec 9 | `zwx7jziuhhfn...` / `uoxwkrtjayzx...` | `2ktmjcn52...` (threads=none, pre-tbb era) | installed OK |
| Dec 14–15 | (py-torch/py-numpy bound here) | `vj6yck6ev` (bad) | installed OK — torch/numpy **tolerate** the bad node |
| Dec 15 | `qcx4fsk7tkno...` / `q65ztpqk2hcq...` | `yiuok4pwn` (good) | installed OK (Option D works) |
| Dec 17 | `pv2lfcgkbw5h...` / `hr4v6k2p5xes...` | `yiuok4pwn` (good) | installed OK |
| **Dec 18** | **`ziksw7y3i6va...` / `n6qfms3pmwif...`** | **`vj6yck6ev` (bad)** | **FAILED ×2** |

(Evidence: `opt/.spack-db/index.json` spec records' `dependencies` fields; `spack.lock` HEAD-vs-current diff.)

Note the asymmetry that made this survivable for so long: py-torch/py-numpy **do** fail-open on
the bad node (their builds link MKL differently), so Dec 14–15 produced no visible symptom; only
petsc/wannier90's explicit `libmkl_tbb_thread` link list turns the bad binding into a hard error.

## 5. Why Option D (Dec 15) did not prevent this

Option D was implemented correctly (packages.yaml hunk present, lines 326–334) and verified to
work *when the concretized MKL node carries the attrs* (Dec 15/17 builds). It cannot protect
against the solver selecting the stale attrs-less node from the store — the attrs ride on the
node, and the node choice is up to the concretizer. The Dec-15 plan's own risk note applies:
anything depending on *which* of the two nodes wins is fragile.

What shifted on Dec 18 (triggering a fresh intel-stack solve onto the bad node):

- 10:07 manifest restructure: `gcc-stack` split into `gcc-stack-tools/libs/python/apps`
  (root count 40→38: `tmux`, `py-mpi4py` dropped), plus new concretizer knobs
  (`duplicates: strategy: none`, `static_analysis: true`, `concretization_cache: enable: false`,
  `'splice:'` removed, per-group `unify: false` override on gcc-stack-apps).
- The Dec-18 solve re-bound the whole intel-stack solve context, not just MKL: the failed petsc
  also moved python (`wp5z5335b` vs Dec-17's `3r5qzj2sj`), gmake and diffutils nodes. MKL was
  simply the one re-binding that broke the build.
- The exact force that re-solved intel-stack that day (lock root entries still matched the
  manifest, so a plain `spack concretize` should have kept them) cannot be reconstructed — the
  concretize output of that run was not captured. It does not change the diagnosis or the fix.

## 6. References

- MKL recipe (builtin checkout `0.3/repos/builtin/.../packages/intel_oneapi_mkl/package.py`):
  `threads` variant values `("openmp","tbb","none")` (~L204); `depends_on("tbb", when="threads=tbb")`
  (L218 — **never materializes for externals**, which is why the bad node has no `tbb` dep);
  `_find_mkl_libs` (L305-306): `threads=tbb` → `libmkl_tbb_thread`.
- `build_environment.py` applies a dep's `extra_attributes.environment` only for the node the
  solver actually bound — attrs-less node ⇒ no injection.
- Prior art: `FAILURE_REPORT_2026-12-15_mkl-tbb.md`, `FIX_PLAN_2026-12-15_mkl-tbb.md`
  (options A–D; option C = recipe overrides is the deterministic fallback referenced in the
  new fix plan).
