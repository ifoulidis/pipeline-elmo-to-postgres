# Passing linting checks is important to improve code quality and standardise style across projects and developers.
# Code needs to pass linting checks to get merged into master.

. .venv/bin/activate
python3 -m ruff check
