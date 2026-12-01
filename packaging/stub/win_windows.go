//go:build windows

package main

import (
	"bufio"
	"bytes"
	"errors"
	"os"
	"os/exec"
	"syscall"
	"time"
	"unsafe"
)

var (
	kernel32               = syscall.NewLazyDLL("kernel32.dll")
	procSetConsoleTitle    = kernel32.NewProc("SetConsoleTitleW")
	procGetConsoleOutputCP = kernel32.NewProc("GetConsoleOutputCP")
	procSetConsoleOutputCP = kernel32.NewProc("SetConsoleOutputCP")
	procGetConsoleMode     = kernel32.NewProc("GetConsoleMode")
	procSetConsoleMode     = kernel32.NewProc("SetConsoleMode")
	procGetDiskFreeSpaceEx = kernel32.NewProc("GetDiskFreeSpaceExW")
	procCreateJobObject    = kernel32.NewProc("CreateJobObjectW")
	procSetInformationJob  = kernel32.NewProc("SetInformationJobObject")
	procAssignProcessToJob = kernel32.NewProc("AssignProcessToJobObject")
	procTerminateJobObject = kernel32.NewProc("TerminateJobObject")
)

const (
	utf8CodePage         = 65001
	createNoWindow       = 0x08000000
	enableLineInput      = 0x0002
	enableEchoInput      = 0x0004
	jobKillOnClose       = 0x2000
	jobExtendedLimitInfo = 9
	processJobAccess     = 0x0100 | 0x0001 // PROCESS_SET_QUOTA | PROCESS_TERMINATE
)

type jobBasicLimits struct {
	PerProcessUserTimeLimit int64
	PerJobUserTimeLimit     int64
	LimitFlags              uint32
	MinimumWorkingSetSize   uintptr
	MaximumWorkingSetSize   uintptr
	ActiveProcessLimit      uint32
	Affinity                uintptr
	PriorityClass           uint32
	SchedulingClass         uint32
}

type jobExtendedLimits struct {
	Basic                 jobBasicLimits
	IoInfo                [6]uint64
	ProcessMemoryLimit    uintptr
	JobMemoryLimit        uintptr
	PeakProcessMemoryUsed uintptr
	PeakJobMemoryUsed     uintptr
}

// prepareConsole makes the window show UTF-8, so a folder name with accents prints right, and
// returns a function that puts the previous setting back.
func prepareConsole() func() {
	previous, _, _ := procGetConsoleOutputCP.Call()
	if previous == 0 {
		return func() {}
	}
	procSetConsoleOutputCP.Call(utf8CodePage)
	return func() { procSetConsoleOutputCP.Call(previous) }
}

func setTitle(title string) {
	ptr, err := syscall.UTF16PtrFromString(title)
	if err == nil {
		procSetConsoleTitle.Call(uintptr(unsafe.Pointer(ptr)))
	}
}

func stdinIsConsole() bool {
	var mode uint32
	r, _, _ := procGetConsoleMode.Call(uintptr(syscall.Stdin), uintptr(unsafe.Pointer(&mode)))
	return r != 0
}

// waitForKey waits for one key press in a console, or for any input or its end when input is redirected.
func waitForKey(in *bufio.Reader, console bool) {
	if !console {
		in.ReadByte()
		return
	}
	var mode uint32
	handle := uintptr(syscall.Stdin)
	procGetConsoleMode.Call(handle, uintptr(unsafe.Pointer(&mode)))
	procSetConsoleMode.Call(handle, uintptr(mode&^(enableLineInput|enableEchoInput)))
	defer procSetConsoleMode.Call(handle, uintptr(mode))
	one := make([]byte, 1)
	os.Stdin.Read(one)
}

func freeSpaceMB(dir string) (uint64, bool) {
	ptr, err := syscall.UTF16PtrFromString(dir)
	if err != nil {
		return 0, false
	}
	var free, total, totalFree uint64
	r, _, _ := procGetDiskFreeSpaceEx.Call(uintptr(unsafe.Pointer(ptr)), uintptr(unsafe.Pointer(&free)),
		uintptr(unsafe.Pointer(&total)), uintptr(unsafe.Pointer(&totalFree)))
	if r == 0 {
		return 0, false
	}
	return free / 1000000, true
}

func newJob() (syscall.Handle, error) {
	job, _, err := procCreateJobObject.Call(0, 0)
	if job == 0 {
		return 0, err
	}
	info := jobExtendedLimits{}
	info.Basic.LimitFlags = jobKillOnClose
	r, _, err := procSetInformationJob.Call(job, jobExtendedLimitInfo, uintptr(unsafe.Pointer(&info)), unsafe.Sizeof(info))
	if r == 0 {
		syscall.CloseHandle(syscall.Handle(job))
		return 0, err
	}
	return syscall.Handle(job), nil
}

func assignToJob(job syscall.Handle, pid int) error {
	process, err := syscall.OpenProcess(processJobAccess, false, uint32(pid))
	if err != nil {
		return err
	}
	defer syscall.CloseHandle(process)
	if r, _, err := procAssignProcessToJob.Call(uintptr(job), uintptr(process)); r == 0 {
		return err
	}
	return nil
}

// runLimited runs a program with arguments only, no input and no window, and stops it and
// everything it started when the time limit passes.
func runLimited(path string, args []string, dir string, limit time.Duration) ([]byte, error) {
	cmd := exec.Command(path, args...)
	cmd.Dir = dir
	var out bytes.Buffer
	cmd.Stdout = &out
	cmd.SysProcAttr = &syscall.SysProcAttr{CreationFlags: createNoWindow}

	job, jobErr := newJob()
	if jobErr == nil {
		defer syscall.CloseHandle(job)
	}
	if err := cmd.Start(); err != nil {
		return nil, err
	}
	if jobErr == nil {
		assignToJob(job, cmd.Process.Pid)
	}

	done := make(chan error, 1)
	go func() { done <- cmd.Wait() }()
	select {
	case err := <-done:
		return out.Bytes(), err
	case <-time.After(limit):
		if jobErr == nil {
			procTerminateJobObject.Call(uintptr(job), 1)
		}
		cmd.Process.Kill()
		<-done
		return nil, errors.New("the probe timed out")
	}
}
