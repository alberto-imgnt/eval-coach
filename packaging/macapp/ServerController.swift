import Foundation

// Runs the eval-coach server in its own process group, learns its address from the one URL line it prints, and
// stops everything it started: SIGINT to the group (the server's own orderly shutdown ends the AI window tree),
// then SIGTERM, then SIGKILL. The app only reads that one line to get the address (AGENTS.md rule 3).

enum StopTimes {
    static var afterInterrupt: TimeInterval = 5
    static var afterTerminate: TimeInterval = 2
}

final class ServerController {
    private(set) var pid: pid_t = 0
    private(set) var url: URL?
    private var exitStatus: Int32 = 0
    private let stateLock = NSLock()
    private var exited = false
    private let runFolder: URL

    var onURL: ((URL) -> Void)?
    var onExit: ((Int32) -> Void)?

    init(runFolder: URL) {
        self.runFolder = runFolder
    }

    var isRunning: Bool {
        stateLock.lock()
        defer { stateLock.unlock() }
        return pid != 0 && !exited
    }

    var recordURL: URL { runFolder.appendingPathComponent("app.json") }

    static func freePort() -> Int? {
        let descriptor = socket(AF_INET, SOCK_STREAM, 0)
        guard descriptor >= 0 else { return nil }
        defer { close(descriptor) }
        var address = sockaddr_in()
        address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        address.sin_family = sa_family_t(AF_INET)
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        address.sin_port = 0
        let bound = withUnsafePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                bind(descriptor, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }
        guard bound == 0 else { return nil }
        var length = socklen_t(MemoryLayout<sockaddr_in>.size)
        let named = withUnsafeMutablePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { getsockname(descriptor, $0, &length) }
        }
        guard named == 0 else { return nil }
        return Int(UInt16(bigEndian: address.sin_port))
    }

    // Starts `python archive --no-browser --port N --python python` in a new process group (its group id is its pid).
    func start(python: String, archive: String, port: Int, logFile: URL) -> Bool {
        var outputPipe: [Int32] = [0, 0]
        guard pipe(&outputPipe) == 0 else { return false }

        var actions: posix_spawn_file_actions_t? = nil
        posix_spawn_file_actions_init(&actions)
        defer { posix_spawn_file_actions_destroy(&actions) }
        posix_spawn_file_actions_adddup2(&actions, outputPipe[1], STDOUT_FILENO)
        posix_spawn_file_actions_addclose(&actions, outputPipe[0])
        posix_spawn_file_actions_addclose(&actions, outputPipe[1])
        posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, logFile.path, O_WRONLY | O_CREAT | O_APPEND, 0o600)
        posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0)

        var attributes: posix_spawnattr_t? = nil
        posix_spawnattr_init(&attributes)
        defer { posix_spawnattr_destroy(&attributes) }
        // The app ignores SIGINT and SIGTERM itself; ignored signals are inherited, so the server gets the defaults back.
        var defaults = sigset_t()
        sigfillset(&defaults)
        posix_spawnattr_setsigdefault(&attributes, &defaults)
        var empty = sigset_t()
        sigemptyset(&empty)
        posix_spawnattr_setsigmask(&attributes, &empty)
        posix_spawnattr_setflags(&attributes, Int16(POSIX_SPAWN_SETPGROUP | POSIX_SPAWN_SETSIGDEF | POSIX_SPAWN_SETSIGMASK))
        posix_spawnattr_setpgroup(&attributes, 0)

        let arguments = [python, "-B", archive, "--no-browser", "--port", String(port), "--python", python]
        var cArguments: [UnsafeMutablePointer<CChar>?] = arguments.map { strdup($0) }
        cArguments.append(nil)
        defer { cArguments.forEach { free($0) } }

        var child: pid_t = 0
        let status = posix_spawn(&child, python, &actions, &attributes, cArguments, environ)
        close(outputPipe[1])
        guard status == 0 else {
            close(outputPipe[0])
            return false
        }
        pid = child

        let reader = FileHandle(fileDescriptor: outputPipe[0], closeOnDealloc: true)
        Thread.detachNewThread { [weak self] in self?.readAddress(from: reader) }
        Thread.detachNewThread { [weak self] in self?.waitForExit(child) }
        return true
    }

    // The server prints one URL line (http://127.0.0.1:PORT/?t=TOKEN). Keep draining output afterwards so a full
    // pipe never blocks the server.
    private func readAddress(from handle: FileHandle) {
        var buffer = Data()
        var found = false
        while true {
            let chunk = handle.availableData
            if chunk.isEmpty { break }
            if found { continue }
            buffer.append(chunk)
            guard let text = String(data: buffer, encoding: .utf8) else { continue }
            for line in text.components(separatedBy: "\n") where line.contains("?t=") {
                if let address = URL(string: line.trimmingCharacters(in: .whitespacesAndNewlines)),
                   address.scheme == "http", address.host == "127.0.0.1" {
                    found = true
                    stateLock.lock()
                    url = address
                    stateLock.unlock()
                    onURL?(address)
                    break
                }
            }
        }
    }

    private func waitForExit(_ child: pid_t) {
        var status: Int32 = 0
        while waitpid(child, &status, 0) < 0 && errno == EINTR {}
        let code: Int32
        if status & 0x7f == 0 {
            code = (status >> 8) & 0xff
        } else {
            code = 128 + (status & 0x7f)
        }
        stateLock.lock()
        exited = true
        exitStatus = code
        stateLock.unlock()
        onExit?(code)
    }

    // MARK: stopping

    private func groupExists() -> Bool {
        return pid != 0 && kill(-pid, 0) == 0
    }

    private func waitForGroupEnd(_ seconds: TimeInterval) -> Bool {
        let deadline = Date().addingTimeInterval(seconds)
        while Date() < deadline {
            if !groupExists() { return true }
            Thread.sleep(forTimeInterval: 0.1)
        }
        return !groupExists()
    }

    // The stop sequence. Safe to call when the server has already ended: it then only sweeps strays in the group.
    func stop() {
        guard pid != 0 else { return }
        if groupExists() {
            kill(-pid, SIGINT)
            if !waitForGroupEnd(StopTimes.afterInterrupt) {
                kill(-pid, SIGTERM)
                if !waitForGroupEnd(StopTimes.afterTerminate) {
                    kill(-pid, SIGKILL)
                    _ = waitForGroupEnd(2)
                }
            }
        }
        removeRecord()
    }

    // MARK: run record

    func startTime(of process: pid_t) -> String {
        let task = Process()
        task.executableURL = URL(fileURLWithPath: "/bin/ps")
        task.arguments = ["-o", "lstart=", "-p", String(process)]
        let output = Pipe()
        task.standardOutput = output
        task.standardError = FileHandle.nullDevice
        do {
            try task.run()
        } catch {
            return ""
        }
        let data = output.fileHandleForReading.readDataToEndOfFile()
        task.waitUntilExit()
        return (String(data: data, encoding: .utf8) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
    }

    func writeRecord(appPid: pid_t) {
        let record: [String: Any] = [
            "appPid": Int(appPid),
            "appStart": startTime(of: appPid),
            "serverPid": Int(pid),
            "serverGroup": Int(pid),
            "serverStart": startTime(of: pid),
        ]
        try? FileManager.default.createDirectory(at: runFolder, withIntermediateDirectories: true,
                                                 attributes: [.posixPermissions: 0o700])
        if let data = try? JSONSerialization.data(withJSONObject: record, options: [.sortedKeys]) {
            try? data.write(to: recordURL, options: .atomic)
            chmod(recordURL.path, 0o600)
        }
    }

    func removeRecord() {
        try? FileManager.default.removeItem(at: recordURL)
    }
}
