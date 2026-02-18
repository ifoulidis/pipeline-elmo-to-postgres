# Pipeline starter project

You can find a quick video walkthrough of an earlier version of this starter project [here](https://www.loom.com/share/1fba6be60232478cbce69de18f2f5508?sid=a2189bd9-706a-4f10-be7c-2d134df60100). It covers the core concepts, though the codebase looks a little different.

Please see the style notes at `style_notes.md`.

Please develop on a `dev` branch and open a pull request (PR) in GitHub to the `master` branch when changes are ready to review.

Note that if you're on Windows, you'll need WSL in order to run the pipeline, as the runner uses Linux shell piping that's unsupported on Windows.
You can still develop in Windows (I do), but you'll need to drop into WSL to build the `venv` and to run the pipeline.

## Setup instructions

1. Install

   Create a virtualenv:

   ```bash
   > python3 -m venv .venv
   > source .venv/bin/activate
   > pip3 install -e .
   ```

2. Set up a local Postgres database for testing

3. Set up `.env`
   Copy `.env.sample` to a new file `.env` and fill out the relevant environment variables

4. Rename all `starter` or `clicktime` references with the actual system we're syncing from. You can leave `extractor` as-is for simplicity.

## Dev instructions

1. Edit `config.py`, `fetch.py`, and `utility.py` and add schemas in `schemas/`.

- You should never need to edit (or even read) files in `extractor/internal/`
- Other than setting `system` in the `runner` module in the initial setup, and editing `generated_command` for debugging purposes later, you should never need to edit (or read) `runner/__init__.py`

2. Run the pipeline with `pipeline-PROJECT_NAME-to-postgres` (using whatever the project name is per `setup.py`)

3. Repeat until it's working

### Notes

- Note that you can edit the `generated_command` in `runner/__init__.py` to stop it piping to Postgres (uncomment the relevant line and comment the other). This is often much more useful for debugging, as you can then print whatever you want to the console. Without making this change, the `target-postgres` step will throw as the print messages aren't valid JSON.
