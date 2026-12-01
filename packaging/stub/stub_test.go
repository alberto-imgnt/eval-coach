package main

import (
	"archive/zip"
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func newTestLauncher(t *testing.T, input string) (*launcher, *bytes.Buffer) {
	t.Helper()
	var out bytes.Buffer
	home := t.TempDir()
	return &launcher{
		in:           bufio.NewReader(strings.NewReader(input)),
		out:          &out,
		version:      "3.13.17",
		sha256:       strings.Repeat("a", 64),
		url:          "https://example.invalid/python.zip",
		profile:      home,
		tempDir:      t.TempDir(),
		probeTimeout: time.Second,
		freeMB:       func(string) (uint64, bool) { return 5000, true },
		pause:        time.Millisecond,
	}, &out
}

func writeZip(t *testing.T, path string, files map[string]string) []byte {
	t.Helper()
	var buf bytes.Buffer
	archive := zip.NewWriter(&buf)
	for name, body := range files {
		w, err := archive.Create(name)
		if err != nil {
			t.Fatal(err)
		}
		w.Write([]byte(body))
	}
	archive.Close()
	if err := os.WriteFile(path, buf.Bytes(), 0o644); err != nil {
		t.Fatal(err)
	}
	return buf.Bytes()
}

func TestAskAcceptsYesAndRetriesUnclearAnswers(t *testing.T) {
	l, out := newTestLauncher(t, "maybe & \"\r\nY\r\n")
	if !l.ask() {
		t.Fatal("expected yes after one unclear answer")
	}
	if !strings.Contains(out.String(), msgAskAgain) {
		t.Fatal("an unclear answer must be asked again")
	}
}

func TestAskDeclinesOnNoNothingOrThreeUnclearAnswers(t *testing.T) {
	for _, input := range []string{"N\r\n", "no\n", "", "x\r\nq\r\nz\r\nY\r\n"} {
		l, _ := newTestLauncher(t, input)
		if l.ask() {
			t.Errorf("input %q must count as declining", input)
		}
	}
}

func TestFetchFromALocalFileAndHash(t *testing.T) {
	dir := t.TempDir()
	source := filepath.Join(dir, "in.zip")
	data := writeZip(t, source, map[string]string{"python.exe": "x"})
	dest := filepath.Join(dir, "out.zip")
	uri := "file:///" + filepath.ToSlash(source)
	if err := fetch(uri, dest); err != nil {
		t.Fatal(err)
	}
	sum := sha256.Sum256(data)
	got, err := fileSHA256(dest)
	if err != nil || got != hex.EncodeToString(sum[:]) {
		t.Fatalf("hash %s, err %v", got, err)
	}
	if err := fetch("file:///"+filepath.ToSlash(filepath.Join(dir, "missing.zip")), dest); err == nil {
		t.Fatal("a missing file must fail")
	}
}

func TestUnzipRefusesPathsOutsideItsFolder(t *testing.T) {
	dir := t.TempDir()
	for _, name := range []string{"../evil.txt", "..\\evil.txt", "sub/../../evil.txt", "C:/evil.txt", "/evil.txt"} {
		archive := filepath.Join(dir, "bad.zip")
		writeZip(t, archive, map[string]string{name: "x"})
		dest := filepath.Join(dir, "dest")
		if err := unzipSafe(archive, dest); err == nil {
			t.Errorf("%q must be refused", name)
		}
		if _, err := os.Stat(filepath.Join(dir, "evil.txt")); err == nil {
			t.Errorf("%q escaped the folder", name)
		}
		os.RemoveAll(dest)
	}
}

func TestUnzipUnpacksNestedFiles(t *testing.T) {
	dir := t.TempDir()
	archive := filepath.Join(dir, "ok.zip")
	writeZip(t, archive, map[string]string{"python.exe": "x", "lib/a.txt": "y"})
	dest := filepath.Join(dir, "dest")
	if err := unzipSafe(archive, dest); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Join(dest, "lib", "a.txt")); err != nil {
		t.Fatal(err)
	}
}

func TestStoreFolderIsNeverARunnableCandidate(t *testing.T) {
	if !isStorePlaceholder(`C:\Users\a\AppData\Local\Microsoft\WindowsApps\python.exe`) {
		t.Error("the Store folder must be skipped")
	}
	if isStorePlaceholder(`C:\Python313\python.exe`) {
		t.Error("an ordinary folder must not be skipped")
	}
}

func TestSearchPathReadsOnlyAbsolutePathEntries(t *testing.T) {
	dir := t.TempDir()
	os.WriteFile(filepath.Join(dir, "python.exe"), []byte("x"), 0o644)
	wd, _ := os.Getwd()
	defer os.Chdir(wd)
	os.Chdir(dir)
	if got := searchPath(".;;", "python"); len(got) != 0 {
		t.Errorf("the current folder must not be searched: %v", got)
	}
	if got := searchPath(dir+";"+dir, "python"); len(got) != 1 {
		t.Errorf("want one match, got %v", got)
	}
}

