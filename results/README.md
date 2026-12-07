# Experimental evidence

Run directories contain `metadata.json`, `commands.jsonl` and `raw.jsonl`. Summaries and plots are derived from these measured records. Keep local exploratory data separate from ARC experiments. New run directories are ignored by default. Selected ARC run directories are explicitly tracked, including the real/larger graph extension and both affinity policies; their raw evidence accompanies the final report. Preserve these tracked records and explicitly add any newly selected evidence.

Use a new output path for every experiment. A `finished_utc` field in metadata identifies a completed run. Do not overwrite or edit raw measurements. Record any exclusions, incomplete blocks or reruns in the report. There are no precomputed or fabricated performance results in the source code.
