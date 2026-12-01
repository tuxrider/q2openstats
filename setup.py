"""Шимма для старых окружений (setuptools < 61), где pyproject-only сборка недоступна.
Современный путь — pyproject.toml; здесь только минимум, чтобы `pip install -e .` работал везде."""
from setuptools import find_packages, setup

setup(
    name="q2openstats",
    version="0.1.0",
    description="Match results and player stats for Quake 2 OpenTDM servers (MVD2 demos + console logs)",
    license="MIT",
    python_requires=">=3.8",
    package_dir={"": "src"},
    packages=find_packages("src"),
    entry_points={"console_scripts": ["q2openstats = q2openstats.cli:main"]},
)
