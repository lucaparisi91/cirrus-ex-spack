# FIX PLAN — `petsc`/`wannier90` (intel-stack) MKL-TBB failure · 2026-12-18

**Env:** `0.3/environments/cirrus-ex-cse` · **Spack:** 1.2.2 (3e19345b6e)
**Diagnosis:** `FAILURE_REPORT_2026-12-18_mkl-tbb.md` (root cause: the Dec-18 solve re-bound
intel-stack `petsc`/`wannier90` to the **stale attrs-less MKL external node**
`vj6yck6evkaj2ncxnhsmeqzvsurd62qd` instead of the Option-D node
`yiuok4pwn2y5zmmfolc44oexi7rfj3ot`).
**Chosen strategy (per instruction 2026-12-18):** *re-concretize* — the easy path. No recipe
changes (no option C), no `threads` revert (no option A), **no full `-f`/`-U` re-solve**
(Dec-17 experiments: full re-solve needs ≥68.7 GiB — OOM on the 75.5 GiB login03 slice;
see `CONCRETIZATION_EXPERIMENTS_REPORT_2026-12-17.md`).

---

## 0. Why a plain `spack concretize` will NOT fix this (and what will)

1. **The lock pins the bad bindings.** `spack.lock` (written 13:22) still lists roots
   `ziksw7y3i...` (petsc) / `n6qfms3pm...` (wannier90) bound to the stale MKL node, and those
   root spec strings still match the manifest → plain `concretize` reports "nothing to do"
   and keeps them. The two failed roots have **no DB records** (failed installs are not
   recorded) and **no dependents** in the lock, so they can be dropped and re-solved cleanly.
2. **The stale MKL node is still a legal solver candidate.** Both MKL nodes share one spec
   string; the reuse filter (`solver/reuse.py:_is_reusable`, L71–117) checks only
   `spec.satisfies(entry["spec"])` + prefix + modules — **it does not compare
   `extra_attributes`**. So unless the stale node leaves the store, a re-solve can flip back
   to it (exactly what Dec-18 did). Step 1 removes it from the pool with one command;
   step 3's gate is a hard stop if it is skipped.

## 1. Step 1 — purge the stale MKL node + its orphans (one command, no rebuilds)

The stale node's only dependents in the env DB are **four installed orphans, none in the
current lock** (the lock pins torch `wyit4mzkwx6i` / numpy `ucuc67t63vt5` → good MKL node):

| hash | spec | note |
|---|---|---|
| `vj6yck6evkaj2ncxnhsmeqzvsurd62qd` | intel-oneapi-mkl@2025.0.0 (stale, attrs EMPTY) | ref_count 3 |
| `44tsrj6tjqjetbp3h6bco5rsyr6qt4w4` | py-torch@2.13.0 | orphan (Dec-14/15 era) |
| `sgxfplsyn2qxrfuazvdepkwpbepnb5v3` | py-torch@2.13.0 | orphan |
| `ug5kbm3tiuorrc4mfvttb5ubebh4ihh5` | py-numpy@1.26.4 | orphan |
| `3ru33qwieiamnyhh5jd4knwrfbqxnvwa` | py-networkx@2.7.1 | orphan; depends only on the orphan numpy (transitive) |

Safety (verified in `package_base.py:uninstall_by_spec` L2223–2226): for `spec.external`
spack **deletes only the DB record** — the `/opt/intel/oneapi` prefix is never touched.
The four orphans are real installs *not* referenced by the lock; uninstalling them removes
their prefixes from the env store (disk cleanup, nothing the environment needs). Shared
dependencies of the lock nodes keep ref_count > 0 and are never touched.

```bash
spack -e 0.3/environments/cirrus-ex-cse uninstall --dependents -y \
  /vj6yck6evkaj2ncxnhsmeqzvsurd62qd
```

If spack reports "There are still dependents" (transitive orphan `py-networkx`), retry
adding the remaining orphan hashes (`/3ru33qwieiamnyhh5jd4knwrfbqxnvwa` etc.) or `--force`.
**Verify after:** `spack ... spec -l intel-oneapi-mkl` shows only `yiuok4pwn...` (plus the
older `threads=none` nodes `2ktmjcn5...`/`jjioiccv...`, which do *not* satisfy the
`threads:=openmp,tbb` external entry and are therefore irrelevant).

*Skipping step 1 is possible* — then step 3's gate becomes mandatory, because the re-solve
may re-pick the stale node (it did on Dec 18).

## 2. Step 2 — targeted re-concretization of the two failed roots

Re-solve **only** `petsc` and `wannier90` by dropping their two root entries from the lock
(everything else stays locked and reused):

