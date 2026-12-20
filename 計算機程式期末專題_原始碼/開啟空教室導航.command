#!/bin/zsh
# 在 Finder 雙擊就能開程式（要先照 README 建好 .venv）
cd "$(dirname "$0")" && .venv/bin/python main.py
