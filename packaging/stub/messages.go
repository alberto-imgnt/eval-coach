package main

// Every word the participant reads from the launcher. The file is called "eval-coach" and
// never by an extension; tests/test_participant_vocabulary.py scans these strings.

const portal = "Company Portal or Software Center"

const (
	msgLooking  = "Looking for Python 3.9 or later...\n"
	msgStarting = "\nStarting eval-coach. Keep this window open while you use it.\n\n"
	msgHold     = "\nPress any key to close this window.\n"

	msgBuiltWrong = `
This copy of eval-coach was not built correctly, so it cannot start. Nothing
was installed.

What to do next: get a fresh copy of eval-coach and start it again.
`

	msgBroken = "A private copy from an earlier run is damaged, so it will be replaced.\n"

	msgNeedsPython = "\neval-coach needs Python 3.9 or later, and no working copy was found.\n"

	msgOffer = `
It can install a private copy of Python that only eval-coach uses:

  What:  Python %s, the embeddable package from python.org
  Size:  about 11 MB to download, about 22 MB once installed
  Where:
           %s
  Download address:
           %s
`

	msgFreeSpace = "  Free space on this drive: %d MB\n"

	msgNoAdmin = `
No administrator rights are needed. PATH, the registry and your other
programs are not changed.

`

	msgAsk      = "Install it now? Type Y or N, then press Enter: "
	msgAskAgain = "Please type Y for yes or N for no.\n"

	msgDownloading = "\nDownloading Python %s...\n"
	msgChecking    = "Checking the download against its pinned SHA-256 fingerprint...\n"
	msgUnpacking   = "Unpacking...\n"
	msgInstalled   = "Python %s is installed.\n"

	msgStopped = `
eval-coach stopped because of a problem (code %d).
The lines above this message say what went wrong.

What to do next: close this window and start eval-coach again.
`

	msgDeclined = `
Nothing was installed and nothing on this computer changed.

eval-coach cannot start without Python. What to do next, either:
  - start eval-coach again and answer Y to install the private copy, or
  - install Python 3.9 or later from your company's software portal
    (` + portal + `), then start eval-coach again.
`

	msgNetwork = `
Python could not be downloaded.
This computer is probably offline, or the company network or a proxy is
blocking python.org. Nothing was installed.

What to do next:
  1. Check your internet connection, then start eval-coach again.
  2. If it still fails, the network is blocking the download. Install
     Python 3.9 or later from your company's software portal
     (` + portal + `), then start eval-coach again.
`

	msgTimeout = `
The Python download took too long and timed out. Nothing was installed.

What to do next:
  1. Start eval-coach again, ideally on a faster or more stable connection.
  2. If it times out again, install Python 3.9 or later from your
     company's software portal (` + portal + `), then
     start eval-coach again.
`

	msgHash = `
The downloaded Python file failed its safety check.
Its SHA-256 fingerprint does not match the value built into eval-coach, so
the file is damaged or was changed on the way. It has been deleted and
nothing was installed. This check cannot be turned off.

What to do next:
  1. Start eval-coach again to download a fresh copy.
  2. If it fails again, the network is altering the download. Install
     Python 3.9 or later from your company's software portal
     (` + portal + `), then start eval-coach again.
`

	msgCannotVerify = `
The downloaded Python file could not be checked, so it was deleted and
nothing was installed. Unchecked files are never used.

What to do next:
  1. Start eval-coach again.
  2. If it fails again, install Python 3.9 or later from your company's
     software portal (` + portal + `), then start
     eval-coach again.
`

	msgExtract = `
The Python files could not be unpacked. The drive may be full, or
security software may be blocking the files. Nothing was installed.

What to do next:
  1. Free up at least 50 MB on this drive, then start eval-coach again.
  2. If it fails again, install Python 3.9 or later from your company's
     software portal (` + portal + `), then start
     eval-coach again.
`

	msgRemoved = `
A Python file disappeared or would not run right after it was saved.
Antivirus or other security software on this computer most likely removed
or blocked it. Python was not installed.

What to do next:
  1. Start eval-coach again.
  2. If it fails again, install Python 3.9 or later from your company's
     software portal (` + portal + `), then start
     eval-coach again.
`

	msgReplace = `
The old private copy of Python could not be replaced because something is
still using it. It is in this folder:
           %s

What to do next: close every eval-coach window, then start eval-coach again.
`

	msgDiskWrite = `
The Python download could not be saved. The drive is probably full.
Nothing was installed.

What to do next: free up at least 50 MB on this drive, then start
eval-coach again.
`

	msgDisk = `Not enough free disk space. Python needs about 34 MB in total and this
drive has only %d MB free. Nothing was installed.

What to do next: free up at least 50 MB on this drive, then start
eval-coach again.
`

	msgFolder = `
This folder could not be created, so Python could not be installed:
           %s

What to do next: check that the drive is not full, then start eval-coach
again. If it still fails, install Python 3.9 or later from your company's
software portal (` + portal + `), then start
eval-coach again.
`

	msgTemp = `
eval-coach could not create a temporary folder here:
           %s

What to do next: free up some space on this drive, then start eval-coach
again.
`
)
