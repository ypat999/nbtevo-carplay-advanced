#!/bin/sh
# RGD probe control for the car (NBT Evo, QNX): switches, markers, capture report, collection.
#
#   probe.sh plan                     the test matrix, in order
#   probe.sh on [exp]                 debug_log + rg_capture + rg_exp=exp (default 0), fresh capture
#   probe.sh off                      remove the three switches (capture stays for reading)
#   probe.sh exp N                    0, 1, 2, 4, 8, 16, 64 (see plan); live for 1/8/16, reconnect for 2/4/64
#   probe.sh mark TEXT                timestamped marker in the capture
#   probe.sh status                   switches, file sizes, last source lines, PPS fields
#   probe.sh report                   PASS/FAIL table from the capture
#   probe.sh collect [DIR]            copy capture + rghook.log + PPS + status into DIR (default /tmp/amap-<date>)
#
# The three switches live in the plugin's settings folder: debug_log (CarPlay messages), rg_capture (full hex), rg_exp.
# rg_exp is read live every 2 s; the declaration variants (2/4/64) are written into 0x1D01 once per connection, so those
# need a new CarPlay connection (iDrive: Apps > CarPlay > (re)connect, or the plugin's "Restart CarPlay").
set -u
# ssh lands on hu-jacinto; the HMI, mm-ipod and their /var and /dev/shmem are on hu-omap. rghook reads its switches from
# /var/opt/hmi/data/rw/carplaymenu, else /fs/sda1/opt/hmi/data/ID5/carplaymenu (src/rghook.c), so use the one that exists.
OM=; [ -d /net/hu-omap/var ] && OM=/net/hu-omap
CFG=
for d in "$OM/var/opt/hmi/data/rw/carplaymenu" "$OM/fs/sda1/opt/hmi/data/ID5/carplaymenu"; do
  [ -d "$d" ] && CFG=$d && break
done
[ -n "$CFG" ] || CFG=$OM/var/opt/hmi/data/rw/carplaymenu
PLUGIN=$OM/var/opt/hmi/data/rw/Plugins/CarPlayMenu
CAP=$OM/dev/shmem/rgd-capture.log
LOG=$OM/var/iap/rghook.log
PPS=$OM/dev/shmem/carplaymenu-routeguidance

plan() {
  cat <<'EOF'
Two-phone A/B (the iOS-version question), about 5 minutes per phone:
  probe.sh on
  probe.sh mark "phoneA iPhone13mini iOS15.4.1 高德17.3.1"
  start 高德 navigation FROM THE CAR SCREEN, keep it navigating 60 s, probe.sh mark "A amap done"
  probe.sh report
  (disconnect CarPlay, connect the other phone, same steps, mark "phoneB ..."): the capture keeps both, marks separate them
  probe.sh collect            -> /var/amap/collect-<n> on the unit; scp it back and run decode.py
  probe.sh off
Control in the same capture: Apple Maps on each phone sends supports=1 maneuvers>0 and proves the link works.

Before any step (phone): 高德 updated, iOS version noted, keep the phone unlocked; in 高德 check every HUD / CarPlay /
dashboard / "抬头显示" switch you can find and turn it on; start the route from the CAR screen (not the phone).
Test matrix (mark every step: probe.sh mark "..."):
  0  baseline            高德 navigation started from the car screen; expect SRC "高德地图" supports=0, maneuvers=0 lanes=0
  1  resend               probe.sh exp 1, open/restart 高德 navigation; expect OUTRG 5200 repeats and NOTE RESEND
  2  entrynav2 declare    probe.sh exp 2, reconnect CarPlay, start 高德; expect IDPATCH with 64/64/64/128,10,64,8
  4  no lanes declared    probe.sh exp 4, reconnect CarPlay, start 高德; expect 0x1D01 lane storage 0
  8  start before auth    probe.sh exp 8, reconnect CarPlay; expect OUTRG 5200 right after 0x1D02 (before AA05)
  16 resend control       probe.sh exp 16 with Apple Maps; expect RESEND while supports=1 (proves the path)
  64 name "HUD"           probe.sh exp 64, reconnect, start 高德; control for an app that keys on the component name
Verdict per step: maneuvers/lanes counters >0 = the app sends RGD (SUCCESS); supports=0 and counters stay 0 = app-side.
EOF
}

