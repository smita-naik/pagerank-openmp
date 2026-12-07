# ARC PageRank performance summary

All values come from the committed ARC measurements. The source CSVs and raw files were left unchanged. The first two tables summarize the original five-graph campaign; the extension and affinity sections below cover the additional completed analyses.

## Original campaign: highest reported paired speedup at 16 threads

Selection maximizes the reported median **paired serial speedup**, using the same seven repeats for tuning and reporting. This is exploratory selection, not held-out evidence of a universally best configuration. Chunk 0 is static block scheduling or dynamic/guided default 1. Edge-balanced does not use a chunk.

| Graph | Node | Strategy | Chunk | Median kernel ms | Paired speedup | Efficiency | Speedup interval |
| --- | --- | --- | --- | --- | --- | --- | --- |
| uniform | c11 | edge-balanced | 0 | 25.038 | 8.702× | 54.39% | 8.558–8.928 |
| skewed | c11 | edge-balanced | 0 | 80.867 | 3.255× | 20.34% | 3.135–3.458 |
| hub | c12 | dynamic | 64 | 174.152 | 1.428× | 8.93% | 1.330–1.558 |
| local | c13 | edge-balanced | 0 | 15.757 | 11.023× | 68.90% | 10.734–12.085 |
| local-permuted | c14 | static | 0 | 25.936 | 7.722× | 48.26% | 7.429–8.191 |

Speedup = median over repeat blocks of `T_serial(block) / T_parallel(block)`; efficiency = speedup / p. It is **not** generally serial median divided by parallel median. Intervals are the original seeded bootstrap percentile intervals from `scripts/analyze.py`.

## Original campaign: lowest median kernel runtime at 16 threads

Runtime minimization gives different winners on skewed and hub, because ratios and medians do not commute. Both rankings are shown instead of silently changing the definition of best.

| Graph | Strategy | Chunk | Median kernel ms | Paired speedup | Efficiency |
| --- | --- | --- | --- | --- | --- |
| uniform | edge-balanced | 0 | 25.038 | 8.702× | 54.39% |
| skewed | dynamic | 16 | 80.570 | 3.144× | 19.65% |
| hub | dynamic | 256 | 172.392 | 1.373× | 8.58% |
| local | edge-balanced | 0 | 15.757 | 11.023× | 68.90% |
| local-permuted | static | 0 | 25.936 | 7.722× | 48.26% |

## Real-graph and larger-graph extension

The extension analysis uses **1,782 usable measurements**: 462 each for Wiki-Vote, web-Google and uniform-1M, plus 396 from six complete skewed-1M repeat blocks. All four jobs ran on c11. An additional 60 measurements from the incomplete seventh skewed block remain preserved but are excluded in full. These are seven-repeat studies except skewed-1M, which uses six repeats for every configuration.

The following rows minimize median kernel time among the measured p=16 candidates, using the same exploratory selection rule as the original runtime table:

| Graph | Strategy | Chunk | Repeats | Median kernel ms | Paired speedup | Source directory |
| --- | --- | --- | --- | --- | --- | --- |
| Wiki-Vote | static | 64 | 7 | 6.431 | 2.477× | [full-358066-wiki-Vote.txt](full-358066-wiki-Vote.txt/) |
| web-Google | edge-balanced | 0 | 7 | 297.174 | 8.502× | [full-358067-web-Google.txt](full-358067-web-Google.txt/) |
| uniform-1M | edge-balanced | 0 | 7 | 462.644 | 9.014× | [full-358068-pr-uniform-1m-10m](full-358068-pr-uniform-1m-10m/) |
| skewed-1M | edge-balanced | 0 | 6 | 946.990 | 4.547× | [full-358069-pr-skewed-1m-10m](full-358069-pr-skewed-1m-10m/) |

For skewed-1M, dynamic chunk 64 reaches 1.967×, but tuned dynamic chunk 16 reaches **2.527×**. Thus 1.97× is a fixed-configuration comparison, not an upper bound for all tested OpenMP schedules/chunks. The original incomplete run has no final summary; the six-repeat values above are derived from raw blocks 0–5 without modifying the collected files.

The two larger synthetic graphs each have 1,000,000 vertices and 10,000,000 edges. Loaded Wiki-Vote has 8,298 represented IDs and 103,689 edges; web-Google has 916,428 represented IDs and 5,105,039 edges. Public edge lists retain ID gaps as isolated/dangling vertices, so represented counts differ from active-node counts in densely remapped versions.

## Affinity and whole-process hardware counters

Job [358070](affinity-358070/) contains **1,008 verified affinity timings**: [504 close](affinity-358070/close/) and [504 spread](affinity-358070/spread/), on the same c11 node with matching executable and graph hashes. Each policy measures both local and local-permuted graphs with seven repeat blocks, five thread counts, and chunks 0/64. Close was measured first, then spread; matching hardware does not remove possible temporal drift between phases.

For the local-permuted graph and the four fixed configurations (static blocks, dynamic 64, guided 64, edge-balanced), the spread slowdown relative to close is:

