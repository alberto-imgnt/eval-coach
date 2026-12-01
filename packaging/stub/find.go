package main

import (
	"crypto/rand"
	"encoding/hex"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// runFunc runs a program with arguments only, no input and a time limit, and returns what it printed.
type runFunc func(path string, args []string, dir string, limit time.Duration) ([]byte, error)

const storeFolder = `\microsoft\windowsapps\`

// isStorePlaceholder reports whether a path is under the Microsoft Store app folder. Those
// files are never run, so the Store can never open.
func isStorePlaceholder(path string) bool {
	return strings.Contains(strings.ToLower(path)+`\`, storeFolder)
}

// searchPath returns every file with the given name on PATH, in order. It reads only the PATH
// entries, so a file in the current folder is never found.
func searchPath(pathEnv, name string) []string {
	var found []string
	seen := map[string]bool{}
	for _, dir := range filepath.SplitList(pathEnv) {
		dir = strings.Trim(dir, `"`)
		if dir == "" || !filepath.IsAbs(dir) {
			continue
		}
		candidate := filepath.Join(dir, name+".exe")
		key := strings.ToLower(candidate)
		if seen[key] {
			continue
		}
		if info, err := os.Stat(candidate); err == nil && !info.IsDir() {
			seen[key] = true
			found = append(found, candidate)
		}
	}
	return found
}

// findPython tries python, python3 and then py -3 from PATH. It returns "" when none works.
func (l *launcher) findPython(work string) string {
	for _, name := range []string{"python", "python3"} {
		for _, candidate := range searchPath(l.pathEnv, name) {
			if py := l.probe(work, candidate, []string{"-B"}, false); py != "" {
				return py
			}
		}
	}
	for _, candidate := range searchPath(l.pathEnv, "py") {
		if py := l.probe(work, candidate, []string{"-3", "-B"}, true); py != "" {
			return py
		}
	}
	return ""
}

// probe runs one candidate and returns the Python it proved to be, or "". The candidate must
// print this run's random token and be Python 3.9 or later. isLauncher is true for py.exe,
// which is only a launcher and so counts only through the path the interpreter reports.
func (l *launcher) probe(work, candidate string, args []string, isLauncher bool) string {
	if isStorePlaceholder(candidate) {
		return ""
	}
	raw := make([]byte, 8)
	if _, err := rand.Read(raw); err != nil {
		return ""
	}
	token := "EC" + hex.EncodeToString(raw)
	code := "import sys,ctypes;sys.version_info>=(3,9) or sys.exit(1);" +
		"sys.stdout.reconfigure(encoding='utf-8');print('" + token + "');print(sys.executable)"
	out, err := l.run(candidate, append(append([]string{}, args...), "-c", code), work, l.probeTimeout)
	if err != nil {
		return ""
	}
	lines := strings.Split(strings.ReplaceAll(string(out), "\r\n", "\n"), "\n")
	if len(lines) == 0 || strings.TrimSpace(lines[0]) != token {
		return ""
	}
	if len(lines) > 1 {
		reported := strings.TrimSpace(lines[1])
		if reported != "" {
			if info, err := os.Stat(reported); err == nil && !info.IsDir() {
				return reported
			}
		}
	}
	if isLauncher {
		return ""
	}
	return candidate
}