on() {
  mkdir -p "$CFG"
  : > "$CFG/debug_log"
  : > "$CFG/rg_capture"
  echo "${1:-0}" > "$CFG/rg_exp"
  rm -f "$CAP" "$CAP.markn"
  echo "on: debug_log rg_capture rg_exp=$(cat "$CFG/rg_exp") capture=$CAP"
  echo "declaration experiments 2/4/64 need a new CarPlay connection; 1/8/16 are live"
}

off() {
  rm -f "$CFG/debug_log" "$CFG/rg_capture" "$CFG/rg_exp"
  echo "off: switches removed"
}

exp() {
  mkdir -p "$CFG"
  echo "${1:?exp N}" > "$CFG/rg_exp"
  echo "rg_exp=$(cat "$CFG/rg_exp")"
}

mark() {
  [ -f "$CAP" ] || : > "$CAP"
  # QNX date has no +%s on every image: the counter alone identifies a mark, the date is free text after it
  n=$(cat "$CAP.markn" 2>/dev/null)
  case $n in ''|*[!0-9]*) n=0 ;; esac
  n=$((n + 1))
  echo "$n" > "$CAP.markn"
  echo "M$n MARK $(date 2>/dev/null) $*" >> "$CAP"
  echo "mark M$n: $*"
}

status() {
  echo "switches:"
  for f in debug_log rg_capture rg_exp; do
    if [ -f "$CFG/$f" ]; then
      printf '  %-12s ON %s\n' "$f" "$(head -c 20 "$CFG/$f" 2>/dev/null)"
    else
      printf '  %-12s off\n' "$f"
    fi
  done
  [ -f "$CAP" ] && echo "capture: $(wc -c < "$CAP") bytes, $(grep -c ' INRG ' "$CAP" 2>/dev/null) route packets"
  [ -f "$LOG" ] && echo "rghook.log: $(wc -c < "$LOG") bytes"
  echo "last sources:"
  grep ' NOTE SRC ' "$CAP" 2>/dev/null | tail -3
  echo "pps:"
  grep -E '^(source|source_supports_rgd|rgd_maneuver_packets|rgd_lane_packets|route_state)' "$PPS" 2>/dev/null
}

report() {
  [ -f "$CAP" ] || { echo "no capture at $CAP"; exit 1; }
  awk '
    / IDPATCH / { patch++; }
    / OUTRG 5200 / { out++; }
    / INRG 5202 / { m++; }
    / INRG 5204 / { l++; }
    / NOTE SRC / { srcs++; }
    { if ($0 ~ / NOTE SRC /) { last=$0 } }
    END {
      printf "0x1D01 patched (IDPATCH): %d\n", patch+0
      printf "0x5200 sent (OUTRG):      %d\n", out+0
      printf "0x5202 maneuvers:         %d\n", m+0
      printf "0x5204 lane packets:      %d\n", l+0
      printf "0x5201 updates (NOTE):    %d\n", srcs+0
      printf "last: %s\n", last
      print ""
      if (m+0 > 0 || last ~ /listed=[1-9]/) print "VERDICT: SUCCESS - the app sent maneuvers; capture has the data"
      else if (srcs+0 == 0) print "VERDICT: NO DATA - no 0x5201 seen: open 高德 and start a route from the car screen"
      else if (last ~ /supports=0 /) print "VERDICT: SUCCESS (0x5200/0x5201 path) but APP-SIDE RGD=0 - see decode.py and try exp 2/4"
      else print "VERDICT: link alive; check decode.py for fields"
    }
  ' "$CAP"
}

collect() {
  # no /tmp on this unit: default to /var/amap/collect-<n>
  n=1
  while [ -e "/var/amap/collect-$n" ]; do n=$((n + 1)); done
  d=${1:-/var/amap/collect-$n}
  mkdir -p "$d" || { echo "cannot create $d"; exit 1; }
  cp "$CAP" "$d/" 2>/dev/null
  cp "$LOG" "$d/" 2>/dev/null
  cp "$PPS" "$d/" 2>/dev/null
  status > "$d/status.txt" 2>&1
  report > "$d/report.txt" 2>&1
  echo "collected into $d:"
  ls -l "$d"
}

case "${1:-}" in
  plan) plan ;;
  on) shift; on "$@" ;;
  off) off ;;
  exp) shift; exp "$@" ;;
  mark) shift; mark "$@" ;;
  status) status ;;
  report) report ;;
  collect) shift; collect "$@" ;;
  *) sed -n '2,16p' "$0"; exit 1 ;;
esac
