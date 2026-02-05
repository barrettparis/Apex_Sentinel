from setuptools import setup, find_packages

setup(
    name="apex-sentinel",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "langgraph",
        "pydantic>=2.0",
        "pydantic-settings",
        "docker",
        "networkx",
        "python-dotenv",
    ],
    entry_points={
        "console_scripts": [
            "apex-sentinel=apex_sentinel.cli.main:main",
        ],
    },
)
