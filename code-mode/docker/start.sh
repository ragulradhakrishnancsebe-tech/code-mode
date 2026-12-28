#!/bin/bash
# Starts code-mode behind a firewall. Used by compose.yaml, not by a plain `docker run`.
#
# Needs root and NET_ADMIN to set the firewall, then gives both up. If the firewall
# cannot be set, the script stops and the server does not start.
#
#   PRIVATE_SERVERS       MCP servers on this Docker network as "host:port host:port".
#                         They are waited for, and are the only private addresses allowed.
#   WORKSPACE_KEEP_HOURS  Age at which browser logs and page snapshots are deleted.
set -euo pipefail

read -ra servers <<<"${PRIVATE_SERVERS:-}"
keep_hours=${WORKSPACE_KEEP_HOURS:-24}
[[ $keep_hours =~ ^[0-9]+$ ]] || { echo "WORKSPACE_KEEP_HOURS must be a whole number" >&2; exit 1; }

# Allow the network and not the server's current address, which can change on a restart.
networks=$(ip -4 -o route show scope link | awk '{print $1}' | paste -sd,)
allow=""
for server in "${servers[@]}"; do
    allow+="ip daddr { $networks } tcp dport ${server##*:} accept"$'\n'
done

nft -f - <<RULES
table inet code_mode {
    chain output {
        type filter hook output priority filter; policy accept;
        ct state established,related accept
        # The browser must not reach code-mode itself. The health check runs as root.
        oif lo meta skuid app tcp dport 8000 reject with tcp reset
        oif lo accept
        icmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, nd-router-solicit } accept
        $allow
        ip daddr {
            0.0.0.0/8, 10.0.0.0/8, 100.64.0.0/10, 127.0.0.0/8, 169.254.0.0/16,
            172.16.0.0/12, 192.0.0.0/24, 192.168.0.0/16, 198.18.0.0/15,
            224.0.0.0/4, 240.0.0.0/4
        } reject
        ip6 daddr {
            ::/96, 64:ff9b::/96, 64:ff9b:1::/48, 2002::/16, fc00::/7, fe80::/10, ff00::/8
        } reject
    }
}
RULES

# code-mode connects only once, and after a reboot Docker starts containers in any order.
for server in "${servers[@]}"; do
    for ((i = 0; i < 60; i++)); do
        (exec 3<>"/dev/tcp/${server%:*}/${server##*:}") 2>/dev/null && break
        sleep 1
    done
done

export HOME=/home/app
as_app=(setpriv --reuid app --regid app --init-groups --no-new-privs)

# Only files with the names that Playwright generates; anything else is the user's.
"${as_app[@]}" bash -c '
    while true; do
        find "$CODE_MODE_WORKSPACE" -maxdepth 1 -type f -mmin "+$(($1 * 60))" \
            \( -name "page-????-??-??T*Z.yml" -o -name "console-????-??-??T*Z.log" \) -delete
        sleep 3600
    done' cleanup "$keep_hours" &

exec "${as_app[@]}" python -m code_mode "$@"
