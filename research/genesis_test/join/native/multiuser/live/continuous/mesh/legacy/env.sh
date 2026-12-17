# Source from continuous/mesh/legacy in a checkout of #200.
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/..:$PWD/../..:$PWD/../../..:$PWD/../../../..:$PWD/../../../../../web:$(git rev-parse --show-toplevel)"
