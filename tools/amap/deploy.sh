#!/bin/bash
# Install the RGD-probe librghook on the car, or put the old one back.
#
#   tools/amap/deploy.sh [HOST] [plain|most|both|kombi]    (default root@169.254.199.99 plain)
#   tools/amap/deploy.sh [HOST] probe                      only upload probe.sh (keep the installed librghook)
#   tools/amap/deploy.sh [HOST] restore
#
# The head unit's OpenSSH 5.2 only offers an ssh-rsa host key, so the client is run with HostKeyAlgorithms=+ssh-rsa.
# If SSH_PASSWORD is exported, or the one in carplay-advanced.sh is used, the password goes through an askpass helper
# (never on the command line); otherwise ssh asks or uses a key. Uploads go over ssh stdin, no scp needed.
# Needs a build first: zsh build.sh (official plugin/ output, preferred) or tools/amap/build.sh.
# After a deploy, reconnect CarPlay (iDrive) so mm-ipod loads it.
set -e
HOST=${1:-root@169.254.199.99}
WHAT=${2:-plain}
case $HOST in *@*) ;; *) HOST=root@$HOST ;; esac
HERE=$(cd "$(dirname "$0")" && pwd)
P=/net/hu-omap/var/opt/hmi/data/rw/Plugins/CarPlayMenu
OPTS=(-o LogLevel=ERROR -o HostKeyAlgorithms=+ssh-rsa -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10)
PW=${SSH_PASSWORD:-$(sed -n "s/^SSH_PASSWORD='\(.*\)'.*/\1/p" "$HERE/../../carplay-advanced.sh" 2>/dev/null | head -1)}
AP=
if [ -n "$PW" ]; then
  AP=$(mktemp)
  printf '#!/bin/sh\nprintf "%%s\\n" "$CPA_ASKPASS_PASSWORD"\n' > "$AP"
  chmod 700 "$AP"
  S=(env CPA_ASKPASS_PASSWORD="$PW" SSH_ASKPASS="$AP" SSH_ASKPASS_REQUIRE=force DISPLAY=none
     ssh -x "${OPTS[@]}" -o PreferredAuthentications=keyboard-interactive,password -o NumberOfPasswordPrompts=1)
else
  S=(ssh -x "${OPTS[@]}")
fi
trap '[ -n "$AP" ] && rm -f "$AP"' EXIT
R() { "${S[@]}" "$HOST" "$1" < /dev/null; }

if [ "$WHAT" = restore ]; then
  R "if [ -f $P/librghook.so.amap-bak ]; then cp $P/librghook.so.amap-bak $P/librghook.so.new && mv $P/librghook.so.new $P/librghook.so && echo restored; else echo 'no backup'; exit 1; fi; ls -l $P/librghook.so*"
  exit 0
fi
if [ "$WHAT" = probe ]; then   # only the control script; the installed librghook stays as it is
  R "mkdir -p /var/amap"
  "${S[@]}" "$HOST" "cat > /var/amap/probe.sh" < "$HERE/probe.sh"
  R "chmod 755 /var/amap/probe.sh; echo probe.sh updated; ls -l /var/amap/probe.sh"
  exit 0
fi
case $WHAT in plain) LIB=$HERE/../../plugin/librghook.so; ALT=$HERE/out/librghook.so ;;
             *) LIB=$HERE/../../plugin/librghook-$WHAT.so; ALT=$HERE/out/librghook-$WHAT.so ;; esac
[ -f "$LIB" ] || LIB=$ALT
[ -f "$LIB" ] || { echo "missing $LIB (run zsh build.sh or tools/amap/build.sh)"; exit 1; }
R "mkdir -p /var/amap"
"${S[@]}" "$HOST" "cat > /var/amap/librghook.so" < "$LIB"
"${S[@]}" "$HOST" "cat > /var/amap/probe.sh" < "$HERE/probe.sh"
R "chmod 755 /var/amap/probe.sh; if [ ! -f $P/librghook.so.amap-bak ]; then cp $P/librghook.so $P/librghook.so.amap-bak; fi; cp /var/amap/librghook.so $P/librghook.so.new && mv $P/librghook.so.new $P/librghook.so && sync && echo installed $WHAT; ls -l $P/librghook.so*"
echo "now reconnect CarPlay (iDrive) and run: ssh $HOST /var/amap/probe.sh on"
