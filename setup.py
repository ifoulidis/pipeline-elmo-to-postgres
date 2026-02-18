#!/usr/bin/env python

from setuptools import setup

setup(
    name="pipeline-clicktime-to-postgres",
    version="1.0.0",
    description="Load data from the ClickTime API to Postgres",
    author="Sam Woolerton",
    url="https://usebearing.com",
    classifiers=["Programming Language :: Python :: 3 :: Only"],
    py_modules=["runner", "extractor"],
    install_requires=[
        "pipelinewise-singer-python==1.*",
        "pipelinewise-target-postgres==2.1.2",
        "python-dotenv==0.21.0",
        "PyYAML==6.0.2",
        "aiohttp==3.12.14",
        "tenacity==8.5.0",
        "ruff",
    ],
    entry_points="""
          [console_scripts]
          run-pipeline=runner:main
          tap-extractor=extractor:main
      """,
    packages=["extractor"],
    package_data={"extractor": ["extractor/schemas/*.json"]},
    include_package_data=True,
)
