#!/bin/bash
# The rare-earths network on one node of UTA's cluster under one Gurobi licence slot: the 2023-2024 check
# (scripts/ree_check.py), then the forward scenarios (scripts/ree_forward.py). PRELIMINARY plumbing, not a result.
#   sbatch scripts/hpc/ree_forward.slurm            (from a copy of models/critmin-net in its own folder on /home)
# Ask Jones before submitting, and the HPC coordinator chat which slot (sear-labs/hpc-optimization AGENTS.md); set
# the slot with  sbatch -J gurobi-slot-N ...  (the singleton dependency below is the licence guard).
#
# It does not install anything: it runs in the cluster's conda env (ENV_NAME, default critmin) with PYTHONPATH on this
# copy's src/, so the critmin-net installed in that env, and any job using it, is untouched. Each solve is an LP or a
# small MIP of seconds (forward runs about 5-20 s each), so the whole set takes a few minutes; the cluster is
# only worth it for a larger sweep. The status is the progress lines in the job's .out; scancel stops it cleanly;
# results are written per scenario.
#SBATCH -J gurobi-slot-1 --dependency=singleton
#SBATCH -p normal -N 1 -t 0-01:00:00 --mem=0
#SBATCH --exclude=cn-2f[3001-3012]
#SBATCH -o hpc-ree-%x-%j.out
set -euo pipefail
# The node check (hpc-optimization docs/uta/known-issues.md): a bad node ends the job at once with exit 75, which means
# "resubmit", not a model error. Submit with ~/bin/bad_nodes.py sbatch, which keeps the list of nodes to exclude.
if [ -f ~/bin/node_preflight.sh ]; then bash ~/bin/node_preflight.sh || exit 75
else echo "node_preflight.sh not in ~/bin: node not checked" >&2; fi
ENV_NAME=${ENV_NAME:-critmin}
JOBS=${JOBS:-5}
# shellcheck source=/dev/null
source ~/miniforge3/etc/profile.d/conda.sh
conda activate "$ENV_NAME"
cd "$SLURM_SUBMIT_DIR"
export PYTHONPATH="$SLURM_SUBMIT_DIR/src" PYTHONHASHSEED=0 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1
echo "node $(hostname) job $SLURM_JOB_ID start $(date -u +%FT%TZ)"
python -c "import critmin_net, gurobipy; print('critmin-net', critmin_net.__version__, critmin_net.__file__, 'gurobipy', gurobipy.gurobi.version())"
python -c "import critmin_net, sys; sys.exit(0 if critmin_net.__file__.startswith('$SLURM_SUBMIT_DIR') else 'critmin_net is not this copy')"
python -u scripts/ree_check.py
python -u scripts/ree_forward.py --jobs "$JOBS"
echo "end $(date -u +%FT%TZ)"
sacct -j "$SLURM_JOB_ID" -o JobID,Elapsed,AveCPU,MaxRSS,State || true
