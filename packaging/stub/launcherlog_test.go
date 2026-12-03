package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestFailureIsWrittenToTheLauncherLogWithTheProfileMasked(t *testing.T) {
	l, _ := newTestLauncher(t, "\r\n")
	l.stop("", "could not use %s\n", filepath.Join(l.profile, "folder"))
	data, err := os.ReadFile(filepath.Join(l.profile, ".eval-coach", "logs", launcherLogName))
	if err != nil {
		t.Fatal(err)
	}
	text := string(data)
	if !strings.Contains(text, "could not use ~") || strings.Contains(text, l.profile) {
		t.Fatalf("unexpected log: %q", text)
	}
}

func TestLauncherLogFollowsTheHomeArgumentAndIsTrimmed(t *testing.T) {
	l, _ := newTestLauncher(t, "\r\n")
	home := filepath.Join(t.TempDir(), "elsewhere")
	l.logArgs = []string{"--home", home}
	path := filepath.Join(home, "logs", launcherLogName)
	os.MkdirAll(filepath.Dir(path), 0o755)
	os.WriteFile(path, []byte(strings.Repeat("x", launcherLogMax+10)), 0o644)
	l.stop("", "failed\n")
	info, err := os.Stat(path)
	if err != nil || info.Size() > launcherLogMax {
		t.Fatalf("log not trimmed: %v %v", info, err)
	}
	data, _ := os.ReadFile(path)
	if !strings.HasSuffix(string(data), "failed\n") {
		t.Fatal("the new record must be last")
	}
}

func TestAnUnwritableLogFolderDoesNotStopTheLauncher(t *testing.T) {
	l, _ := newTestLauncher(t, "\r\n")
	blocker := filepath.Join(l.profile, ".eval-coach")
	os.WriteFile(blocker, []byte("a file, not a folder"), 0o644)
	if code := l.stop("", "failed\n"); code != 1 {
		t.Fatalf("code %d", code)
	}
}
