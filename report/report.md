# Optimizing PageRank on Multicore CPUs: Scheduling, Load Balancing, and Memory Locality

Smita Naik — CSC 548, NCSU — Fall 2026

## Scope of this original-campaign summary

This study evaluates serial, static, dynamic, guided, and edge-balanced PageRank on multicore CPUs. The original analyzed ARC campaign contains 2,310 primary timing measurements, 216 instrumented measurements, and 924 same-node locality measurements. Its five synthetic graph families have 100,000 vertices and 1,000,000 edges. Additional collected ARC data cover larger synthetic graphs, two public networks, close/spread affinity, and hardware counters. Results identify workload-dependent tradeoffs rather than a universally best scheduler.

Implementation correctness and local sanitizer validation are documented in [local validation](local-validation.md). The original ARC results, hardware metadata, and both configuration-ranking definitions are summarized in the [measured performance summary](../results/performance_summary.md). The complete analysis, including larger/public graphs, affinity and `perf`, is contained in the final ACM report and summarized in the repository performance summary. This Markdown document summarizes the original ARC campaign; its original tables are retained rather than presented as the whole final study. See the [extension performance summary](../results/performance_summary.md#real-graph-and-larger-graph-extension).

The analyzed extension includes Wiki-Vote, web-Google, uniform and skewed graphs with 1,000,000 vertices and 10,000,000 edges, and close/spread timings in `results/affinity-358070/`. It adds 1,782 usable graph timings and 1,008 affinity timings. The large-skewed job timed out after 456 measurements: its six complete 66-configuration blocks are analyzed, with the incomplete seventh block excluded in full. The separate `perf` run measures the whole process, including loading and setup; its multiplexed events are supporting observations, not kernel-only evidence or proof of a cache mechanism.

## Problem and research questions

PageRank's pull update traverses incoming edges while reading a source-indexed contribution vector. Irregular indegrees make equal-vertex partitions unequal in work. Dynamic scheduling can redistribute rows at a runtime cost; contiguous edge-balanced partitions trade preprocessing for stable ownership. This project asks which strategy is fastest under controlled graph distributions, how its scalability changes with thread count, and what load and memory evidence explains the change.

## Method

The implementation uses incoming CSR, double precision, uniform initialization, damping 0.85, double buffering, inverse outdegree caching and uniform dangling redistribution. Duplicate edges are preserved as parallel edges. The serial reference shares the arithmetic and storage optimizations with the parallel versions. The five execution strategies differ in update ownership, not in the PageRank formula. The contribution loop is statically partitioned for every parallel strategy.

Static/dynamic/guided use OpenMP runtime scheduling; edge-balanced lower-bounds incoming-degree prefix targets and assigns one contiguous range per actual worker. These partitions are reused across iterations. All parallel solvers use one persistent team and three synchronization barriers per iteration. Numerical agreement is checked with a serial solve; small graphs additionally use analytic answers and an independent dense oracle. Verification requires L1 error at most 1e-8 and Linf error at most 1e-9 against serial. See [implementation details](../docs/algorithm.md).

## Experimental design

The primary study compares uniform, skewed, hub, local, and local-permuted graphs. OpenMP thread counts are 1, 2, 4, 8, and 16. Static, dynamic, and guided scheduling use chunk parameters 0, 16, 64, and 256; parameter 0 means static block scheduling or the runtime's dynamic/guided default of 1. Serial has one p=1 configuration, while edge-balanced has one configuration per thread count. Each graph therefore has 66 configurations and seven repeat blocks, or 462 measurements.

Every measured solve uses 100 fixed iterations, one warmup, and a separate serial verification. Configuration order is shuffled within each repeat block. Builds use GCC 12.4.0 with `-O3 -std=c++17 -Wall -Wextra -Wpedantic -fopenmp`. The environment sets `OMP_DYNAMIC=FALSE`, `OMP_PLACES=cores`, and `OMP_PROC_BIND=close`. Kernel time excludes graph loading and solve setup; total solve time includes allocation, initialization, partition construction, and team entry/exit. Neither includes result validation or graph IO.

| Graph or experiment | Node | CPU model | Sockets × cores/socket | Threads/core |
| --- | --- | --- | --- | --- |
| Uniform and skewed primary runs | c11 | Xeon Silver 4110 | 2 × 8 | 2 |
| Hub primary run | c12 | Xeon Silver 4110 | 2 × 8 | 1 |
| Local primary run | c13 | Xeon Silver 4110 | 2 × 8 | 1 |
| Local-permuted primary run | c14 | Xeon Silver 4110 | 2 × 8 | 1 |
| Profiling and controlled locality | c11 | Xeon Silver 4110 | 2 × 8 | 2 |

The shared processor model does not make these runs a controlled comparison across graphs: recorded SMT modes and nodes differ. Each speedup uses the serial baseline from the same graph and repeat block. Specifically, speedup is the median of seven block-paired `T_serial / T_variant` ratios, and efficiency is that value divided by actual p. It is not generally the ratio of two median runtimes. The plots retain original bootstrap speedup intervals and observed runtime min–max ranges, with no outlier removal.

## Scheduling and scaling results

The following configurations minimize median kernel runtime among the measured p=16 candidates. Selection and reporting use the same samples, so these are exploratory tuning outcomes rather than held-out demonstrations of optimality.

| Graph | Lowest-runtime configuration | Median kernel ms | Paired speedup | Efficiency |
| --- | --- | --- | --- | --- |
| Uniform | Edge-balanced | 25.038 | 8.702× | 54.39% |
| Skewed | Dynamic, chunk 16 | 80.570 | 3.144× | 19.65% |
| Hub | Dynamic, chunk 256 | 172.392 | 1.373× | 8.58% |
| Local | Edge-balanced | 15.757 | 11.023× | 68.90% |
| Local-permuted | Static blocks | 25.936 | 7.722× | 48.26% |

Ranking by highest paired speedup instead selects edge-balanced on skewed (3.255×, 80.867 ms) and dynamic chunk 64 on hub (1.428×, 174.152 ms). The rankings differ because medians and division do not commute. The small timing differences between these candidates should not be interpreted as statistically decisive scheduler superiority.

![Strong scaling with fixed scheduler configurations](../plots/arc/comparison/speedup-fixed.png)

The fixed-configuration comparison uses static blocks, dynamic chunk 64, guided chunk 64, and edge-balanced at every graph and thread count. It does not join a different winning chunk at each point. Uniform and local scale substantially better than hub in their respective runs. Static blocks and edge-balanced are both competitive on relatively regular graphs; imbalance becomes more important on skewed rows. Dynamic chunk 1 is costly in these measurements, while larger chunks reduce that penalty. Runtime dispatch and scattered ownership are plausible explanations, but the separate whole-process counters do not isolate a scheduling or cache cause.

Local p=16 edge-balanced has a runtime coefficient of variation of 0.481. Its median is useful, but the wide observed range makes a single timing inadequate. The [chunk sensitivity](../plots/arc/comparison/chunk-sensitivity-16.pdf) and [variability](../plots/arc/comparison/runtime-variability-16.pdf) figures retain the other tested configurations and noisy samples. Differences between graph families are not attributed solely to graph structure because their primary runs are on different nodes/SMT configurations.

## Load balancing results

Profiling job 341576 measures skewed and hub separately from the primary timing runs, using three repeats and chunks 0 and 64. The table reports p=16 medians of cumulative per-thread maximum/mean ratios. Update time includes dispatch and reduction completion before the explicit update barrier; it is not an isolated arithmetic or barrier-wait measurement.

| Graph | Policy | Assigned-edge max/mean | Update-time max/mean |
| --- | --- | --- | --- |
| Skewed | Static blocks | 13.820 | 7.072 |
| Skewed | Dynamic 64 | 1.593 | 1.183 |
| Skewed | Edge-balanced | 2.164 | 3.580 |
| Hub | Static blocks | 14.496 | 7.481 |
| Hub | Dynamic 64 | 1.700 | 1.246 |
| Hub | Edge-balanced | 14.395 | 8.945 |

Skewed contains a row with 135,227 incoming edges; average edge work at p=16 is 62,500. Since the algorithm never splits a row, the fixed-partition max/mean lower bound is `135227 / 62500 = 2.163632`, attained by edge-balanced. Hub contains a row with 899,696 incoming edges, giving the corresponding bound `899696 / 62500 = 14.395136`, also attained. Edge balancing therefore reaches its row-granularity limit rather than guaranteeing equal work.

Dynamic scheduling can move the heavy row between workers on different iterations. Consequently, a low ratio of cumulative edge counts does not prove that each individual iteration was balanced or that the hub row was divided. Similarly, a smaller assigned-edge ratio does not guarantee faster execution: in the instrumented skewed run, dynamic 64 takes 102.661 ms versus 80.344 ms for edge-balanced despite its lower cumulative edge ratio. Scheduler cost and memory access are candidate contributors; the counters alone do not isolate them. Profiling times are not used to estimate instrumentation overhead against primary runs on other nodes.

## Locality results

Job 341577 measures local and local-permuted in the same job on c11 with seven repeats, preserving the recorded binary, parameters, and node configuration. The table holds scheduler and chunk fixed at p=16 and divides the two measured median runtimes.

| Policy | Local kernel ms | Permuted kernel ms | Permuted/local |
| --- | --- | --- | --- |
| Static blocks | 14.499 | 25.558 | 1.763 |
| Dynamic 64 | 27.468 | 27.991 | 1.019 |
| Guided 64 | 17.760 | 26.056 | 1.467 |
| Edge-balanced | 14.189 | 24.778 | 1.746 |

![Locality runtime ratios within the same ARC job](../plots/arc/comparison/locality-runtime-ratio.png)

Relabeling is associated with higher median runtime, particularly for static and edge-balanced scheduling. This is consistent with a contribution-vector locality effect, but relabeling also changes row ordering and worker assignment. Same-node elapsed times do not directly measure cache misses or DRAM bandwidth. The graphs have matching recorded vertex/edge counts and degree statistics; the uncommitted original edge files were not independently checked for exact isomorphism during local figure generation. The ratio plot's shading is an extreme min/max ratio range, not a confidence interval.

## Threats to validity and limitations

Reduction ordering can change low bits or convergence iteration counts, so scaling uses fixed iterations and checks numerical tolerance rather than bitwise identity. Warmups and serial verification produce warm repeated-solve conditions. Three profiling repeats give limited information about variability. Observed winner selection can overstate the performance expected on new repetitions.

The original analysis in this Markdown summary uses one synthetic graph size. The final ACM report also analyzes larger synthetic graphs, real graphs, same-node close/spread timings, and whole-process hardware-counter data. The close and spread phases ran sequentially in that order, leaving temporal drift as a possible confounder. Whole-process counters cannot be treated as isolated PageRank-kernel measurements. Graph and buffer initialization are serial first-touch operations; worker placement and NUMA page placement were not independently established. Logical edge throughput is not measured memory bandwidth. Node/SMT differences remain a confounder across the five primary graph runs: c11 reports SMT=2, whereas c12–c14 report SMT=1.

## Conclusions

Scheduling choice depends on graph structure, chunk size, and the costs of balancing work. Edge-balanced reaches high observed speedup on regular/local graphs and substantially reduces the assigned-edge imbalance of skewed rows. Dynamic scheduling with a suitable chunk achieves the lowest observed median runtime on skewed and hub, while static blocks are fastest on the permuted-local graph. A dominant incoming row remains indivisible under every variant, limiting the benefit of adding workers.

The same-node locality experiment links relabeling to runtime differences under fixed configurations, but it does not identify a cache-miss mechanism. The analyzed measurements support workload-specific conclusions and explicit limitations. The final ACM report extends the analysis to larger/public datasets, affinity timings, and whole-process counters while retaining these causal limitations.

## References

- [Approved proposal](../Smita_Naik_Parallel_System_Proposal.pdf).
- [OpenMP specification](https://www.openmp.org/specifications/) and [reduction semantics](https://openmp.org/spec-html/5.2/openmpsu52.html).
- [NIST Matrix Market format](https://math.nist.gov/MatrixMarket/formats.html).
- [SNAP Wikipedia vote data](https://snap.stanford.edu/data/wiki-Vote.html) and [Google web graph](https://snap.stanford.edu/data/web-Google.html); include their requested dataset citations in the final submission.
- [NCSU parallel job guidance](https://hpc.ncsu.edu/RunningJobs/Parallel.php) and [scheduler transition status](https://hpc.ncsu.edu/RunningJobs/Status.php).
