#!/bin/bash
# The battery horizon's European split (0.19.0) on one node of UTA's cluster under one Gurobi licence slot: the
# solver tests (the default network's objectives against tests/baseline, so the engine's stockpile change and the
# region switch leave every committed number as it was; then the EUR set's own), then scripts/eu_horizon.py's runs
# and the stand-in link loops.
#   sbatch -J gurobi-slot-N scripts/hpc/eu_horizon.slurm      (from a copy of models/critmin-net in its own folder)
# Ask Jones before submitting, and the HPC coordinator chat which slot (sear-labs/hpc-optimization AGENTS.md).
#
# It installs nothing: the cluster's conda env (ENV_NAME, default critmin) with PYTHONPATH on this copy's src/.
# A failing solver test stops the job before the runs (set -e). Results: results/eu_horizon/ in this copy.
#SBATCH -J gurobi-slot-1 --dependency=singleton
#SBATCH -p normal -N 1 -t 0-04:00:00 --mem=0
#SBATCH --exclude=cn-2f[3001-3012]
#SBATCH -o hpc-eu-%x-%j.out
set -euo pipefail
# The node check (hpc-optimization docs/uta/known-issues.md): a bad node ends the job at once with exit 75, which means
# "resubmit", not a model error. Submit with ~/bin/bad_nodes.py sbatch, which keeps the list of nodes to exclude.
if [ -f ~/bin/node_preflight.sh ]; then bash ~/bin/node_preflight.sh || exit 75
else echo "node_preflight.sh not in ~/bin: node not checked" >&2; fi
ENV_NAME=${ENV_NAME:-critmin}
JOBS=${JOBS:-12}
# shellcheck source=/dev/null
source ~/miniforge3/etc/profile.d/conda.sh
conda activate "$ENV_NAME"
cd "$SLURM_SUBMIT_DIR"
export PYTHONPATH="$SLURM_SUBMIT_DIR/src" PYTHONHASHSEED=0 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1
echo "node $(hostname) job $SLURM_JOB_ID start $(date -u +%FT%TZ)"
[ -f .deployed-commit ] && echo "deployed $(cat .deployed-commit)"
python -c "import critmin_net, gurobipy; print('critmin-net', critmin_net.__version__, critmin_net.__file__, 'gurobipy', gurobipy.gurobi.version())"
python -c "import critmin_net, sys; sys.exit(0 if critmin_net.__file__.startswith('$SLURM_SUBMIT_DIR') else 'critmin_net is not this copy')"
python -m pytest -q -p no:cacheprovider -m solver tests/test_solver.py tests/test_eu_solver.py
python -u scripts/eu_horizon.py --jobs "$JOBS"
echo "end $(date -u +%FT%TZ)"
sacct -j "$SLURM_JOB_ID" -o JobID,Elapsed,AveCPU,MaxRSS,State,NodeList || true
