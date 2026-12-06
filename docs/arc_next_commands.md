# Remaining ARC experiment commands

These commands extend the existing measurements; they do not overwrite them. The new batch scripts were syntax-checked locally, but have not been run on ARC. Connect the Mac to NCSU's VPN first if ARC DNS is unavailable. All CPU work below runs inside Slurm batch jobs; no job-step launcher or GPU is requested.

## Mac terminal

The new scripts are local and have not been pushed. Copy these three files directly before submitting jobs:

```sh
cd /Users/smitanaik/Desktop/NCSU/SEM3/ParallelSystems/Project/pagerank-openmp
scp scripts/check_arc_allocation.py scripts/arc_extra_data.sbatch scripts/arc_affinity.sbatch snaik4@arc.csc.ncsu.edu:/home/snaik4/pagerank-openmp/scripts/
ssh snaik4@arc.csc.ncsu.edu
```

## ARC login node: preparation submission

Keep this terminal open so the job IDs and data-directory variables remain available. Submit from the home-filesystem repository, even though large datasets will be stored on BeeGFS.

```sh
cd /home/snaik4/pagerank-openmp
mkdir -p logs
PR_NODE=c11
sinfo -p class -N -n "$PR_NODE" -o "%N %t %c"
```

Use c11 to match the original uniform/skewed runs. Stop if it is not listed in `class` or is disabled; choose another node only after recording its hardware and acknowledging any comparison limits. An allocated/busy node can leave the jobs queued.

```sh
PR_DATA="/mnt/beegfs/snaik4/pagerank-final-$(date +%Y%m%d-%H%M%S)"
PREP=$(sbatch --parsable --nodelist="$PR_NODE" scripts/arc_extra_data.sbatch "$PR_DATA")
echo "Preparation job: $PREP"
echo "Dataset directory: $PR_DATA"
squeue -u snaik4
```

This job reserves c11's 16 CPU slots to match its observed full-node batch affinity mask. Compilation uses four concurrent processes, and the existing C++ and CLI suites run within the 16-thread limit. It generates uniform and skewed graphs with 1 million vertices and 10 million edges, and downloads Wikipedia Vote and Google web graph. It refuses an existing output directory and records dataset SHA-256 hashes. Real graphs retain raw numeric IDs, including gaps; the program's vertex count may differ from the publisher's active-vertex count.

If an older copy of the script fails with `Allowed mask exposes 16 physical cores, requested 4`, no CPU work or dataset generation has started. Preserve that job's logs and retry with a command-line override:

```sh
PREP=$(sbatch --parsable --cpus-per-task=16 --nodelist="$PR_NODE" scripts/arc_extra_data.sbatch "$PR_DATA")
```

The script's original four-slot request was insufficient to match this node's exposed mask; the guard remains enabled.

After the preparation job finishes:

```sh
sacct -j "$PREP" --format=JobID,JobName,State,ExitCode,Elapsed
cat "logs/pr-extra-data-${PREP}.out"
cat "logs/pr-extra-data-${PREP}.err"
```

Continue only after `COMPLETED`, exit `0:0`, passing correctness tests and `PREPARATION COMPLETE` in stdout. If a guard or command fails, preserve and inspect these actual logs before changing the configuration.

## ARC login node: benchmark submissions

The following commands submit four **long** benchmark jobs and a matched-affinity job. Each benchmark requests one node and 16 CPU slots with a two-hour limit. They run sequentially on the chosen node to avoid overlapping our own timing jobs. Run this block only when you intend to authorize that campaign and have reviewed the successful preparation logs. Each graph has 462 measured solves, seven repeats, 100 fixed iterations and correctness verification.

```sh
J1=$(sbatch --parsable --nodelist="$PR_NODE" scripts/arc_full.sbatch "$PR_DATA/pr-uniform-1m-10m.mtx")
J2=$(sbatch --parsable --nodelist="$PR_NODE" --dependency=afterok:"${J1:?Previous submission failed}" scripts/arc_full.sbatch "$PR_DATA/pr-skewed-1m-10m.mtx")
J3=$(sbatch --parsable --nodelist="$PR_NODE" --dependency=afterok:"${J2:?Previous submission failed}" scripts/arc_full.sbatch "$PR_DATA/real/wiki-Vote.txt")
J4=$(sbatch --parsable --nodelist="$PR_NODE" --dependency=afterok:"${J3:?Previous submission failed}" scripts/arc_full.sbatch "$PR_DATA/real/web-Google.txt")
J5=$(sbatch --parsable --nodelist="$PR_NODE" --dependency=afterok:"${J4:?Previous submission failed}" scripts/arc_affinity.sbatch)
printf 'uniform=%s\nskewed=%s\nwiki=%s\ngoogle=%s\naffinity=%s\n' "$J1" "$J2" "$J3" "$J4" "$J5"
```

The matched-affinity job uses the existing local and local-permuted graphs, the same executable and one allocated node for both close and spread. It evaluates chunks 0 and 64, all five strategies, and supported thread counts up to 16. There are 504 measurements per affinity policy, 1,008 total. Policy order is close then spread, while configurations are randomized within each policy; temporal drift remains a limitation. Binding diagnostics are retained in `commands.jsonl`. Input/executable hashes must match before and after the experiment.

After the timing phase, the job separately attempts hardware counters with the existing `profile.py`. It changes no profiling permissions. A successful process exit is not sufficient evidence of usable counters: inspect unsupported/not-counted events and multiplexing in `perf.csv`. Counters cover the whole process rather than only the iterative kernel. Any failure or absent tool is recorded in `counter-status.txt` and the wrapper log; it does not invalidate completed affinity timings.

## ARC login node: progress and result checks

```sh
squeue -u snaik4
sacct -j "$J1,$J2,$J3,$J4,$J5" --format=JobID,JobName,State,ExitCode,Elapsed
tail -n 30 "logs/pr-full-${J1}.out"
tail -n 30 "logs/pr-affinity-${J5}.out"
cat "logs/pr-affinity-${J5}.err"
cat "results/affinity-${J5}/counter-status.txt"
```

Full benchmark results are under `results/full-JOBID-GRAPH/`. Affinity outputs are under `results/affinity-JOBID/close/` and `spread/`, each with raw measurements, metadata, commands, kernel summaries and total-time summaries. Interrupted jobs lack completed metadata; dependency failures leave later jobs waiting and must be resolved before resubmission. Do not label those runs completed.

Share the five job IDs and completed stdout/stderr logs for analysis. Keep new datasets out of Git. Results should be copied back to the Mac and validated before figures, report tables or completion checkboxes are updated.
