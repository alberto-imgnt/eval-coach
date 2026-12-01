#!/bin/sh
# guard.sh: ends the eval-coach server when the app is gone.
#
#   guard.sh watch APP_PID   stay running until the app ends, then stop the recorded server and everything it started
#   guard.sh sweep           stop a server left behind by an app that is gone, and remove its record
#
# The app starts the guard detached, so force-quitting the app does not end it. The record is
# ~/.eval-coach/run/app.json. A process is signalled only when its pid still has the start time that was recorded,
# so a reused pid is never touched. Plain sh, system tools by full path.

RUN="$HOME/.eval-coach/run"
RECORD="$RUN/app.json"
PLUTIL=/usr/bin/plutil
PS=/bin/ps

field() {
  "$PLUTIL" -extract "$1" raw -o - "$RECORD" 2>/dev/null
}

start_of() {
  "$PS" -o lstart= -p "$1" 2>/dev/null | /usr/bin/sed 's/^ *//; s/ *$//'
}

same_process() {
  # $1 pid, $2 recorded start time
  [ -n "$1" ] && [ -n "$2" ] && [ "$(start_of "$1")" = "$2" ]
}

group_alive() {
  kill -0 -- "-$1" 2>/dev/null
}

wait_group_end() {
  # $1 group, $2 tenths of a second
  n=0
  while group_alive "$1"; do
    if [ "$n" -ge "$2" ]; then
      return 1
    fi
    sleep 0.1
    n=$((n + 1))
  done
  return 0
}

stop_group() {
  group="$1"
  group_alive "$group" || return 0
  kill -INT -- "-$group" 2>/dev/null
  wait_group_end "$group" 50 && return 0
  kill -TERM -- "-$group" 2>/dev/null
  wait_group_end "$group" 20 && return 0
  kill -KILL -- "-$group" 2>/dev/null
  wait_group_end "$group" 20
  return 0
}

cleanup_server() {
  [ -f "$RECORD" ] || return 0
  server_pid="$(field serverPid)"
  server_group="$(field serverGroup)"
  server_start="$(field serverStart)"
  # The group is signalled only while its leader is still the recorded server. A leader that is gone but whose
  # group still has members is a stray of the server, so it is swept as well.
  if same_process "$server_pid" "$server_start" || { [ -n "$server_group" ] && group_alive "$server_group" && [ -z "$(start_of "$server_pid")" ]; }; then
    stop_group "$server_group"
  fi
  rm -f "$RECORD"
}

app_alive() {
  same_process "$1" "$2"
}

case "$1" in
  watch)
    app_pid="$2"
    [ -f "$RECORD" ] || exit 0
    app_start="$(field appStart)"
    while app_alive "$app_pid" "$app_start"; do
      sleep 1
    done
    # Another app may have started since and written its own record: only a record that is still ours is cleaned.
    if [ "$(field appPid)" = "$app_pid" ]; then
      cleanup_server
    fi
    ;;
  sweep)
    [ -f "$RECORD" ] || exit 0
    if ! app_alive "$(field appPid)" "$(field appStart)"; then
      cleanup_server
    fi
    ;;
esac
exit 0
