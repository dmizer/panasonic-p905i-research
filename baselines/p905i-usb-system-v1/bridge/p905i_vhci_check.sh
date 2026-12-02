#!/bin/bash
# Run manually as the ordinary Ekibox user. Sudo is scoped to the virtual port and node.
set -euo pipefail

if [[ $EUID -eq 0 || $# -gt 1 || ( $# -eq 1 && $1 != --system-mode ) ]]; then
    printf 'Run this command as your ordinary user, optionally with --system-mode.\n' >&2
    exit 2
fi
system_mode=${1:-}
for tool in /usr/sbin/usbip lsusb getfacl setfacl sudo; do
    if ! command -v "$tool" >/dev/null; then
        printf 'Missing %s. See P905I_USBIP.md for the Debian packages.\n' "$tool" >&2
        exit 2
    fi
done

project=$(cd -- "$(dirname -- "$0")" && pwd)
probe=("$project/p905i_vhci_probe.py")
probe_usb() { /usr/bin/python3 -B "${probe[@]}" "$@"; }

sudo -v
if [[ ! -r /sys/devices/platform/vhci_hcd.0/status ]]; then
    sudo -n /usr/sbin/modprobe vhci_hcd
fi

work=$(mktemp -d)
server=
port=
busid=
tcp_port=
acl_node=
original_acl=
node_inode=
uri=
location=

find_port() {
    sudo -n /usr/sbin/usbip port | awk -v uri="$uri" '
        /^Port [0-9]+:/ { p=$2; sub(/:$/, "", p) }
        $2=="->" && $3==uri && p!="" { print p+0, $1 }
    '
}

finish() {
    local status=$? current=
    trap - EXIT
    if [[ -n $acl_node ]]; then
        if [[ $(stat -Lc '%d:%i:%t:%T' "$acl_node" 2>/dev/null || :) == "$node_inode" ]]; then
            if sudo -n setfacl -b -- "$acl_node" &&
                [[ $(getfacl -cp -- "$acl_node") == "$original_acl" ]]; then
                printf 'Temporary ACL restored on %s.\n' "$acl_node"
            else
                printf 'Could not confirm ACL restoration on %s.\n' "$acl_node" >&2
                status=1
            fi
        fi
    fi
    if [[ -n $uri ]]; then
        current=$(find_port || :)
    fi
    if [[ -z $port && $current =~ ^([0-9]+)\ ([0-9]+-[0-9]+)$ ]]; then
        port=${BASH_REMATCH[1]}
        busid=${BASH_REMATCH[2]}
    fi
    if [[ -n $port && $current == "$port $busid" ]]; then
        if ! sudo -n /usr/sbin/usbip detach -p "$port"; then
            printf 'Explicit detach failed for port %s. Closing the lab exporter.\n' "$port" >&2
            status=1
        fi
    fi
    if [[ -n $busid ]]; then
        for ((attempt=0; attempt<50; attempt++)); do
            [[ -e /sys/bus/usb/devices/$busid ]] || break
            sleep 0.1
        done
        if probe_usb "$busid" --absent &&
            [[ -z $location || ! -e $location ]]; then
            printf 'Virtual device removed from sysfs and usbfs.\n'
        else
            status=1
        fi
    fi
    if [[ -n $server ]]; then
        for ((attempt=0; attempt<30; attempt++)); do
            kill -0 "$server" 2>/dev/null || break
            sleep 0.1
        done
        if kill -0 "$server" 2>/dev/null; then
            kill "$server" 2>/dev/null || :
            status=1
        fi
        wait "$server" || status=1
    fi
    cat "$work/export.log"
    rm -f -- "$work/export.log"
    rmdir -- "$work"
    exit "$status"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

server_args=(--serve)
if [[ $system_mode == --system-mode ]]; then
    server_args+=(--system-mode-qemu "$project/toolchains/p905i-qemu-working/build/qemu-system-arm")
fi
/usr/bin/python3 -B "$project/p905i_usbip_lab.py" "${server_args[@]}" >"$work/export.log" 2>&1 &
server=$!
for ((attempt=0; attempt<100; attempt++)); do
    tcp_port=$(sed -n 's/^USB\/IP export 127\.0\.0\.1:\([0-9]\+\), bus ID 1-1$/\1/p' "$work/export.log")
    [[ -n $tcp_port ]] && break
    kill -0 "$server" 2>/dev/null || break
    sleep 0.1
done
[[ $tcp_port =~ ^[0-9]+$ ]]
uri="usbip://127.0.0.1:$tcp_port/1-1"

/usr/sbin/usbip --tcp-port "$tcp_port" list -r 127.0.0.1
sudo -n /usr/sbin/usbip --tcp-port "$tcp_port" attach -r 127.0.0.1 -b 1-1
for ((attempt=0; attempt<100; attempt++)); do
    imported=$(find_port || :)
    if [[ $imported =~ ^([0-9]+)\ ([0-9]+-[0-9]+)$ ]]; then
        port=${BASH_REMATCH[1]}
        busid=${BASH_REMATCH[2]}
        break
    fi
    sleep 0.1
done
if [[ -z $busid ]]; then
    printf 'No enumerated VHCI device matched %s.\n' "$uri" >&2
    exit 1
fi
printf 'Attached virtual port %s as local USB %s.\n' "$port" "$busid"

location=$(probe_usb "$busid" --node)
for ((attempt=0; attempt<50; attempt++)); do
    [[ -c $location ]] && break
    sleep 0.1
done
[[ -c $location ]]
if [[ ! -r $location || ! -w $location ]]; then
    original_acl=$(getfacl -cp -- "$location")
    if [[ $(wc -l <<< "$original_acl") -ne 3 ||
          $(grep -Ec '^(user|group|other)::[rwx-]{3}$' <<< "$original_acl") -ne 3 ]]; then
        printf 'Existing extended ACL on the virtual node. Leaving it unchanged.\n' >&2
        exit 1
    fi
    node_inode=$(stat -Lc '%d:%i:%t:%T' "$location")
    [[ $(probe_usb "$busid" --node) == "$location" ]]
    sudo -n setfacl -m "u:$(id -un):rw" -- "$location"
    acl_node=$location
fi
probe_usb "$busid"
