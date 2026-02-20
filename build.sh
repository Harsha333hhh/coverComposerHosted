#!/usr/bin/env bash
set -e
apt-get update && apt-get install -y fluidsynth
pip install --upgrade pip
pip install -r requirements.txt
