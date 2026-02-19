# Formatting files consistently is important to avoid Git merge conflicts, keep diffs clean (only showing actual changes, not reformatting), and standardising style across projects and developers.
# Code needs to be formatted correctly to get merged into master.

. .venv/bin/activate
python3 -m ruff format
