#!/bin/bash
# The battery horizon's 288-run scenario set (scripts/battery_scenarios.py) on one node of UTA's cluster under one
# Gurobi licence slot: the default network's solver baseline first, then every run, exported for cem-impacts.
#   sbatch -J gurobi-slot-N scripts/hpc/battery_scenarios.slurm   (from a copy of models/critmin-net in its own folder)
# Ask Jones before submitting, and the HPC coordinator chat which slot (sear-labs/hpc-optimization AGENTS.md).
#
# It installs nothing: the cluster's conda env (ENV_NAME, default critmin) with PYTHONPATH on this copy's src/.
# END (default 2050) is the last year solved; results go to results/battery_scenarios_$END/.
# Start from a copy with no such folder: a cached calibration (cal_*.pkl) or a finished export there is
# reused, so a resubmission after a time limit resumes, but one after a model change must not. A run that ends without
# a plan is printed with its status and left out; the count at the end must be 288, or the job fails.
#SBATCH -J gurobi-slot-1 --dependency=singleton
#SBATCH -p normal -N 1 -t 0-02:00:00 --mem=0
#SBATCH -o hpc-scen-%x-%j.out
set -euo pipefail
# The node check (hpc-optimization docs/uta/known-issues.md): a bad node ends the job at once with exit 75, which means
# "resubmit", not a model error. Submit with ~/bin/bad_nodes.py sbatch, which keeps the list of nodes to exclude.
if [ -f ~/bin/node_preflight.sh ]; then bash ~/bin/node_preflight.sh || exit 75
else echo "node_preflight.sh not in ~/bin: node not checked" >&2; fi
# The slot check: step aside (75, resubmit) if another job of ours with this slot's name is running, or if squeue cannot
# say, so that a job submitted without the singleton dependency never opens an extra licence session.
running=$(squeue -h -u "$USER" -n "$SLURM_JOB_NAME" -t R -o %A) || { echo "squeue failed: slot not checked" >&2; exit 75; }
for j in $running; do
  if [ "$j" != "$SLURM_JOB_ID" ]; then echo "$SLURM_JOB_NAME is busy: job $j is running" >&2; exit 75; fi
done
ENV_NAME=${ENV_NAME:-critmin}
JOBS=${JOBS:-16}
END=${END:-2050}
OUT=results/battery_scenarios; [ "$END" -eq 2040 ] || OUT=${OUT}_$END
# shellcheck source=/dev/null
source ~/miniforge3/etc/profile.d/conda.sh
conda activate "$ENV_NAME"
cd "$SLURM_SUBMIT_DIR"
export PYTHONPATH="$SLURM_SUBMIT_DIR/src" PYTHONHASHSEED=0 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1
echo "node $(hostname) job $SLURM_JOB_ID start $(date -u +%FT%TZ) cores $(nproc) jobs $JOBS"
[ -f .deployed-commit ] && echo "deployed $(cat .deployed-commit)"
python -c "import critmin_net, gurobipy; print('critmin-net', critmin_net.__version__, critmin_net.__file__, 'gurobipy', gurobipy.gurobi.version())"
python -c "import critmin_net, os, sys; sys.exit(0 if critmin_net.__file__.startswith(os.path.join(os.environ['SLURM_SUBMIT_DIR'], 'src') + os.sep) else 'critmin_net is not this copy')"
python -m pytest -q -p no:cacheprovider -m solver -k "numbers_unchanged or horizon" tests/test_solver.py
python -u scripts/battery_scenarios.py --jobs "$JOBS" --end "$END"
n=$(find "$OUT/export" -name summary.json | wc -l)
echo "runs with a plan: $n of 288; end $(date -u +%FT%TZ)"
sacct -j "$SLURM_JOB_ID" -o JobID,Elapsed,AveCPU,MaxRSS,State,NodeList || true
[ "$n" -eq 288 ]
