#!/bin/ksh
# CarPlay Advanced Settings (plugin CarPlayMenu): "Copy logs to USB", "Install update from USB" and "Restart head unit".
#   usb.sh copy   [who]   copy the logs to the USB stick's top folder, as cpa_<MMDD>_<HHMM>_<name> (no folder made there)
#   usb.sh update [who]   install the newest complete CPA_own_v<version> folder from the stick (one nested level allowed)
#   usb.sh reboot [who]   restart the head unit, waiting for another USB run and any installer lock to finish first
# Started by the menu plugin or, through /dev/shmem/carplaymenu-usbreq, by librghook inside mm-ipod. One run at a time.
# The result for the menu is /dev/shmem/carplaymenu-usb.result; every step goes to carplaymenu-usb.log and the installer's
# output to carplaymenu-update.log in the same folder. The script runs from a copy in /dev/shmem so an update can replace
# the plugin folder. QNX /dev/shmem takes no folders, so the lock is a file. LD_PRELOAD is dropped before any command:
# mm-ipod's librghook can disappear during an update and would otherwise break the installer and its rollback.
unset LD_PRELOAD
PATH=/bin:/usr/bin:/sbin:/usr/sbin:/proc/boot:$PATH
export PATH

# USB_* overrides are for host tests only. With them unset, every path and timeout keeps its production value:
#   USB_PLUGIN, USB_DEST, USB_KEEP, USB_RES, USB_LOG, USB_ULOG, USB_LOCK, USB_INSTALL_LOCK,
#   USB_USB_DIRS (colon/space separated), USB_IAP_DIR, USB_HMI_LOG, USB_TZF, USB_SELF, USB_KSH,
#   USB_ONOFF_BINS, USB_ONOFF_JACINTO, USB_CPREBOOT_ALT, USB_REBOOT_WAIT, USB_REBOOT_INSTALL_WAIT,
#   USB_INSTALL_PID_CHECK, USB_WAIT_S.
TZF=${USB_TZF:-/dev/shmem/carplaymenu-tz}
if [ -f "$TZF" ]; then
  read -r TZ < "$TZF"   # no final newline still sets TZ although read returns 1
  [ -n "$TZ" ] && export TZ
fi
case "$0" in
  /dev/shmem/carplaymenu-usb*.sh|"${USB_SELF:-none}") ;;
  *) K=${USB_KSH:-/bin/ksh}; [ -x "$K" ] || K=/bin/sh
     if [ -n "${USB_SELF:-}" ]; then SELF=$USB_SELF; else SELF=/dev/shmem/carplaymenu-usb-$$.sh; fi
     cp "$0" "$SELF" 2>/dev/null && USB_SELF_COPY=$SELF exec "$K" "$SELF" "$@" ;;
esac

ACT=$1
WHO=${2:-?}
REQID=${3:-0}
RES=${USB_RES:-/dev/shmem/carplaymenu-usb.result}
LOG=${USB_LOG:-/dev/shmem/carplaymenu-usb.log}
ULOG=${USB_ULOG:-/dev/shmem/carplaymenu-update.log}
LOCK=${USB_LOCK:-/dev/shmem/carplaymenu-usb.lock}
DEST=${USB_DEST:-/fs/sda1/opt/cpa-own}
PLUGIN=${USB_PLUGIN:-/var/opt/hmi/data/rw/Plugins/CarPlayMenu}
IAP=${USB_IAP_DIR:-/var/iap}
HMILOG=${USB_HMI_LOG:-/dev/shmem/carplaymenu.log}
IL=${USB_INSTALL_LOCK:-/var/opt/carplay-advanced.lock}
CPREBOOT_ALT=${USB_CPREBOOT_ALT:-/fs/sda1/opt/hmi/data/ID5/Plugins/CarPlayMenu/libcpreboot.so}
ONOFF_JACINTO=${USB_ONOFF_JACINTO:-/net/hu-jacinto/opt/car/bin/OnOffDSICommander}

# The logs kept on disk (boot.sh keeps .1 .. .4 of each): usb.sh's lines and the installer's output go there too.
if [ -n "${USB_KEEP:-}" ]; then
  KEEP=$USB_KEEP
else
  KEEP=/var/opt/hmi/data/rw/carplaymenu/logs
  [ -d /var/opt/hmi/data/rw/carplaymenu ] || KEEP=/fs/sda1/opt/hmi/data/ID5/carplaymenu/logs
