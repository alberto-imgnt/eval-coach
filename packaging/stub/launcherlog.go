package main

import (
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// The launcher log holds what the launcher prints to standard error during start-up, so a failure before the
// app runs is not lost on a double-click launch. Every step ignores failure: the log must never stop the launch.
const (
	launcherLogName = "launcher.log"
	launcherLogMax  = 256 * 1024
)

// homeDir is the storage folder: the --home argument when given, else .eval-coach in the user's profile.
func (l *launcher) homeDir(args []string) string {
	for i, arg := range args {
		if arg == "--home" && i+1 < len(args) {
			return args[i+1]
		}
		if strings.HasPrefix(arg, "--home=") {
			return strings.TrimPrefix(arg, "--home=")
		}
	}
	if l.profile == "" {
		return ""
	}
	return filepath.Join(l.profile, ".eval-coach")
}

// openLog opens <home>\logs\launcher.log for appending, trimming it first when it is over the limit.
func (l *launcher) openLog(args []string) *os.File {
	home := l.homeDir(args)
	if home == "" {
		return nil
	}
	dir := filepath.Join(home, "logs")
	if os.MkdirAll(dir, 0o755) != nil {
		return nil
	}
	path := filepath.Join(dir, launcherLogName)
	if info, err := os.Stat(path); err == nil && info.Size() > launcherLogMax {
		if data, err := os.ReadFile(path); err == nil {
			os.WriteFile(path, data[len(data)-launcherLogMax/2:], 0o644)
		}
	}
	f, err := os.OpenFile(path, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return nil
	}
	return f
}

// maskProfile replaces the user's profile folder with ~.
func (l *launcher) maskProfile(text string) string {
	if l.profile == "" {
		return text
	}
	return strings.ReplaceAll(text, l.profile, "~")
}

// logLine appends one time-stamped record. It does nothing when the log cannot be opened.
func (l *launcher) logLine(args []string, format string, a ...any) {
	f := l.openLog(args)
	if f == nil {
		return
	}
	defer f.Close()
	text := l.maskProfile(strings.TrimRight(fmt.Sprintf(format, a...), "\r\n"))
	fmt.Fprintf(f, "%s %s\n", time.Now().UTC().Format(time.RFC3339), text)
}

// maskedWriter writes what the app prints to standard error into the log with the profile folder masked.
type maskedWriter struct {
	l *launcher
	w io.Writer
}

func (m maskedWriter) Write(p []byte) (int, error) {
	m.w.Write([]byte(m.l.maskProfile(string(p))))
	return len(p), nil
}
