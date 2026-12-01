package main

import (
	"archive/zip"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"
)

const minFreeMB = 50

var (
	errTimeout   = errors.New("the download timed out")
	errDiskWrite = errors.New("the download could not be saved")
	errUnsafeZip = errors.New("the archive holds a path outside its folder")

	connectTimeout = 30 * time.Second
	overallTimeout = 900 * time.Second
	retryDelay     = 3 * time.Second
	retries        = 2
)

type downloadFunc func(source, dest string) error

// readAnswer returns "yes", "no" or "other" for one typed line. io.EOF means no answer at all.
func readAnswer(in io.Reader) (string, error) {
	var line []byte
	one := make([]byte, 1)
	for {
		n, err := in.Read(one)
		if n == 1 {
			if one[0] == '\n' {
				break
			}
			line = append(line, one[0])
		}
		if err != nil {
			if len(line) == 0 {
				return "other", err
			}
			break
		}
	}
	switch strings.ToUpper(strings.TrimSpace(string(line))) {
	case "Y", "YES":
		return "yes", nil
	case "N", "NO":
		return "no", nil
	}
	return "other", nil
}

// ask puts the install question up to three times. Anything but a clear yes counts as declining.
func (l *launcher) ask() bool {
	for try := 1; try <= 3; try++ {
		l.say("%s", msgAsk)
		reply, err := readAnswer(l.in)
		if reply == "yes" {
			return true
		}
		if reply == "no" || err != nil {
			l.say("\n")
			return false
		}
		if try < 3 {
			l.say("%s", msgAskAgain)
		}
	}
	return false
}

func (l *launcher) install(work string, broken bool) (string, int) {
	runtimeDir := l.privateDir()
	free, known := l.freeMB(l.profile)

	l.say("%s", msgNeedsPython)
	if broken {
		l.say("%s", msgBroken)
	}
	l.say(msgOffer, l.version, runtimeDir, l.url)
	if known {
		l.say(msgFreeSpace, free)
	}
	l.say("%s", msgNoAdmin)
	if known && free < minFreeMB {
		return "", l.stop(work, msgDisk, free)
	}
	if !l.ask() {
		os.RemoveAll(work)
		l.say("%s", msgDeclined)
		l.hold()
		return "", 0
	}

	if err := os.MkdirAll(runtimeDir, 0o755); err != nil {
		return "", l.stop(work, msgFolder, runtimeDir)
	}
	archive := filepath.Join(runtimeDir, "python-embed-"+l.version+".zip")
	staging := filepath.Join(runtimeDir, "python.new")
	final := filepath.Join(runtimeDir, "python")
	cleanup := func() {
		os.Remove(archive)
		os.RemoveAll(staging)
	}
	fail := func(text string, args ...any) (string, int) {
		cleanup()
		return "", l.stop(work, text, args...)
	}

	os.Remove(archive)
	l.say(msgDownloading, l.version)
	if err := l.download(l.url, archive); err != nil {
		switch {
		case errors.Is(err, errTimeout):
			return fail(msgTimeout)
		case errors.Is(err, errDiskWrite):
			return fail(msgDiskWrite)
		}
		return fail(msgNetwork)
	}

	l.say("%s", msgChecking)
	actual, err := fileSHA256(archive)
	if err != nil {
		return fail(msgCannotVerify)
	}
	if !strings.EqualFold(actual, l.sha256) {
		return fail(msgHash)
	}

	l.say("%s", msgUnpacking)
	os.RemoveAll(staging)
	if err := unzipSafe(archive, staging); err != nil {
		return fail(msgExtract)
	}
	pths, _ := filepath.Glob(filepath.Join(staging, "python*._pth"))
	for _, pth := range pths {
		os.Remove(pth)
	}
	if left, _ := filepath.Glob(filepath.Join(staging, "python*._pth")); len(left) > 0 {
		return fail(msgRemoved)
	}
	if _, err := os.Stat(filepath.Join(staging, "python.exe")); err != nil {
		return fail(msgRemoved)
	}

	// Run the new copy before putting it in place.
	if l.probe(work, filepath.Join(staging, "python.exe"), []string{"-B"}, false) == "" {
		return fail(msgRemoved)
	}
	if err := os.RemoveAll(final); err != nil {
		return fail(msgReplace, runtimeDir)
	}
	if _, err := os.Stat(final); err == nil {
		return fail(msgReplace, runtimeDir)
	}
	// Security software can hold the new files for a moment after the probe ran them.
	for i := 0; i < 15; i++ {
		if _, err := os.Stat(l.privatePython()); err == nil {
			break
		}
		if os.Rename(staging, final) == nil {
			break
		}
		time.Sleep(l.pause)
	}
	if _, err := os.Stat(l.privatePython()); err != nil {
		return fail(msgRemoved)
	}
	os.Remove(archive)
	l.say(msgInstalled, l.version)
	return l.privatePython(), 0
}

