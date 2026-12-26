#!/bin/bash
# Run a command inside the unpacked KiCad 9.0.9 image, no network. Usage: kicad.sh WORKDIR CMD...  (WORKDIR is mounted at /work)
IMG="$(cd "$(dirname "$0")/../.." && pwd)/data/kicad/img"; W="$(realpath "$1")"; shift
exec bwrap --unshare-all --die-with-parent --ro-bind "$IMG" / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /root --tmpfs /home \
  --bind "$W" /work --chdir /work --setenv HOME /tmp --setenv XDG_RUNTIME_DIR /tmp --unsetenv PYTHONPATH "$@"
