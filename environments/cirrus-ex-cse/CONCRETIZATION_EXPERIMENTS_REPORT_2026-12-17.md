# Concretization experiments — Phase 0–3 report

**Date:** 2026-12-17 · **Scope:** `plan.md` Phase 0 (exploratory subsets, baseline,
solver internals), Phase 1 (config levers + workflow guardrails), and the
Phase 3 structural-split follow-up (rows 7–8, user-approved 2026-12-17) for the
`cirrus-ex-cse` environment · **Envelope:** Cirrus **login node login03** (the
plan's target): user slice `user-13918.slice` `memory.max` = 81,118,744,576 B
≈ **75.5 GiB**, shared by all of the user's processes.

Raw data of record: `tmp/experiment-logs/results.tsv` (one row per run) +
`tmp/experiment-logs/<label>.log` (full spack + GNU time logs) +
`tmp/EXPERIMENTS.md` (working log, kept in sync with `plan.md`'s table).

**Constraints honoured throughout:** every experiment is a full from-scratch
re-concretization (`spack concretize -fU --deprecated`, concretization cache and
spec reuse off via the measurement scope); **nothing was ever built**; no Slurm
submission by this work; the environment stays a **single env**; no upstreams /
build caches; targets untouched (all concrete specs land on `zen5`, externals on
`x86_64`); the 40 explicit root specs in `spack.yaml` are never modified
(subset copies reuse root lines verbatim).

---

## Executive summary

1. **The OOM is real and reproducible, not intermittent.** The full from-scratch
   baseline (40 roots, all 4 groups) aborted on login03 at **≥ 71.69 GiB** — only
   ~3.9 GiB below the 75.5 GiB slice cap — after 1019 s. Decision gate resolved:
   **peak ≥ 60 GiB → apply levers** (`plan.md` §2 gate).
2. **Every gcc-stack subset fits comfortably alone** (22/22 step-0 runs `ok`,
   max subset peak **22.68 GiB**). The problem is the **coupled 26-root
   `gcc-stack` solve plus cross-group memory accumulation** in one Python
   process — not any single root. Memory scaling across roots is **not
   additive**: specific combinations spike superlinearly (lammps+eigen =
   20.10 GiB ≈ 2× lammps alone, from version-duplicate exploration under
   `unify: when_possible`).
3. **No single Phase 1 config lever is sufficient.** Measured peaks at abort:
   `static_analysis: true` 68.85 GiB, `timeout` 72.18 GiB (not a memory lever),
   `compiler_mixing: false` 72.30 GiB. The best lever measured anywhere in the
   batch is `duplicates: {strategy: none}` (Phase 2 item) at **68.69 GiB** —
   still above both the 65 GiB guard and the 60 GiB target.
4. **Workflow guardrails are in place** (Phase 1 item 5): incremental workflow +
   memory guard documented in `0.3/README.md`; `build_cse_environment.sh` keeps
   the cheap lock-present path with an explicit warning comment.
5. **Phase 3 structural split (user-approved 2026-12-17): both variants
   ABORTED — the wall is structure-independent.** Split + `needs` chain: 72.04
   GiB; split WITHOUT `needs` (the step-0-validated configuration): 72.58 GiB —
   both ≈ the baseline's ≥ 71.69 GiB, each dying around `gcc-stack-b`. The
   `needs`-injection hypothesis is rejected; the dominant term is cross-group
   heap accumulation in the single Python process (the three non-gcc groups are
   petsc-centred stacks, ~15–20 GiB retained each). Step-0 per-group numbers
   (3.61 / 19.33 / 22.68 GiB) are only realisable in fresh processes, and
   Spack 1.2.2 has no per-group concretize CLI → **the < 60 GiB from-scratch
   goal is not reachable on the 75.5 GiB login slice with the levers tried.**
   Details in `tmp/EXPERIMENTS.md` §Phase 3 / §Phase 3b; results in §4 below;
   decision point in §6.

---

## 1. Protocol & measurement (applies to every run below)

- **Command (fixed across all experiments):**
  `spack -C tmp/from-scratch-scope -e <env-copy> concretize -fU --deprecated`.
  `-f` clears all concretized specs (full re-solve even with a lock present);
  `-U` disables reuse of the ~310 installed specs; the custom scope disables the
  concretization cache (no CLI flag for it) — so every run is a true
  from-scratch solve.
- **Harness:** `tmp/run_concretize_experiment.sh` (v2). Runs spack under
  `setsid /usr/bin/time -v` and records three instruments:
  1. **Recorded peak** = GNU `time` `ru_maxrss` of the whole spack process tree
     (correct for GB-scale solves, incl. SIGKILLed children);
  2. **Cgroup backstop** = abort at `memory.max − 4 GiB` of the effective
     (innermost) cgroup;
  3. **Per-proc guard** = sum of resident set over the spack PGID vs `GUARD_GIB`
     (65 GiB default, login-node envelope).
  The `VmHWM`/`/proc` sampler was **abandoned** (2026-12-16): on this Cray
  kernel it intermittently reads 0 for small/file-backed processes (verified;
  see `tmp/EXPERIMENTS.md` §"Measurement instruments").
- **Guard discipline:** 65 GiB per-proc guard on login03 (≤ cap − headroom);
  slice `memory.current` checked before long runs. Aborts are clean
  (SIGKILL to the tree, exact `ru_maxrss` still reported, exit 137).
- **Fail-fast policy:** a failed/aborted run is recorded in the tables and the
  driver moves on — no debugging, no reproduction, no fixing.

## 2. Phase 0 results

### 2.1 Step-0 exploratory subset experiments (22 runs, all `ok`)

Scope per the spec methodology: the `gcc-stack` group only. Each run is a fresh
env copy (`tmp/subset-<label>/`, generated by `tmp/make_subset_envs.py`) with
selected root lines **verbatim**, same group wrapper and config sections, no
lock. Sequential on login03, guard 65 GiB. Full table in `tmp/EXPERIMENTS.md`;
summary:

| class | runs | wall | peak RSS | notes |
|---|---|---|---|---|
| Singles (10) | lammps 10.98 GiB/151 s · cp2k 10.97/156 · paraview 7.28/113 · openfoam@2606 7.20/102 · petsc 7.19/98 · qe 3.31/46 · gromacs 2.73/38 · py-torch 1.94/33 · castep 1.12/18 · openfoam-org 1.11/14 | 14–156 s | 1.11–10.98 GiB | heavy roots identified: lammps, cp2k, paraview, openfoam, petsc |
| Pairs (6) | p01 lammps+py-torch 11.61 · p02 castep+qe 3.42 · p03 paraview+cp2k 12.67 · p04 openfoam-org+gromacs 2.73 · **p05 lammps+eigen 20.10** · p06 py-torch+tmux 7.53 GiB | 42–267 s | 2.73–20.10 GiB | **p05 anomaly** (below) |
| Chunks (3) | c01 heavy-4 13.50 · c02 apps-6 19.59 · c03 mixed-6 11.29 GiB | 189–300 s | 11.29–19.59 GiB | |
| Candidate sub-groups (3) | **gA heavy-apps (9 roots) 22.68** · gB libs+python (11) 19.33 · gC utils (6) 3.61 GiB | 60–441 s | 3.61–22.68 GiB | cover all 26 roots exactly once; measured independently (no `needs`) = worst case |

**Key findings:**

1. **All 22 runs completed `ok`** — the login-node envelope handles every
   gcc-stack subset with large headroom (max 22.68 GiB vs 65 GiB guard).
2. **Memory scaling is NOT additive — combination spikes are real.**
   - `p05` (lammps+eigen, 2 roots) = **20.10 GiB ≈ 2× lammps alone** (10.98).
     Mechanism visible in the lock: lammps's eigen dep resolves to 3.4.1 and
     cannot unify with the root's pinned eigen@5.0.1 → version-duplicate +
     unification exploration under `unify: when_possible` goes superlinear
     (clean single-threaded solve — genuine solver memory, not artifact).
   - `p03` (paraview+cp2k) 12.67 GiB > max(7.28, 10.97).
   ⇒ Subset peaks cannot be summed to predict the 26-root group; only full-env
   measurements decide.
3. **Candidate Phase 3 split validated:** gA/gB/gC (9/11/6 roots) each solve
   well under budget independently — boundaries reasonable; final split design
   needed user sign-off (given 2026-12-17, with `needs` chain c→b→a).

### 2.2 Baseline (full environment, all 40 roots)

| run | envelope / guard | outcome |
|---|---|---|
| `baseline-20261216` | compute node (Slurm job 922883, 37.9 GiB cap), guard 34 GiB | ABORTED at 1329 s, ≥ 36.3 GiB; only the 3 small groups ran. **Superseded — wrong envelope** (cannot validate the < 60 GB login-node goal). |
| `baseline-login03-20261216` | **login03, guard 65 GiB (authoritative)** | **ABORTED** at 1019 s; peak **75,166,160 KiB = 71.69 GiB** (ru_maxrss at abort; statm guard sampler 71.63 GiB — consistent). Killed ~3.9 GiB below the slice cap; **did NOT complete.** |

**Decision gate (plan.md §2): RESOLVED — peak ≥ 60 GiB → apply levers.** The
OOM is reproducible, not load-related. Attribution: the compute-node run showed
the 3 small groups alone reaching ~12 GiB, and CPython does not return freed
heap between groups — consistent with **cumulative footprint across sequentially
solved groups plus the large coupled `gcc-stack` solve**. Per-group progress was
not observable in-run (stdout buffering; group order non-deterministic).
Details: `CONCRETIZATION_BASELINE.md` §2.

### 2.3 Solver internals (Phase 0 item 3)

Single-root probes on login03 (`spack solve <root> --deprecated --stats
--timers`, measurement scope; spec strings verbatim in `tmp/solver-internals/`):

| root | wall | outcome |
|---|---|---|
| castep@26.11 %%gcc | 14 s | solved (35 build deps; target=zen5 honored) |
| py-torch@2.13.0 … | 31 s | solved |
| lammps@20260704 +~50 variants | 145 s | solved |

**Tooling limitations (1.2.2), recorded not debugged (fail-fast):**
`--timers`/`--stats` emit nothing on the `unify: when_possible`
(`solve_in_rounds`) path; `--show asp` is broken for `spack solve` in 1.2.2
(treats `asp` as a positional spec). The memory/time profiles of these roots
come from the real `-fU` single-root runs (s01–s03) above, which is what the
plan designates as the source.

## 3. Phase 1 results (config levers, one at a time)

Each lever on its own full-env copy (`tmp/phase1-*`, created by
`tmp/make_phase_variants.py` from the baseline copy), same harness/scope/guard,
driven by `tmp/phase1-driver.sh` (all runs completed; log
`tmp/experiment-logs/phase1-driver.out`):

| # | lever | wall (to abort) | peak at abort | outcome / verdict |
|---|---|---|---|---|
| 1 | `static_analysis: true` | 1043 s | **68.85 GiB** | ABORTED (65 GiB guard). Only ~2.8 GiB below baseline: **insufficient alone**. |
| 2 | `timeout: 7200` + `error_on_timeout: true` | 1171 s | **72.18 GiB** | ABORTED. Bounds only the clingo *solve* phase — **not a memory lever**; kept as a hang guard for production, not for OOM. |
| 3 | `compiler_mixing: false` | 987 s | **72.30 GiB** | ABORTED. No better than baseline: **insufficient alone**. |
| 4 | `duplicates: {strategy: none}` *(Phase 2 item, same driver)* | 874 s | **68.69 GiB** | ABORTED. **Best single lever measured** (~3 GiB below baseline) — still above guard and the 60 GiB target. |
| 5 | `unify: false` (process pool) *(Phase 2)* | 4 s | 0.05 GiB | **FAILED (infrastructure)** — exit 3, `[Errno 13] Permission denied` when the concretization workers start; solve never ran. The opencode sandbox blocks the multiprocessing pool (single-process solves all work from here). Recorded per fail-fast, not debugged. |
| 6 | `unify: false -j 1` *(Phase 2)* | 2 s | 0.06 GiB | **FAILED (infrastructure)** — same cause (the `-j 1` path also spawns a solver worker). |

**Verdict: no single config lever brings the full 40-root solve under the
65 GiB guard (let alone the 60 GiB target).** All aborted runs climbed past the
guard before completing, in the large-solve phase. Re-running the two
`unify: false` variants outside the sandbox is only worth it on explicit
request: the plan itself rates pool mode as likely *worse* than the coupled
solve (peak = baseline + concurrent per-root solves).

**Phase 1 item 5 — workflow guardrails (DONE, zero-risk):**

- `0.3/README.md` — new section **"Concretization workflow and memory guard"**:
  incremental vs full-resolve workflow, `--fresh-roots` semantics, never
  `rm spack.lock` casually, the harness + guard values, concretization-cache
  hygiene, and a note that `'splice:':` is documented override syntax, not a
  typo.
- `0.3/build_cse_environment.sh` — comment documenting that its
  `spack concretize --deprecated` is the cheap lock-present path and must
  **not** get `-fU`; full re-solves peak above 70 GiB and need the guard.
- **Phase 1 item 6 (success = full re-solve < ~50 GiB): NOT met** — see table;
  the remaining lever was the Phase 3 structural split (§4) — subsequently also
  insufficient.

## 4. Phase 3 results — structural split of `gcc-stack` (2026-12-17)

Two user-approved variants, both full-env from-scratch runs on login03
(same harness/scope/guard 65 GiB). **Design:** the 26 `gcc-stack` roots split
into `gcc-stack-c` (utils, 6: cmake metis parmetis eigen tmux subversion),
`gcc-stack-b` (libs+python, 11: petsc hpctoolkit hpcviewer wannier90 nco libxc
mpifileutils python python-venv py-mpi4py likwid) and `gcc-stack-a` (heavy
apps, 9: lammps py-torch castep quantum-espresso cp2k gromacs openfoam-org
openfoam paraview); the other 3 groups and all config sections byte-identical;
all root lines verbatim (env copies `tmp/phase3-split-needs/`,
`tmp/phase3-split-noneeds/`; generators/drivers in `tmp/`).

| row | variant | wall (to abort) | peak at abort | outcome |
|---|---|---|---|---|
| 7 | split **+ `needs` chain c→b→a** | 1011 s | **72.04 GiB** (ru_maxrss 75,542,400 KiB) | **ABORTED** — ≈ baseline (≥ 71.69 GiB) |
| 8 | split, **no `needs`** (independent groups — the step-0-validated configuration) | 909 s | **72.58 GiB** (ru_maxrss 76,109,776 KiB) | **ABORTED** — ≈ baseline |

Group progress per the run logs (headers; stdout buffering limits certainty):

- Row 7: gcc-stack-c → cce → intel → aocc → **gcc-stack-b** — killed during/just
  after the gB solve; `gcc-stack-a` never started.
- Row 8: gcc-stack-c → aocc → intel → **gcc-stack-b** — killed during/just
  after the gB solve; `cce-stack` and `gcc-stack-a` never started.

**Findings:**

1. **The wall is structure-independent.** Baseline 71.69 / split+needs 72.04 /
   split-no-needs 72.58 GiB — spread < 1 GiB across three different env
   structures. Neither the grouping nor the `needs` edges affect the peak; the
   wall is set by the *total sequential work in one Python process*.
2. **The `needs`-injection hypothesis is rejected.** Row 8 removed the injection
   entirely (step-0 measured gB alone, fresh process, at 19.33 GiB), yet the run
   still reached 72.58 GiB. The predicted ~57.6 GiB floor (small groups +
   3.61 + 19.33 + 22.68 under full retention) did **not** materialise.
3. **Dominant term: cross-group heap accumulation.** All variants solve the same
   total work sequentially in one process and CPython does not return freed heap
   between groups. The three non-gcc groups are *not* light: cce/aocc/intel-stack
   are petsc@3.26.0-centred stacks (4/4/6 roots incl. petsc + metis + parmetis +
   eigen [+ libxc + wannier90 for intel]); step-0 measured gcc's petsc alone at
   **7.19 GiB**. ~15–20 GiB retained each is consistent with the observed peaks
   (row 8 died at: gC + aocc + intel retained + gB in progress ≈ 72.6 GiB).
   The earlier compute-node attribution ("3 small groups ≈ 12 GiB") was a
   wrong-envelope artifact.
4. **The step-0 per-group numbers (gC 3.61 / gB 19.33 / gA 22.68 GiB) are only
   realisable in fresh processes.** Spack 1.2.2 has **no per-group concretize
   CLI** (verified against `spack concretize --help`: only `--fresh-roots`,
   `--reuse`, `-U`, `-f`, `-j`, `--test`), and the manifest must keep all 40
   roots verbatim → a first full from-scratch solve is necessarily one process.

**Conclusion:** under the current constraints (single env, 40 roots verbatim, no
upstreams, Spack 1.2.2, `-fU` full-resolve protocol), **the < 60 GiB
from-scratch goal is not reachable on the 75.5 GiB login slice with the levers
tried.** The live env was never touched by this phase. Full detail:
`tmp/EXPERIMENTS.md` §Phase 3 / §Phase 3b.

## 5. Status at time of writing (updated 2026-12-17 ~16:20 UTC)

- **Phase 3 (structural split): both variants ABORTED — see §4** (72.04 /
  72.58 GiB ≈ baseline; the ~72 GiB wall is structure-independent;
  accumulation, not `needs`, is the dominant term).
- **Acceptance criteria status:** from-scratch < 60 GiB — **not met; assessed
  unreachable on the login slice with the levers tried** (best measured: 68.69
  GiB, coupled solve with `duplicates: none`; every structural variant ≥ 71.69
  GiB); spec methodology — **done** (step 0 before baseline); nothing built —
  **true so far**; single env — **true**; explicit specs respected — **true**
  (verbatim root lines in every copy); docs — **done** (README + build
  script); results table — **kept up to date** (`tmp/EXPERIMENTS.md`,
  `plan.md`, `results.tsv`).

## 6. Conclusions & next steps

1. **Baseline OOM confirmed and attributed:** coupled 26-root `gcc-stack` solve
   + cross-group heap accumulation in one process; no single root is the sole
   driver, and no single config lever is sufficient.
2. **The structural lever does not fix it:** split+needs (72.04 GiB) and
   split-without-needs (72.58 GiB) both aborted ≈ the baseline's ≥ 71.69 GiB,
   each dying around `gcc-stack-b`. Spread across the three variants < 1 GiB →
   the wall is set by the *total sequential work in one process*, not by the
   grouping or the `needs` edges.
3. **The < 60 GiB from-scratch goal is not reachable on the 75.5 GiB login
   slice within the current constraints** (single env, 40 roots verbatim, no
   upstreams, Spack 1.2.2, `-fU` full-resolve protocol). Remaining levers are
   weak or protocol-changing:
   - `unify: true` — untested, but evidence says it UNSATs here (p05 showed
     lammps's eigen dep cannot unify with the pinned eigen@5.0.1 — Spack's own
     error text points back to `when_possible` for exactly this case);
   - split + `duplicates: none` — the plan's literal item; the lever measured
     only ~3 GiB (68.69 GiB coupled) → expected ≈ 66–69 GiB, still over guard;
   - **workflow change (best-supported):** the documented incremental workflow
     (lock present; no `-fU`) keeps every solve small — it is the path the
     README guardrails already prescribe; a full `-fU` refresh would need a
     larger envelope (it cannot run on this login slice at any guard value,
     since even the cgroup backstop at 71.5 GiB fires before completion).
4. **Pending user decision:** (a) conclude + validate the incremental
   production path with one cheap run; (b) test `unify: true` anyway (decisive,
   likely UNSAT); (c) test split + `duplicates: none` (plan-literal, expected
   to fail); (d) stop experimenting and finalise the conclusions above.
   If any variant ever passes: apply it to the **live** env (final, deliberate,
   reviewed step), validate the lock (`spack find`, explicit-spec check), and
   refresh docs/modules as needed.
