#!/bin/bash
#SBATCH --job-name=pr-extra-data
#SBATCH --partition=class
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --time=00:45:00
#SBATCH --output=logs/pr-extra-data-%j.out
#SBATCH --error=logs/pr-extra-data-%j.err
# Submit from the home-filesystem repository root. Pass a NEW BeeGFS directory.
# c11 exposes its entire 16-core batch affinity mask; reserve all 16 CPU slots.
# Compilation still uses only four concurrent compiler processes.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
DATA=${1:?Pass a new directory under /mnt/beegfs/snaik4/}
case "$DATA" in /mnt/beegfs/snaik4/*) ;; *) echo 'Use your BeeGFS directory' >&2; exit 1 ;; esac
if [[ -e $DATA ]]; then echo "Refusing to overwrite existing data: $DATA" >&2; exit 1; fi
python3.11 scripts/check_arc_allocation.py
export OMP_DYNAMIC=FALSE OMP_THREAD_LIMIT="$SLURM_CPUS_PER_TASK"
g++ --version
python3.11 --version
make CXX=g++ -j4 all build/test_pagerank
./build/test_pagerank
python3.11 tests/test_cli.py --binary build/pagerank
mkdir -p "$DATA"
df -h "$DATA"
for kind in uniform skewed; do
    python3.11 scripts/generate_graph.py --kind "$kind" --seed 548 \
        --vertices 1000000 --edges 10000000 --output "$DATA/pr-${kind}-1m-10m.mtx"
done
# Reviewed public directed datasets: 103,689 and 5,105,039 edges, respectively.
# Preserve raw numeric IDs, including gaps, as documented by the graph loader.
python3.11 scripts/fetch_dataset.py wiki-Vote --directory "$DATA/real"
python3.11 scripts/fetch_dataset.py web-Google --directory "$DATA/real"
sha256sum "$DATA"/*.mtx "$DATA"/real/*.txt > "$DATA/SHA256SUMS"
ls -lh "$DATA"/*.mtx "$DATA"/real/*.txt
echo "PREPARATION COMPLETE: $DATA"