func TestProbeNeedsTheTokenAndAFreshAnswer(t *testing.T) {
	l, _ := newTestLauncher(t, "")
	real := filepath.Join(t.TempDir(), "python.exe")
	os.WriteFile(real, []byte("x"), 0o644)

	l.run = func(path string, args []string, dir string, limit time.Duration) ([]byte, error) {
		code := args[len(args)-1]
		token := code[strings.Index(code, "'EC")+1 : strings.Index(code, "');print(sys")]
		return []byte(token + "\r\n" + real + "\r\n"), nil
	}
	if got := l.probe(t.TempDir(), "C:\\x\\python.exe", []string{"-B"}, false); got != real {
		t.Errorf("want the interpreter's own path, got %q", got)
	}
	l.run = func(string, []string, string, time.Duration) ([]byte, error) { return []byte("Python 3.12.0\r\n"), nil }
	if got := l.probe(t.TempDir(), "C:\\x\\python.exe", []string{"-B"}, false); got != "" {
		t.Errorf("no token must be refused, got %q", got)
	}
	l.run = func(string, []string, string, time.Duration) ([]byte, error) { return nil, errors.New("timed out") }
	if got := l.probe(t.TempDir(), "C:\\x\\python.exe", []string{"-B"}, false); got != "" {
		t.Errorf("a failed run must be refused, got %q", got)
	}
}

func TestProbeSkipsThePlaceholderWithoutRunningIt(t *testing.T) {
	l, _ := newTestLauncher(t, "")
	l.run = func(string, []string, string, time.Duration) ([]byte, error) {
		t.Fatal("the placeholder was run")
		return nil, nil
	}
	l.probe(t.TempDir(), `C:\Users\a\AppData\Local\Microsoft\WindowsApps\python.exe`, []string{"-B"}, false)
}

func TestHungProgramIsStopped(t *testing.T) {
	dir := t.TempDir()
	started := time.Now()
	_, err := runLimited(os.Getenv("ComSpec"), []string{"/c", "ping -n 30 127.0.0.1 >nul"}, dir, 500*time.Millisecond)
	if err == nil || time.Since(started) > 10*time.Second {
		t.Fatalf("the program must be stopped at its limit (err %v, took %v)", err, time.Since(started))
	}
}

func installWith(t *testing.T, payload []byte, pinned string, input string) (*launcher, string, int) {
	t.Helper()
	l, out := newTestLauncher(t, input)
	l.sha256 = pinned
	source := filepath.Join(t.TempDir(), "python.zip")
	os.WriteFile(source, payload, 0o644)
	l.download = fetch
	l.url = "file:///" + filepath.ToSlash(source)
	l.run = func(string, []string, string, time.Duration) ([]byte, error) { return nil, errors.New("not python") }
	work, _ := os.MkdirTemp(l.tempDir, "ec-setup-")
	py, code := l.install(work, false)
	if py != "" {
		t.Fatalf("nothing should be installed: %s", py)
	}
	return l, out.String(), code
}

func TestAHashMismatchDeletesTheFileAndInstallsNothing(t *testing.T) {
	payload := []byte("not the pinned archive")
	l, out, code := installWith(t, payload, strings.Repeat("0", 64), "Y\r\n")
	if code != 1 || !strings.Contains(out, "failed its safety check") || !strings.Contains(out, "cannot be turned off") {
		t.Fatalf("code %d, output %s", code, out)
	}
	entries, _ := os.ReadDir(l.privateDir())
	if len(entries) != 0 {
		t.Fatalf("the runtime folder must be empty, found %v", entries)
	}
}

func TestAnArchiveThatRunsNoPythonIsNotPlaced(t *testing.T) {
	archive := filepath.Join(t.TempDir(), "a.zip")
	data := writeZip(t, archive, map[string]string{"readme.txt": "x"})
	sum := sha256.Sum256(data)
	l, out, code := installWith(t, data, hex.EncodeToString(sum[:]), "Y\r\n")
	if code != 1 || !strings.Contains(out, "Antivirus") {
		t.Fatalf("code %d, output %s", code, out)
	}
	entries, _ := os.ReadDir(l.privateDir())
	if len(entries) != 0 {
		t.Fatalf("the runtime folder must be empty, found %v", entries)
	}
}

func TestDecliningInstallsNothing(t *testing.T) {
	l, out, code := installWith(t, []byte("x"), strings.Repeat("0", 64), "N\r\n")
	if code != 0 || !strings.Contains(out, "Nothing was installed") {
		t.Fatalf("code %d, output %s", code, out)
	}
	if _, err := os.Stat(l.privateDir()); err == nil {
		t.Fatal("the runtime folder must not be created")
	}
}

func TestATimedOutDownloadIsReportedAsATimeout(t *testing.T) {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer listener.Close()
	server := httptest.NewUnstartedServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
		time.Sleep(3 * time.Second)
	}))
	server.Listener = listener
	server.Start()
	defer server.Close()

	oldTimeout, oldRetries := overallTimeout, retries
	overallTimeout, retries = 300*time.Millisecond, 0
	defer func() { overallTimeout, retries = oldTimeout, oldRetries }()

	err = fetch(server.URL, filepath.Join(t.TempDir(), "x.zip"))
	if !errors.Is(err, errTimeout) {
		t.Fatalf("want a timeout, got %v", err)
	}
}

func TestAStampLessBuildRefusesToRun(t *testing.T) {
	l, out := newTestLauncher(t, "")
	l.sha256 = ""
	if code := l.main(nil); code == 0 || !strings.Contains(out.String(), "not built correctly") {
		t.Fatalf("code %d, output %s", code, out.String())
	}
}

func TestTheEnvironmentCannotChangeTheRequiredHash(t *testing.T) {
	t.Setenv("EVAL_COACH_PYTHON_SHA256", strings.Repeat("b", 64))
	pySHA256 = strings.Repeat("c", 64)
	pyVersion, pyURL = "3.13.17", "https://example.invalid/p.zip"
	defer func() { pySHA256, pyVersion, pyURL = "", "", "" }()
	if got := newLauncher().sha256; got != strings.Repeat("c", 64) {
		t.Fatalf("the hash came from %s", got)
	}
}
