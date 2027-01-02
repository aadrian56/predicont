#!/usr/bin/env bash
# Construcción en Render (IT-02). Se corre con "bash build.sh" en cada publicación.
# Se detiene al primer error. No usar "set -x": mostraría datos en los registros.
set -euo pipefail

python -m pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py crear_superadmin
