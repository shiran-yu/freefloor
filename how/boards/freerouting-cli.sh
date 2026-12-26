#!/bin/sh
# No network and throwaway settings: Freerouting sends usage statistics by default.
D=WORKDIR/data
exec bwrap --unshare-net --die-with-parent --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$HOME/.config" --tmpfs "$HOME/.local/state" --bind "$D" "$D" --chdir "$PWD" "$D/freerouting/cli/freerouting-cli.bin" "$@"
