import Foundation

// The pure parts of finding Python: no AppKit, so the tests can compile this file with swiftc alone.
// The rules are the ones in launcher.sh and the mac-launcher spec.

struct Pin {
    let url: String
    let sha256: String
    let bytes: Int
}

enum PythonSupport {
    static let minimumMacOS = 13
    static let probeTimeout: TimeInterval = 10

    // The pin for the chip the Python will run on. Under Rosetta the Mac itself is Apple Silicon.
    static func pickPin(machine: String, translated: String) -> Pin {
        if machine == "arm64" || translated == "1" {
            return Pin(url: Pins.arm64URL, sha256: Pins.arm64SHA256, bytes: Int(Pins.arm64Bytes) ?? 0)
        }
        return Pin(url: Pins.x64URL, sha256: Pins.x64SHA256, bytes: Int(Pins.x64Bytes) ?? 0)
    }

    // True when the version text (for example 14.5) is the minimum or later. Unreadable text counts as supported.
    static func macOSAtLeast(_ version: String, _ minimum: Int) -> Bool {
        let major = version.split(separator: ".").first.map(String.init) ?? ""
        guard let number = Int(major) else { return true }
        return number >= minimum
    }

    // The interpreter path a probe reported, or nil. The output must be the per-run token on one line and an
    // absolute path on the next.
    static func parseProbeOutput(_ output: String, token: String) -> String? {
        let lines = output.components(separatedBy: "\n")
        guard lines.count >= 2, lines[0] == token else { return nil }
        let path = lines[1]
        return path.hasPrefix("/") ? path : nil
    }

    static func probeSource(token: String) -> String {
        return "import sys; sys.version_info >= (3, 9) or sys.exit(1); print('\(token)'); print(sys.executable)"
    }

    // True when the two paths are the same file (a link to it counts too).
    static func sameFile(_ a: String, _ b: String) -> Bool {
        var first = stat()
        var second = stat()
        guard stat(a, &first) == 0, stat(b, &second) == 0 else { return false }
        return first.st_dev == second.st_dev && first.st_ino == second.st_ino
    }

    // Apple's /usr/bin/python3 opens an installer when the Command Line Tools are missing, so it is never run then.
    static func isUnsafeAppleStub(_ path: String, commandLineToolsPresent: () -> Bool) -> Bool {
        guard FileManager.default.fileExists(atPath: "/usr/bin/python3"), sameFile(path, "/usr/bin/python3") else {
            return false
        }
        return !commandLineToolsPresent()
    }

    static func commandLineToolsPresent() -> Bool {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/xcode-select")
        process.arguments = ["-p"]
        process.standardOutput = FileHandle.nullDevice
        process.standardError = FileHandle.nullDevice
        do {
            try process.run()
        } catch {
            return false
        }
        process.waitUntilExit()
        return process.terminationStatus == 0
    }

    // Runs the candidate with arguments only, stdin from /dev/null, in an empty folder, with a hard timeout.
    // Returns the path the Python reports for itself (a shim can pick another Python in another folder).
    static func probe(_ candidate: String, workFolder: URL, timeout: TimeInterval = probeTimeout) -> String? {
        let manager = FileManager.default
        guard manager.isExecutableFile(atPath: candidate) else { return nil }
        if isUnsafeAppleStub(candidate, commandLineToolsPresent: commandLineToolsPresent) { return nil }
        let token = "EC\(UInt32.random(in: 0...UInt32.max))\(UInt32.random(in: 0...UInt32.max))"
        let output = workFolder.appendingPathComponent("\(token).out")
        manager.createFile(atPath: output.path, contents: nil)
        guard let sink = try? FileHandle(forWritingTo: output) else { return nil }
        defer {
            try? sink.close()
            try? manager.removeItem(at: output)
        }
        let process = Process()
        process.executableURL = URL(fileURLWithPath: candidate)
        process.arguments = ["-c", probeSource(token: token)]
        process.currentDirectoryURL = workFolder
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = sink
        process.standardError = FileHandle.nullDevice
        do {
            try process.run()
        } catch {
            return nil
        }
        let deadline = Date().addingTimeInterval(timeout)
        while process.isRunning {
            if Date() > deadline {
                kill(process.processIdentifier, SIGKILL)
                process.waitUntilExit()
                return nil
            }
            Thread.sleep(forTimeInterval: 0.05)
        }
        guard process.terminationStatus == 0,
              let data = try? Data(contentsOf: output),
              let text = String(data: data, encoding: .utf8),
              let reported = parseProbeOutput(text, token: token),
              manager.isExecutableFile(atPath: reported) else { return nil }
        return reported
    }

    // Every program named python3 or python on the PATH, in order, then the usual install folders.
    static func candidates(path: String, pathOnly: Bool) -> [String] {
        var found: [String] = []
        for name in ["python3", "python"] {
            for folder in path.split(separator: ":") {
                let candidate = "\(folder)/\(name)"
                if FileManager.default.isExecutableFile(atPath: candidate) { found.append(candidate) }
            }
        }
        if !pathOnly {
            found += ["/Library/Frameworks/Python.framework/Versions/Current/bin/python3",
                      "/opt/homebrew/bin/python3",
                      "/usr/local/bin/python3"]
        }
        return found
    }

    static func findPython(path: String, pathOnly: Bool, workFolder: URL) -> String? {
        for candidate in candidates(path: path, pathOnly: pathOnly) {
            if let reported = probe(candidate, workFolder: workFolder) { return reported }
        }
        return nil
    }
}