```bash
cd 0.3/environments/cirrus-ex-cse
cp spack.lock spack.lock.bak-20261218          # Step 0 safety backup
python3 - <<'PY'
import json
p = "spack.lock"
lock = json.load(open(p))
bad = {"ziksw7y3i6va3nwze52vidrahf2zz3b3", "n6qfms3pmwiftemanrqmexd7knlel7je"}
lock["roots"] = [r for r in lock["roots"] if r["hash"] not in bad]
for h in bad:
    lock["concrete_specs"].pop(h, None)
json.dump(lock, open(p, "w"), separators=(",", ":"))   # compact format, as spack writes it
PY
spack -e 0.3/environments/cirrus-ex-cse concretize -j 1 --deprecated
```

- No `-f` needed (these are *new* roots, not changes to existing ones); add `-f` only if
  spack asks for it. **Never `-U`/`--fresh`** (kills dependency reuse → Dec-17 OOM territory).
- Only two roots are re-solved against the reuse pool (installed deps), so this is a small
  solve — far below the 68+ GiB full-re-solve footprint. If it still OOMs on login03, move
  it to a compute node (memory envelope of login03 was the only unverified assumption).
- Best case: the re-solve lands on the Dec-17 orphan builds `pv2lfcgkbw5h...` (petsc) /
  `hr4v6k2p5xes...` (wannier90) — both installed against the good MKL node — giving
  **zero rebuilds**. If the Dec-18 solve context differs (it moved python/gmake/diffutils
  nodes), expect ~2 package rebuilds instead. Either outcome is acceptable.

## 3. Step 3 — verification gate (HARD STOP before any install)

```bash
python3 - <<'PY'
import json
lock = json.load(open("spack.lock"))["concrete_specs"]
good = "yiuok4pwn2y5zmmfolc44oexi7rfj3ot"
for h, n in lock.items():
    if n["name"] in ("petsc", "wannier90"):
        mkl = [d["hash"] for d in n.get("dependencies", []) if d["name"] == "intel-oneapi-mkl"]
        tag = {m: ("GOOD" if m == good else "STALE!!") for m in mkl}
        print(n["name"], h[:12], tag)
PY
```

**PASS** ⇔ both roots show `{'yiuok4pwn...': 'GOOD'}` (after step 1 there is no other
`threads=openmp,tbb` candidate). Also sanity-check that `py-torch`/`py-numpy` roots are
unchanged (`wyit4mzkwx6i` / `ucuc67t63vt5`) and that the lock diff vs. the backup touches
only the two new roots. **If FAIL → do not install;** go to Fallbacks.

## 4. Step 4 — resume the interrupted build

`llvm`, `cp2k`, `openfoam` were mid-build and `paraview`, `glx`, `mesa` unreached when the
Dec-18 run took SIGTERM at ~13:38 (`KeyboardInterrupt: Installation interrupted`). They are
unrelated to the MKL issue and still pinned in the lock — a normal `spack install` picks
them up together with the two re-solved roots:

```bash
sbatch ...   # compute node, walltime ≥ the ~1.5 h the interrupted run used;
             # build_cse_environment.sh uses --time=04:00:0 (that script's tee log
             # was NOT used by the Dec-18 run — launch explicitly either way)
spack -e 0.3/environments/cirrus-ex-cse install --deprecated -p 4 -j 16
```

Expected work: 2 (re-solved petsc/wannier90, unless the Dec-17 orphans are reused) + 6
interrupted gcc-stack specs = **≤ 8 packages**. Commit `spack.lock` + this doc set when the
gate passes (working tree is otherwise uncommitted since HEAD `3834ac6`).

## 5. Fallbacks (only if step 3 gate fails or step 1 is refused)

| # | action | cost | when |
|---|---|---|---|
| A | Revert `threads:=openmp,tbb` → pre-tbb MKL external (Dec-15 plan's option A) | new MKL node → **torch/numpy rebuild** too | only if TBB threading is abandoned |
| C | cirrus_ex recipe overrides for petsc/wannier90 injecting `-L/opt/intel/oneapi/tbb/2022.0/lib -Wl,-rpath,...` (Dec-15 option C; mechanism validated Dec-15) | **petsc/wannier90 rebuild only** | if the stale node must stay in the store |
| — | Direct DB record surgery on `opt/.spack-db` (last resort; `spack uninstall` already covers the supported path) | none | only if step 1 errors out |

The Dec-14 question remains open (was `threads:=openmp,tbb` intentional?): if it was
*not*, option A is the cleanest long-term state; if it *was*, step 1 + this plan keep it
and make it deterministic.

## 6. What this plan does NOT do

- No builds, no `spack install`, no concretization executed by the investigation session
  (constraint: no builds). All commands above are for the operator to run.
- No edits to builtin recipes; no changes to `packages.yaml` (the Option-D entry at
  `0.3/config/cirrus-ex-user/packages.yaml:326-334` is correct and stays).
- No full-environment re-solve (`-fU`) — forbidden on login03 by the Dec-17 OOM evidence.
