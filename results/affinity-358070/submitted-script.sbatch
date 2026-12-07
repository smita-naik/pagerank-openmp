#!/bin/bash
#SBATCH --job-name=pr-affinity
#SBATCH --partition=class
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --time=02:00:00
#SBATCH --output=logs/pr-affinity-%j.out
#SBATCH --error=logs/pr-affinity-%j.err
# Direct execution in one batch allocation: no job-step launcher is used.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
python3.11 scripts/check_arc_allocation.py
export OMP_DYNAMIC=FALSE OMP_PLACES=cores
export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK" OMP_THREAD_LIMIT="$SLURM_CPUS_PER_TASK"
# Runtime binding diagnostics go to stderr, saved by benchmark.py in commands.jsonl.
export OMP_DISPLAY_AFFINITY=TRUE
THREADS=$(python3.11 -c 'import os; n=int(os.environ["SLURM_CPUS_PER_TASK"]); print(",".join(str(p) for p in [1,2,4,8,16] if p<=n))')
GRAPHS=(data/pr-local-100k-1m.mtx data/pr-local-permuted-100k-1m.mtx)
for graph in "${GRAPHS[@]}"; do
    if [[ ! -r $graph ]]; then echo "Missing graph: $graph" >&2; exit 1; fi
done
if [[ ! -x build/pagerank ]]; then echo 'Run the preparation job first to build PageRank' >&2; exit 1; fi
ROOT="results/affinity-${SLURM_JOB_ID}"
mkdir "$ROOT"
cp "$0" "$ROOT/submitted-script.sbatch"
lscpu > "$ROOT/hardware.txt"
taskset -pc $$ >> "$ROOT/hardware.txt"
sha256sum build/pagerank "${GRAPHS[@]}" > "$ROOT/input-sha256.txt"
printf 'Policy order: close then spread; configuration order randomized within each policy.\n' > "$ROOT/order.txt"
for binding in close spread; do
    export OMP_PROC_BIND="$binding"
    python3.11 scripts/benchmark.py --graph "${GRAPHS[0]}" --graph "${GRAPHS[1]}" \
        --threads "$THREADS" --chunks 0,64 --iterations 100 --tolerance 0 \
        --warmup 1 --repeats 7 --output "$ROOT/$binding"
    python3.11 scripts/analyze.py "$ROOT/$binding/raw.jsonl" --output "$ROOT/$binding/summary.csv"
    python3.11 scripts/analyze.py "$ROOT/$binding/raw.jsonl" --metric total_seconds --output "$ROOT/$binding/total-summary.csv"
done
sha256sum -c "$ROOT/input-sha256.txt"
# Hardware counters are separate from both primary timing datasets.
export OMP_PROC_BIND=close OMP_DISPLAY_AFFINITY=FALSE
if command -v perf >/dev/null 2>&1; then
    if python3.11 scripts/profile.py --output "$ROOT/perf" --repeats 3 -- \
        --graph "${GRAPHS[0]}" --strategy edge-balanced --threads "$SLURM_CPUS_PER_TASK" \
        --iterations 1000 --tolerance 0 > "$ROOT/perf-wrapper.log" 2>&1; then
        echo 'perf exited successfully; inspect event support and multiplexing in perf/perf.csv' > "$ROOT/counter-status.txt"
    else
        code=$?
        echo "perf failed (exit $code); inspect perf-wrapper.log and perf metadata. No permissions were changed." > "$ROOT/counter-status.txt"
    fi
else
    echo 'perf is not installed; no hardware-counter measurements were collected.' > "$ROOT/counter-status.txt"
fi
cat "$ROOT/counter-status.txt"
echo "AFFINITY STUDY COMPLETE: $ROOT"
