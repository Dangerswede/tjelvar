#!/bin/sh
# Lägger samma kod som tränades och mättes in i integrationen. ./pack.sh modell.npz
set -e
D=custom_components/tjelvar/core
mkdir -p $D
cp tjelvar/__init__.py tjelvar/text.py tjelvar/morph.py tjelvar/morph_rules.json tjelvar/schema.py tjelvar/home.py tjelvar/runtime.py tjelvar/replies.py $D/
cp "$1" $D/tjelvar.npz
