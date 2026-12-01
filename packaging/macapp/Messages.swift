import Foundation

// Every dialog text of the app. Plain words, and every failure says what happened and what to do next.
// tests/test_macapp_bundle.py scans these strings for words participants must never see.

struct Dialog {
    let title: String
    let body: String
}

enum Messages {
    static let installHint = "install Python 3.9 or later from python.org or your company's software portal, then open eval-coach again."

    static func consent(version: String, downloadMB: Int, installedMB: Int, runtime: String, url: String,
                        freeMB: Int?, replacing: Bool) -> Dialog {
        var body = "eval-coach needs Python 3.9 or later, and no working copy was found.\n"
        if replacing { body += "A private copy from an earlier run is damaged, so it will be replaced.\n" }
        body += "\nIt can install a private copy of Python that only eval-coach uses:\n\n"
        body += "What: Python \(version), a build for this Mac from python-build-standalone\n"
        body += "Size: about \(downloadMB) MB to download, about \(installedMB) MB once installed\n"
        body += "Where: \(runtime)\n"
        body += "Download address: \(url)\n"
        if let free = freeMB { body += "Free space on this drive: \(free) MB\n" }
        body += "\nNo administrator rights are needed. Your PATH and your other programs are not changed."
        return Dialog(title: "Install a private copy of Python?", body: body)
    }

    static let declined = Dialog(
        title: "Nothing was installed",
        body: "Nothing was installed and nothing on this computer changed.\n\n"
            + "eval-coach cannot start without Python. What to do next, either:\n"
            + "- open eval-coach again and choose Install to add the private copy, or\n"
            + "- \(installHint)")

    static func network(code: Int) -> Dialog {
        Dialog(title: "Python could not be downloaded",
               body: "Python could not be downloaded (code \(code)). This computer is probably offline, or the company "
                + "network or a proxy is blocking the download. Nothing was installed.\n\nWhat to do next:\n"
                + "1. Check your internet connection, then open eval-coach again.\n"
                + "2. If it still fails, the network is blocking the download. \(installHint.prefix(1).uppercased() + installHint.dropFirst())")
    }

    static let timeout = Dialog(
        title: "The download took too long",
        body: "The Python download took too long and timed out. Nothing was installed.\n\nWhat to do next:\n"
            + "1. Open eval-coach again, ideally on a faster or more stable connection.\n"
            + "2. If it times out again, \(installHint)")

    static let diskWrite = Dialog(
        title: "The download could not be saved",
        body: "The Python download could not be saved. The drive is probably full. Nothing was installed.\n\n"
            + "What to do next: free up at least 150 MB on this drive, then open eval-coach again.")

    static func lowDisk(freeMB: Int) -> Dialog {
        Dialog(title: "Not enough free disk space",
               body: "Python needs about 150 MB in total and this drive has only \(freeMB) MB free. Nothing was installed.\n\n"
                + "What to do next: free up at least 150 MB on this drive, then open eval-coach again.")
    }

    static let badHash = Dialog(
        title: "The download failed its safety check",
        body: "The downloaded Python file failed its safety check. Its SHA-256 fingerprint does not match the value "
            + "built into eval-coach, so the file is damaged or was changed on the way. It has been deleted and "
            + "nothing was installed. This check cannot be turned off.\n\nWhat to do next:\n"
            + "1. Open eval-coach again to download a fresh copy.\n"
            + "2. If it fails again, the network is altering the download. \(installHint)")

    static let cannotVerify = Dialog(
        title: "The download could not be checked",
        body: "The downloaded Python file could not be checked, so it was deleted and nothing was installed. "
            + "Unchecked files are never used.\n\nWhat to do next:\n1. Open eval-coach again.\n"
            + "2. If it fails again, \(installHint)")

    static let extract = Dialog(
        title: "Python could not be unpacked",
        body: "The Python files could not be unpacked. The drive may be full, or security software may be blocking "
            + "the files. Nothing was installed.\n\nWhat to do next:\n"
            + "1. Free up at least 150 MB on this drive, then open eval-coach again.\n"
            + "2. If it fails again, \(installHint)")

    static let removed = Dialog(
        title: "A Python file was removed",
        body: "A Python file disappeared or would not run right after it was saved. Security software on this "
            + "computer most likely removed or blocked it. Python was not installed.\n\nWhat to do next:\n"
            + "1. Open eval-coach again.\n2. If it fails again, \(installHint)")

    static func replace(runtime: String) -> Dialog {
        Dialog(title: "The old copy of Python is in use",
               body: "The old private copy of Python could not be replaced because something is still using it. "
                + "It is in this folder:\n\(runtime)\n\nWhat to do next: quit every eval-coach window, then open eval-coach again.")
    }

    static func folder(runtime: String) -> Dialog {
        Dialog(title: "A folder could not be created",
               body: "This folder could not be created, so Python could not be installed:\n\(runtime)\n\n"
                + "What to do next: check that the drive is not full, then open eval-coach again. If it still fails, \(installHint)")
    }

    static let tools = Dialog(
        title: "This Mac is missing system tools",
        body: "This Mac is missing system tools eval-coach needs to unpack Python (tar). Nothing was installed.\n\n"
            + "What to do next: \(installHint)")

    static let temp = Dialog(
        title: "A temporary folder could not be created",
        body: "eval-coach could not create a temporary folder.\n\n"
            + "What to do next: free up some space on this drive, then open eval-coach again.")

    static func oldMacOS(version: String, minimum: Int) -> Dialog {
        Dialog(title: "This version of macOS is not supported",
               body: "This version of macOS (\(version)) is not supported. eval-coach needs macOS \(minimum) or later. "
                + "Nothing was downloaded.\n\nWhat to do next: update macOS in System Settings, then open eval-coach again.")
    }

    static func serverStopped(code: Int32) -> Dialog {
        Dialog(title: "eval-coach stopped because of a problem",
               body: "eval-coach stopped because of a problem (code \(code)).\n\n"
                + "What to do next: open eval-coach again. If it stops again, restart your Mac and try once more.")
    }

    static let serverSlow = Dialog(
        title: "eval-coach did not start",
        body: "eval-coach did not start in time, so it was stopped.\n\n"
            + "What to do next: open eval-coach again. If it fails again, restart your Mac and try once more.")

    static let serverUnreadable = Dialog(
        title: "eval-coach could not be started",
        body: "eval-coach could not be started from this app.\n\n"
            + "What to do next: download eval-coach again, replace this app with the new one, and open it.")

    static let alreadyInstalling = "Another eval-coach window is installing Python. Waiting for it to finish..."
}