fi
[ -d "$KEEP" ] || mkdir -p "$KEEP" 2>/dev/null

log() {
  echo "usb.sh ($WHO): $*" >> "$LOG"
  echo "usb.sh ($WHO): $*" >> "$KEEP/carplaymenu-usb.log" 2>/dev/null
}
result() {
  line="$*"
  state=${line%% *}
  text=${line#* }
  [ "$state" != run ] || text=starting
  echo "$state $ACT $REQID $text" > "$RES.tmp" 2>/dev/null && mv "$RES.tmp" "$RES" 2>/dev/null || echo "$state $ACT $REQID $text" > "$RES"
  log "$state $text"
}

# One at a time: the lock file holds the running script's pid and is created with noclobber. If the shell cannot do that,
# the run goes on without the lock (the menu and librghook already start one at a time) and says so. Reboot waits up to
# two minutes for another run, never rebooting in the middle of an install.
take_lock() { ( set -C; echo $$ > "$LOCK" ) 2>/dev/null; }
other_run() {
  op=$(cat "$LOCK" 2>/dev/null)
  if [ -z "$op" ]; then
    # Another shell may have created the noclobber file but not written its pid yet. Never steal it immediately.
    sleep 1
    op=$(cat "$LOCK" 2>/dev/null)
  fi
  case "$op" in ''|*[!0-9]*) echo "starting"; return 0 ;; esac
  if [ "$op" != "$$" ] && kill -0 "$op" 2>/dev/null; then
    echo "$op"
  elif [ -n "$op" ]; then
    rm -rf "$LOCK"
  fi
}
locked=
trap 'if [ "$locked" = 1 ] && [ "$(cat "$LOCK" 2>/dev/null)" = "$$" ]; then rm -f "$LOCK"; fi; [ -z "${USB_SELF_COPY:-}" ] || rm -f "$USB_SELF_COPY"' 0
take_lock && locked=1
if [ -z "$locked" ]; then
  op=$(other_run)
  if [ -n "$op" ] && [ "$ACT" = reboot ]; then
    log "reboot: another run ($op) is going on: waiting for it (2 minutes at most)"
    result "run reboot (waiting for $op)"
    w=0
    while [ -n "$op" ] && [ "$w" -lt "${USB_WAIT_S:-120}" ]; do
      sleep 2
      w=$((w + 2))
      if take_lock; then locked=1; op=; break; fi
      op=$(other_run)
    done
    if [ -n "$op" ]; then
      result "fail another run ($op) still going on after 2 minutes: no reboot"
      log "reboot: another run ($op) still going on after 2 minutes: no reboot"
      exit 0
    fi
  elif [ -n "$op" ]; then
    log "$ACT: another run ($op) is going on"
    result "fail another USB operation ($op) is going on; try again afterwards"
    exit 0
  fi
  [ -n "$locked" ] || { take_lock && locked=1; } || log "$ACT: no lock ($LOCK cannot be made): going on without it"
fi
result "run $ACT"

usb_dirs() {
  # USB_USB_DIRS may be colon- or whitespace-separated. QNX's shell expands the list with this IFS; no array is used.
  if [ -n "${USB_USB_DIRS:-}" ]; then
    saved_ifs=$IFS
    IFS=': 	'
    IFS="$IFS
"
    for d in $USB_USB_DIRS; do
      [ -d "$d" ] && echo "$d"
    done
    IFS=$saved_ifs
  else
    for d in /mnt/umass*; do
      [ -d "$d" ] && echo "$d"
    done
  fi
}
stamp() {
  s=$(date +%m%d_%H%M 2>/dev/null)
  [ -n "$s" ] && echo "$s" || echo "x$$"
}

