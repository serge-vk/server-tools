# journal-watch's matcher. Reads rule files (the arguments), then journal entries
# as JSON lines on stdin (journalctl --output=json). For each rule that reaches its
# count, writes <hits>/hit.<rule>: first line "<count> <ntfy priority>", then up to
# <samples> matching messages.
# Plain POSIX awk (mawk, gawk, busybox): extended regular expressions, case-sensitive.

# The string value of "key" in a JSON line, or "" (also for non-string values,
# such as messages journald stores as byte arrays).
function jfield(line, key,    i, s, v) {
  i = index(line, "\"" key "\":\"")
  if (!i) return ""
  s = substr(line, i + length(key) + 4)
  if (!match(s, /^([^"\\]|\\.)*/)) return ""
  v = substr(s, 1, RLENGTH)
  if (index(v, "\\")) {
    gsub(/\\n/, " ", v); gsub(/\\t/, " ", v); gsub(/\\r/, "", v)
    gsub(/\\u001b\[[0-9;]*m/, "", v)          # colour codes
    gsub(/\\"/, "\"", v); gsub(/\\\//, "/", v); gsub(/\\\\/, "\\", v)
  }
  return v
}

FILENAME != "/dev/stdin" {
  # A rule line: name  source  max-priority  min-count  ntfy-priority  regex...
  if ($0 ~ /^[ \t]*(#|$)/) next
  if (NF < 6) { printf "journal-watch: %s:%d: needs 6 fields, skipped\n", FILENAME, FNR > "/dev/stderr"; next }
  n++
  name[n] = $1; src[n] = $2; maxpri[n] = $3; mincount[n] = $4 + 0; nprio[n] = $5
  re = $0
  sub(/^[ \t]*[^ \t]+[ \t]+[^ \t]+[ \t]+[^ \t]+[ \t]+[^ \t]+[ \t]+[^ \t]+[ \t]+/, "", re)
  sub(/[ \t]+$/, "", re)
  rx[n] = re
  next
}

{
  ident = jfield($0, "SYSLOG_IDENTIFIER")
  if (ident == "") ident = jfield($0, "_COMM")
  if (ident == "journal-watch") next           # never match our own output
  unit = jfield($0, "_SYSTEMD_UNIT")
  if (unit == "" || unit ~ /^user@/) unit = jfield($0, "_SYSTEMD_USER_UNIT")
  pri = jfield($0, "PRIORITY"); if (pri == "") pri = 6
  msg = jfield($0, "MESSAGE")
  if (msg == "") next
  for (r = 1; r <= n; r++) {
    if (src[r] != "*" && ident !~ src[r] && unit !~ src[r]) continue
    if (maxpri[r] != "-" && pri + 0 > maxpri[r] + 0) continue
    if (rx[r] != "-" && msg !~ rx[r]) continue
    count[r]++
    if (count[r] <= samples) {
      if (length(msg) > 300) msg = substr(msg, 1, 300) "..."
      text[r] = text[r] (ident != "" ? ident : unit) ": " msg "\n"
    }
  }
}

END {
  for (r = 1; r <= n; r++) {
    if (count[r] < mincount[r] || count[r] == 0) continue
    f = hits "/hit." name[r]
    printf "%d %s\n%s", count[r], nprio[r], text[r] > f
    if (count[r] > samples) printf "... and %d more\n", count[r] - samples > f
    close(f)
  }
}
