package agent

import (
	"regexp"
	"strings"
)

// maxZPLBytes mirrors backend/labels/zpl.py MAX_ZPL_BYTES.
const maxZPLBytes = 4_000_000

var allowedCommands = map[string]bool{
	"XA": true, "XZ": true, "PW": true, "LL": true, "LH": true, "FO": true, "FB": true,
	"FH": true, "FD": true, "FS": true, "BY": true, "BE": true, "BC": true, "BQ": true,
	"GB": true, "PQ": true,
}

var commandMark = regexp.MustCompile(`([\^~])([A-Za-z0-9@]{0,2})`)

// FindDisallowed lists the commands in a ZPL script that this system never generates. An empty
// result means the script may be printed. `~` commands (which store data on the printer, reset it
// or change its settings) are always refused. `^A` is the font command and carries its font letter,
// so it is matched on its first character. Field data cannot hide a command: the server writes
// ^ and ~ inside data as _5E and _7E.
func FindDisallowed(zpl string) []string {
	if len(zpl) > maxZPLBytes {
		return []string{"script is too large"}
	}
	for _, r := range zpl {
		if r > 126 || (r < 32 && r != '\r' && r != '\n') {
			return []string{"non-printable characters"}
		}
	}
	seen := map[string]bool{}
	var bad []string
	add := func(s string) {
		if !seen[s] {
			seen[s] = true
			bad = append(bad, s)
		}
	}
	for _, m := range commandMark.FindAllStringSubmatch(zpl, -1) {
		mark, name := m[1], m[2]
		switch {
		case mark == "~":
			add("~" + name)
		case !strings.HasPrefix(name, "A") && !allowedCommands[name]:
			add("^" + name)
		}
	}
	return bad
}