| Threads | Minimum across fixed configurations | Maximum across fixed configurations |
| --- | --- | --- |
| 2 | 35.99% | 44.63% |
| 4 | 26.47% | 29.80% |
| 8 | 31.05% | 37.02% |
| 16 | 0.30% | 1.61% |

Thus the reported 26–45% range at 2–8 threads applies to those fixed configurations, not every tested chunk. Saved affinity output supports worker placement on different sockets under spread; NUMA page allocation and a remote-read/cache mechanism were not independently measured.

The separate [perf experiment](affinity-358070/perf/) uses three process repetitions, local graph, edge-balanced, 16 threads and 1,000 iterations. `perf stat` reports **1.75 instructions per cycle** and **16.434% cache misses/references**. All six requested events contain numeric counts, but their running fractions are only **66.86–83.38%**, so counts are multiplex-scaled. These are user-space, **whole-process** events including graph loading, allocation and initialization, not kernel-only measurements. No matched permuted-graph counter experiment exists; these ratios do not establish the cause of the locality penalty.

## Campaign accounting

The analyzed campaign has **6,024 uninstrumented timings**: 2,310 original graph timings + 924 same-node locality timings + 1,782 extension timings + 1,008 affinity timings. The **216 instrumented workload profiles** and three separate `perf` process repetitions are reported separately. Pilot/smoke runs and the excluded 60-record partial block are not included in the timing total.

## Hardware and evidence boundaries

| Run | Measurements | Node | CPU model | Sockets × cores/socket | Threads/core |
| --- | --- | --- | --- | --- | --- |
| full-341571-pr-uniform-100k-1m | 462 | c11 | Intel(R) Xeon(R) Silver 4110 CPU @ 2.10GHz | 2 × 8 | 2 |
| full-341570-pr-skewed-100k-1m | 462 | c11 | Intel(R) Xeon(R) Silver 4110 CPU @ 2.10GHz | 2 × 8 | 2 |
| full-341572-pr-hub-100k-1m | 462 | c12 | Intel(R) Xeon(R) Silver 4110 CPU @ 2.10GHz | 2 × 8 | 1 |
| full-341573-pr-local-100k-1m | 462 | c13 | Intel(R) Xeon(R) Silver 4110 CPU @ 2.10GHz | 2 × 8 | 1 |
| full-341574-pr-local-permuted-100k-1m | 462 | c14 | Intel(R) Xeon(R) Silver 4110 CPU @ 2.10GHz | 2 × 8 | 1 |
| profile-341576 | 216 | c11 | Intel(R) Xeon(R) Silver 4110 CPU @ 2.10GHz | 2 × 8 | 2 |
| locality-341577 | 924 | c11 | Intel(R) Xeon(R) Silver 4110 CPU @ 2.10GHz | 2 × 8 | 2 |

- All node metadata names Xeon Silver 4110, but c11 reports SMT=2 and c12–c14 SMT=1. Cross-graph timings are independent jobs with different hardware configurations; graph structure is not the only changing factor. Each speedup uses its own graph/run serial baseline.
- Both locality graphs were measured in job 341577 on c11. This reduces node-type confounding. It does not measure cache misses or prove a memory-bandwidth mechanism. The original edge files are not committed, so exact graph isomorphism was not independently rechecked locally; their recorded n, m and degree statistics agree.
- Both close and spread timings are present in job 358070, together with separate whole-process `perf stat` data. These support the affinity/counter analysis, with multiplexing and phase-order limitations; the original 45-figure bundle covers the earlier campaign only.
- Profiling job 341576 contains only skewed and hub (3 repeats). Its instrumented runtime is kept separate from all non-profiled timing comparisons. Blank non-profiled imbalance fields remain missing.

## Observations and limitations

- Uniform/local scale much better than the hub in their respective jobs. Edge-balanced has the highest reported p=16 speedup on uniform and local. The hub remains near serial speed despite 16 workers.
- Small dynamic chunks have substantial overhead in these measurements; inspect the chunk-sensitivity panels rather than assuming dynamic scheduling is inherently slow. Runtime dispatch, scattered ownership and memory effects are possible explanations, not directly measured causes.
- Edge-balanced work metrics must be read with update-time imbalance and kernel runtime. Whole rows are indivisible, so one high-indegree hub cannot be distributed across workers by this implementation.
- Local p=16 edge-balanced has high variability (CV 0.481); min–max ranges and bootstrap intervals are retained. No outliers were removed.
- Fixed-configuration scaling uses static=0, dynamic=64, guided=64, edge-balanced=0 at every graph and thread count. No curve joins a different best chunk at each point. Separate winner charts are explicitly post-hoc tuning.
- Kernel and total solve time are separate. Derived total summaries use existing raw `total_seconds`; they exclude graph loading and include setup. They never replace the original kernel summaries.
- No confident universal winner or cache-miss explanation follows from these experiments alone.

## Reproduce and inspect

See [figure guide](../plots/README.md), [validation report](../plots/arc/validation.json), and [figure provenance](../plots/arc/figures.json).
Every measured plotted coordinate and band endpoint is traceable to a CSV row/column; derived totals, graph properties and worker ratios are stored separately under the plot output directory.