func fileSHA256(path string) (string, error) {
	file, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer file.Close()
	sum := sha256.New()
	if _, err := io.Copy(sum, file); err != nil {
		return "", err
	}
	return hex.EncodeToString(sum.Sum(nil)), nil
}

// fetch saves source to dest. source is an https address, or a file:// address for tests.
func fetch(source, dest string) error {
	parsed, err := url.Parse(source)
	if err != nil {
		return err
	}
	if parsed.Scheme == "file" {
		path := parsed.Path
		if len(path) > 2 && path[0] == '/' && path[2] == ':' {
			path = path[1:]
		}
		src, err := os.Open(filepath.FromSlash(path))
		if err != nil {
			return err
		}
		defer src.Close()
		return save(src, dest)
	}

	client := &http.Client{
		Timeout: overallTimeout,
		Transport: &http.Transport{
			Proxy:               http.ProxyFromEnvironment,
			DialContext:         (&net.Dialer{Timeout: connectTimeout}).DialContext,
			TLSHandshakeTimeout: connectTimeout,
		},
	}
	var last error
	for attempt := 0; attempt <= retries; attempt++ {
		if attempt > 0 {
			time.Sleep(retryDelay)
		}
		last = fetchOnce(client, source, dest)
		if last == nil || errors.Is(last, errDiskWrite) {
			return last
		}
	}
	return last
}

func fetchOnce(client *http.Client, source, dest string) error {
	res, err := client.Get(source)
	if err != nil {
		return classify(err)
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return fmt.Errorf("the server answered %d", res.StatusCode)
	}
	return save(res.Body, dest)
}

func classify(err error) error {
	var netErr net.Error
	if errors.As(err, &netErr) && netErr.Timeout() {
		return errTimeout
	}
	return err
}

func save(src io.Reader, dest string) error {
	out, err := os.Create(dest)
	if err != nil {
		return fmt.Errorf("%w: %v", errDiskWrite, err)
	}
	reader := &errorSplit{src: src}
	_, copyErr := io.Copy(out, reader)
	closeErr := out.Close()
	switch {
	case reader.err != nil:
		return classify(reader.err)
	case copyErr != nil:
		return fmt.Errorf("%w: %v", errDiskWrite, copyErr)
	case closeErr != nil:
		return fmt.Errorf("%w: %v", errDiskWrite, closeErr)
	}
	return nil
}

// errorSplit keeps read errors apart from write errors, so a full drive is not blamed on the network.
type errorSplit struct {
	src io.Reader
	err error
}

func (e *errorSplit) Read(p []byte) (int, error) {
	n, err := e.src.Read(p)
	if err != nil && err != io.EOF {
		e.err = err
	}
	return n, err
}

// unzipSafe unpacks archive into dest and refuses any entry that would land outside it.
func unzipSafe(archive, dest string) error {
	reader, err := zip.OpenReader(archive)
	if err != nil {
		return err
	}
	defer reader.Close()
	if err := os.MkdirAll(dest, 0o755); err != nil {
		return err
	}
	root := filepath.Clean(dest) + string(os.PathSeparator)
	for _, entry := range reader.File {
		if strings.Contains(entry.Name, ":") || strings.HasPrefix(entry.Name, "/") || strings.HasPrefix(entry.Name, `\`) {
			return errUnsafeZip
		}
		target := filepath.Join(dest, filepath.FromSlash(entry.Name))
		if !strings.HasPrefix(target, root) {
			return errUnsafeZip
		}
		if entry.FileInfo().IsDir() {
			if err := os.MkdirAll(target, 0o755); err != nil {
				return err
			}
			continue
		}
		if err := os.MkdirAll(filepath.Dir(target), 0o755); err != nil {
			return err
		}
		if err := extractFile(entry, target); err != nil {
			return err
		}
	}
	return nil
}

func extractFile(entry *zip.File, target string) error {
	src, err := entry.Open()
	if err != nil {
		return err
	}
	defer src.Close()
	out, err := os.Create(target)
	if err != nil {
		return err
	}
	if _, err := io.Copy(out, src); err != nil {
		out.Close()
		return err
	}
	return out.Close()
}
