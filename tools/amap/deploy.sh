#!/bin/bash
# Install the RGD-probe librghook on the car, or put the old one back.
#
#   tools/amap/deploy.sh HOST [plain|most|both|kombi]    (default plain: no HUD drawing from mm-ipod, least risk while
#                                                        testing the data path; use most to keep the current rendering)
#   tools/amap/deploy.sh HOST restore
#
# Needs the built files: tools/amap/build.sh first. After a deploy, reconnect CarPlay (iDrive) so mm-ipod loads it.
# The old file is kept next to it as librghook.so.amap-bak (once).
set -e
HOST=${1:?usage: deploy.sh HOST [plain|most|both|kombi|restore]}
WHAT=${2:-plain}
P=/net/hu-omap/var/opt/hmi/data/rw/Plugins/CarPlayMenu
SSH="ssh -o ConnectTimeout=8 root@$HOST"
if [ "$WHAT" = restore ]; then
  $SSH "if [ -f $P/librghook.so.amap-bak ]; then cp $P/librghook.so.amap-bak $P/librghook.so.new && mv $P/librghook.so.new $P/librghook.so && echo restored; else echo 'no backup'; exit 1; fi; ls -l $P/librghook.so*"
  exit 0
fi
case $WHAT in plain) LIB=tools/amap/out/librghook.so ;; *) LIB=tools/amap/out/librghook-$WHAT.so ;; esac
[ -f "$LIB" ] || { echo "missing $LIB (run tools/amap/build.sh)"; exit 1; }
$SSH "mkdir -p /tmp/amap"
scp -q "$LIB" "root@$HOST:/tmp/amap/librghook.so"
scp -q tools/amap/probe.sh "root@$HOST:/tmp/amap/probe.sh"
$SSH "chmod 755 /tmp/amap/probe.sh; if [ ! -f $P/librghook.so.amap-bak ]; then cp $P/librghook.so $P/librghook.so.amap-bak; fi; cp /tmp/amap/librghook.so $P/librghook.so.new && mv $P/librghook.so.new $P/librghook.so && sync && echo installed $WHAT; ls -l $P/librghook.so*"
echo "now reconnect CarPlay (iDrive) and run: ssh root@$HOST /tmp/amap/probe.sh on"
