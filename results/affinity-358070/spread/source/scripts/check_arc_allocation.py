#!/usr/bin/env python3
"""Lightweight host/core check before CPU work in an ARC Slurm allocation."""
import json
import os
import socket
import subprocess


def main():
    job = os.environ.get('SLURM_JOB_ID')
    budget = int(os.environ.get('SLURM_CPUS_PER_TASK', '0'))
    if not job or budget < 1 or not hasattr(os, 'sched_getaffinity'):
        raise SystemExit('A Linux Slurm CPU allocation is required; no CPU work was started')
    nodelist = os.environ.get('SLURM_JOB_NODELIST', os.environ.get('SLURM_NODELIST', ''))
    nodes = subprocess.check_output(['scontrol', 'show', 'hostnames', nodelist], text=True).split()
    hostname = socket.gethostname().split('.')[0]
    if len(nodes) != 1 or hostname != nodes[0].split('.')[0]:
        raise SystemExit('This shell is not on the sole allocated compute node; stop before CPU work')
    if int(os.environ.get('SLURM_NTASKS', '1')) != 1:
        raise SystemExit('Expected one Slurm task')
    allowed = sorted(os.sched_getaffinity(0))
    topology = subprocess.check_output(['lscpu', '-p=CPU,CORE,SOCKET'], text=True)
    physical = set()
    for line in topology.splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        cpu, core, package = map(int, line.split(','))
        if cpu in allowed:
            physical.add((package, core))
    if len(physical) != budget:
        raise SystemExit(f'Allowed mask exposes {len(physical)} physical cores, requested {budget}; '
                         'inspect Slurm binding and node topology before running')
    print(json.dumps(dict(job_id=job, hostname=hostname, cpu_budget=budget,
                          allowed_cpus=allowed, physical_cores=len(physical))))


if __name__ == '__main__':
    main()
