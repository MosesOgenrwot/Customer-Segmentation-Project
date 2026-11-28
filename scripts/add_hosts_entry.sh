#!/bin/sh
# Makes http://troyreece resolve on this machine (Linux and macOS). Usage: sudo ./scripts/add_hosts_entry.sh [IP] [NAME]
IP="${1:-127.0.0.1}"; NAME="${2:-troyreece}"
grep -q "[[:space:]]$NAME\$" /etc/hosts && echo "$NAME is already in /etc/hosts" || { echo "$IP $NAME" >> /etc/hosts && echo "Added: $IP $NAME"; }
