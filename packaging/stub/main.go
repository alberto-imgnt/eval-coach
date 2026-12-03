// Command stub is eval-coach.exe: the Windows launcher. It finds Python 3.9 or later (or installs
// a private copy after asking) and runs the app archive that follows it in the same file.
package main

import (
	"bufio"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"time"
)

// Stamped at build time by tools/build_pyz.py from packaging/runtime-manifest.json.
var (
	pyVersion string
	pySHA256  string
	pyURL     string
)

type launcher struct {
	in           *bufio.Reader
	out          io.Writer
	console      bool
	version      string
	sha256       string
	url          string
	profile      string
	pathEnv      string
	tempDir      string
	ownPath      string
	probeTimeout time.Duration
	run          runFunc
	download     downloadFunc
	freeMB       func(dir string) (uint64, bool)
	pause        time.Duration
	logArgs      []string // the participant's arguments, which may name a different storage folder
}

func main() {
	restore := prepareConsole()
	code := newLauncher().main(os.Args[1:])
	restore()
	os.Exit(code)
}

func newLauncher() *launcher {
	own, _ := os.Executable()
	url := pyURL
	if override := os.Getenv("EVAL_COACH_PYTHON_URL"); override != "" && pyURL != "" {
		// A test hook: it changes where the file comes from, never the hash it must match.
		url = override
	}
	return &launcher{
		in:           bufio.NewReader(os.Stdin),
		out:          os.Stdout,
		console:      stdinIsConsole(),
		version:      pyVersion,
		sha256:       pySHA256,
		url:          url,
		profile:      os.Getenv("USERPROFILE"),
		pathEnv:      os.Getenv("PATH"),
		tempDir:      os.TempDir(),
		ownPath:      own,
		probeTimeout: 10 * time.Second,
		run:          runLimited,
		download:     fetch,
		freeMB:       freeSpaceMB,
		pause:        time.Second,
	}
}

func (l *launcher) say(format string, args ...any) {
	fmt.Fprintf(l.out, format, args...)
}

// stop reports a failure that has a message, waits for a key and returns the exit code.
func (l *launcher) stop(work string, text string, args ...any) int {
	if work != "" {
		os.RemoveAll(work)
	}
	l.say(text, args...)
	l.logLine(l.logArgs, text, args...)
	l.hold()
	return 1
}

func (l *launcher) hold() {
	l.say("%s", msgHold)
	waitForKey(l.in, l.console)
}

func (l *launcher) privateDir() string {
	return filepath.Join(l.profile, ".eval-coach", "runtime")
}

func (l *launcher) privatePython() string {
	return filepath.Join(l.privateDir(), "python", "python.exe")
}

func (l *launcher) main(args []string) int {
	l.logArgs = args
	setTitle("eval-coach setup")
	if l.version == "" || l.sha256 == "" || l.url == "" {
		return l.stop("", msgBuiltWrong)
	}

	work, err := os.MkdirTemp(l.tempDir, "ec-setup-")
	if err != nil {
		return l.stop("", msgTemp, l.tempDir)
	}

	l.say("%s", msgLooking)
	py := l.findPython(work)
	broken := false
	if py == "" {
		private := l.privatePython()
		if _, err := os.Stat(private); err == nil {
			py = l.probe(work, private, []string{"-B"}, false)
			broken = py == ""
		}
	}
	if py == "" {
		var code int
		py, code = l.install(work, broken)
		if py == "" {
			return code
		}
	}
	os.RemoveAll(work)
	return l.start(py, args)
}

// start runs the app from this file and passes the participant's arguments on.
func (l *launcher) start(py string, args []string) int {
	l.say("%s", msgStarting)
	cmd := exec.Command(py, append([]string{"-B", l.ownPath, "--python", py}, args...)...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	if logFile := l.openLog(args); logFile != nil {
		defer logFile.Close()
		cmd.Stderr = io.MultiWriter(os.Stderr, maskedWriter{l, logFile})
	}

	// Ctrl+C reaches the app too; this window waits for it instead of closing first.
	interrupts := make(chan os.Signal, 4)
	signal.Notify(interrupts, os.Interrupt)
	defer signal.Stop(interrupts)
	go func() {
		for range interrupts {
		}
	}()

	code := 0
	if err := cmd.Run(); err != nil {
		var exit *exec.ExitError
		if errors.As(err, &exit) {
			code = exit.ExitCode()
		} else {
			code = 1
		}
	}
	if code == 0 {
		return 0
	}
	l.say(msgStopped, code)
	l.logLine(args, "the app stopped with exit code %d", code)
	l.hold()
	return code
}
