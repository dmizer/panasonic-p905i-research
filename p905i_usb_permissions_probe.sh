#!/bin/bash
# Temporarily grant the invoking user access to one already-enumerated P905i.
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || ! $1 =~ ^[0-9]{1,3}:[0-9]{1,3}$ || $EUID == 0 ]]; then
    printf 'Usage as the ordinary user: bash %s BUS:ADDRESS [--modem|--modem-exact]\n' "$0" >&2
    exit 2
fi

mode=${2-}
if [[ -n $mode && $mode != --modem && $mode != --modem-exact ]]; then
    printf 'Only --modem and --modem-exact are supported after BUS:ADDRESS.\n' >&2
    exit 2
fi

IFS=: read -r bus address <<< "$1"
printf -v selector '%03d:%03d' "$((10#$bus))" "$((10#$address))"
node="/dev/bus/usb/${selector/:/\/}"
project=$(cd -- "$(dirname -- "$0")" && pwd)
account=$(id -un)

is_p905i() {
    [[ -c $node ]] && lsusb -s "$selector" | grep -Fq ' ID 04da:2143 '
}

if ! is_p905i; then
    printf 'The selected USB node is not the communication-mode P905i.\n' >&2
    exit 2
fi

probe() {
    if [[ $mode == --modem-exact ]]; then
        /usr/bin/python3 -B "$project/p905i_usb_modem_transport_probe.py" --device "$selector" --exact
        return
    fi
    if [[ $mode == --modem ]]; then
        /usr/bin/python3 -B "$project/p905i_usb_modem_transport_probe.py" --device "$selector"
        return
    fi
    /usr/bin/python3 -B "$project/p905i_usb_descriptor_probe.py" --device "$selector" --standard-status
}

if [[ -r $node && -w $node ]]; then
    probe
    exit
fi

before=$(getfacl -cp -- "$node")
if [[ $(wc -l <<< "$before") != 3 || $(grep -Ec '^(user|group|other)::[rwx-]{3}$' <<< "$before") != 3 ]]; then
    printf 'The device already has an extended ACL. Preserve it and use existing access.\n' >&2
    exit 2
fi

inode=$(stat -Lc '%d:%i:%t:%T' -- "$node")
sudo -v
if ! is_p905i || [[ $(stat -Lc '%d:%i:%t:%T' -- "$node") != "$inode" ]]; then
    printf 'The device changed while authenticating.\n' >&2
    exit 2
fi

restore_acl() {
    local status=$?
    trap - EXIT
    if is_p905i && [[ $(stat -Lc '%d:%i:%t:%T' -- "$node") == "$inode" ]]; then
        if sudo -n /usr/bin/setfacl -b -- "$node" &&
           [[ $(getfacl -cp -- "$node") == "$before" ]]; then
            printf 'Temporary ACL removed from %s.\n' "$node" >&2
        else
            printf 'Could not confirm ACL restoration on %s.\n' "$node" >&2
            exit 1
        fi
    fi
    exit "$status"
}

sudo -n /usr/bin/setfacl -m "u:$account:rw" -- "$node"
trap restore_acl EXIT
probe