copy_logs() {
  ts=$(stamp)
  n=0
  for u in $(usb_dirs); do
    if ! (: > "$u/.cpa_test") 2>/dev/null; then
      log "copy: $u cannot be written"
      continue
    fi
    rm -f "$u/.cpa_test"
    # This boot's and the four previous logs; kept files get a kept_ prefix on the stick.
    for f in "$IAP/rghook.log" "$IAP/rghook.log.1" "$IAP/rghook.log.2" "$IAP/rghook.log.3" "$IAP/rghook.log.4" \
             "$HMILOG" "$ULOG" "$LOG" \
             "$KEEP/carplaymenu.log" "$KEEP/carplaymenu.log.1" "$KEEP/carplaymenu.log.2" "$KEEP/carplaymenu.log.3" "$KEEP/carplaymenu.log.4" \
             "$KEEP/carplaymenu-usb.log" "$KEEP/carplaymenu-usb.log.1" "$KEEP/carplaymenu-usb.log.2" \
             "$KEEP/carplaymenu-usb.log.3" "$KEEP/carplaymenu-usb.log.4" \
             "$KEEP/carplaymenu-update.log" "$KEEP/carplaymenu-update.log.1" "$KEEP/carplaymenu-update.log.2" \
             "$KEEP/carplaymenu-update.log.3" "$KEEP/carplaymenu-update.log.4"; do
      [ -f "$f" ] || continue
      b=${f##*/}
      case "$f" in "$KEEP"/*) b=kept_$b ;; esac
      if cp "$f" "$u/cpa_${ts}_$b" 2>/dev/null; then
        n=$((n + 1))
      else
        log "copy: $f -> $u failed"
      fi
    done
    [ "$n" -gt 0 ] && { result "ok $n files to $u (cpa_${ts}_...)"; return 0; }
  done
  [ -n "$(usb_dirs)" ] && result "fail no log copied (the stick cannot be written?)" || result "fail no USB stick (/mnt/umass*)"
  return 1
}

vkey() {  # CPA_own_v1.4.2 -> 1004002; leading zeroes are removed because ksh rejects 08/09 as octal
  v=${1##*CPA_own_v}
  v=${v%%[!0-9.]*}
  a=${v%%.*}; r=${v#"$a"}; r=${r#.}
  b=${r%%.*}; r=${r#"$b"}; r=${r#.}
  c=${r%%.*}
  while [ "${a#0}" != "$a" ]; do a=${a#0}; done
  while [ "${b#0}" != "$b" ]; do b=${b#0}; done
  while [ "${c#0}" != "$c" ]; do c=${c#0}; done
  echo $(( ${a:-0} * 1000000 + ${b:-0} * 1000 + ${c:-0} ))
}

installer_pid_alive() {  # $1: PID; USB_INSTALL_PID_CHECK is for host tests only
  if [ -n "${USB_INSTALL_PID_CHECK:-}" ]; then "$USB_INSTALL_PID_CHECK" "$1"
  else kill -0 "$1" 2>/dev/null; fi
}

# 0 = no active installer lock (a dead one is removed); 1 = busy/unsafe to interrupt; 2 = empty/invalid starting PID.
install_lock_state() {
  [ -d "$IL" ] || return 0
  ip=$(cat "$IL/pid" 2>/dev/null)
  if [ -z "$ip" ]; then sleep 1; ip=$(cat "$IL/pid" 2>/dev/null); fi
  case "$ip" in
    ''|*[!0-9]*) return 2 ;;
  esac
  if installer_pid_alive "$ip"; then
    INSTALL_PID=$ip
    return 1
  fi
  rm -rf "$IL" && log "install lock: removed the stale lock (pid $ip not running)"
  return 0
}

update() {
  [ -f "$PLUGIN/hud_only" ] || { result "fail not a HUD-only install: the full plugin is installed from a computer"; return 1; }
  best=
  bestu=
  bestk=-1
  for u in $(usb_dirs); do
    for d in "$u"/CPA_own_v* "$u"/CPA_own_v*/CPA_own_v*; do
      [ -d "$d/plugin" ] && [ -f "$d/VERSION.txt" ] && [ -f "$d/carplay-advanced.sh" ] || continue
      k=$(vkey "${d##*/}")
      log "update: found $d ($k)"
      if [ "$k" -gt "$bestk" ]; then best=$d; bestu=$u; bestk=$k; fi
    done
  done
  [ -n "$best" ] || { result "fail no CPA_own_v... folder with plugin/, VERSION.txt and carplay-advanced.sh on the stick"; return 1; }
  name=${best##*/}

  # A stale installer lock left by a dead process is removed; a live install is never disturbed.
  install_lock_state
  lock_rc=$?
  if [ "$lock_rc" -eq 2 ]; then
    result "fail another install is starting or its lock has no pid: will not remove it"
    return 1
  elif [ "$lock_rc" -eq 1 ]; then
    result "fail another install ($INSTALL_PID) is going on"
    return 1
  fi

  mkdir -p "$DEST" || { result "fail cannot make $DEST"; return 1; }
  rm -rf "$DEST/$name"
  cp -r "$best" "$DEST/" || { result "fail cannot copy $best to $DEST"; return 1; }
  log "update: installing $name"
  echo "=== $(date 2>/dev/null) $name from $best ($WHO)" > "$ULOG"
  # Do not pass --kind id6: the main installer chooses its QNX default/detection for this unit.
  ( unset LD_PRELOAD; cd "$DEST/$name" && sh carplay-advanced.sh install --payload "$DEST/$name/plugin" --mode hud --yes ) >> "$ULOG" 2>&1
  rc=$?

  [ -d "$KEEP" ] || mkdir -p "$KEEP" 2>/dev/null  # the install may have recreated the settings folder
  [ -s "$ULOG" ] && cat "$ULOG" >> "$KEEP/carplaymenu-update.log" 2>/dev/null
  ts=$(stamp)
  cp "$ULOG" "$bestu/cpa_${ts}_update.log" 2>/dev/null
  if [ "$rc" -eq 0 ] && grep -q 'SUCCESS' "$ULOG"; then
    result "ok $name installed: restart the head unit"
    return 0
  fi
  result "fail $name not installed (exit $rc): see cpa_${ts}_update.log on the stick"
  return 1
}

# OnOffDSICommander appreset, then libcpreboot.so if the unit is still running. Asked through mm-ipod (root); an HMI-only
# attempt without a CarPlay session may lack permission and is logged. No command other than appreset is sent to OnOff.
ONOFF_BINS=${USB_ONOFF_BINS:-'/opt/core/bin/OnOffDSICommander /opt/car/bin/OnOffDSICommander'}
REBOOT_WAIT=${USB_REBOOT_WAIT:-20}
REBOOT_INSTALL_WAIT=${USB_REBOOT_INSTALL_WAIT:-90}
reboot_install_clear() {  # wait out an SSH/other installer; never reboot in the middle of its transaction
  n=0
  while :; do
    install_lock_state
    rc=$?
    [ "$rc" -eq 0 ] && return 0
    if [ "$rc" -eq 2 ]; then
      result "fail another install is starting or its lock has no pid: reboot refused"
      return 1
    fi
    if [ "$n" -ge "$REBOOT_INSTALL_WAIT" ]; then
      result "fail another install ($INSTALL_PID) is still running: reboot refused"
      return 1
    fi
    [ "$n" -eq 0 ] && log "reboot: waiting for installer pid $INSTALL_PID"
    sleep 1
    n=$((n + 1))
  done
}
reboot_unit() {
  reboot_install_clear || return 1
  lib=
  for f in "$PLUGIN/libcpreboot.so" "$CPREBOOT_ALT"; do
    if [ -z "$lib" ] && [ -f "$f" ]; then lib=$f; fi
  done
  onoff=
  onoff_on=
  for f in $ONOFF_BINS; do
    if [ -z "$onoff" ] && [ -f "$f" ]; then onoff=$f; fi
  done
  if [ -z "$onoff" ] && [ -f "$ONOFF_JACINTO" ]; then onoff=/opt/car/bin/OnOffDSICommander; onoff_on=hu-jacinto; fi
  if [ -z "$onoff" ] && [ -z "$lib" ]; then
    result "fail neither OnOffDSICommander nor libcpreboot.so found: no reboot"
    return 1
  fi
  # Another SSH/USB installer may have started while the tool paths were being resolved.
  reboot_install_clear || return 1
  log "reboot: the logs are kept in $KEEP (boot.sh keeps them as .1 .. .4)"
  result "ok rebooting (${onoff_on:+on -f $onoff_on }${onoff:-$lib})"
  sync 2>/dev/null
  if [ -n "$onoff" ]; then
    rc=0
    if [ -n "$onoff_on" ]; then on -f "$onoff_on" "$onoff" appreset || rc=$?
    else "$onoff" appreset || rc=$?; fi
    log "reboot: $onoff appreset returned $rc"
    [ "$rc" -eq 0 ] && sleep "$REBOOT_WAIT"
    if [ -z "$lib" ]; then
      result "fail $onoff appreset did not restart the head unit, no libcpreboot.so"
      return 1
    fi
    log "reboot: still running: libcpreboot.so"
  fi
  sync 2>/dev/null
  LD_PRELOAD="$lib" /bin/cat < /dev/null
  result "fail the reboot did not happen (libcpreboot.so returned)"
  return 1
}

case "$ACT" in
  copy) copy_logs ;;
  update) update ;;
  reboot) reboot_unit ;;
  *) result "fail unknown action '$ACT'" ;;
esac
