import CryptoKit
import Foundation

// The private Python install: consent first, then download, SHA-256 check, unpack, trial run, install lock and the
// move into place. The same rules as launcher.sh (mac-launcher spec). The window parts stay behind InstallerUI so
// the tests can run this file with swiftc and a plain stand-in.

protocol InstallerUI: AnyObject {
    // True when the participant chose to install.
    func askConsent(_ dialog: Dialog) -> Bool
    func showProgress(_ text: String, fraction: Double?)
    func cancelRequested() -> Bool
    func hideProgress()
    func showFailure(_ dialog: Dialog)
    func note(_ text: String)
}

enum InstallResult: Equatable {
    case installed(String)
    case declined
    case cancelled
    case failed
}

final class PythonInstaller {
    let home: URL
    let pin: Pin
    let ui: InstallerUI
    let downloadOverride: URL?
    private let runtime: URL
    private let lock: URL
    private var holdsLock = false

    init(home: URL, pin: Pin, downloadOverride: URL?, ui: InstallerUI) {
        self.home = home
        self.pin = pin
        self.ui = ui
        self.downloadOverride = downloadOverride
        self.runtime = home.appendingPathComponent("runtime")
        self.lock = home.appendingPathComponent("runtime/install.lock")
    }

    var privatePython: String { runtime.appendingPathComponent("python/bin/python3").path }

    static func freeSpaceMB(at folder: URL) -> Int? {
        var url = folder
        while !FileManager.default.fileExists(atPath: url.path), url.path != "/" {
            url = url.deletingLastPathComponent()
        }
        guard let values = try? url.resourceValues(forKeys: [.volumeAvailableCapacityKey]),
              let free = values.volumeAvailableCapacity else { return nil }
        return free / 1_048_576
    }

    static func sha256Hex(of file: URL) -> String? {
        guard let handle = try? FileHandle(forReadingFrom: file) else { return nil }
        defer { try? handle.close() }
        var hasher = SHA256()
        while true {
            let chunk: Data?
            do {
                chunk = try handle.read(upToCount: 1 << 20)
            } catch {
                return nil
            }
            guard let data = chunk, !data.isEmpty else { break }
            hasher.update(data: data)
        }
        return hasher.finalize().map { String(format: "%02x", $0) }.joined()
    }

    // Runs the whole install. `broken` says a private copy from an earlier run is damaged.
    func run(broken: Bool, workFolder: URL) -> InstallResult {
        let manager = FileManager.default
        let free = PythonInstaller.freeSpaceMB(at: home)
        let consent = Messages.consent(version: Pins.pythonVersion, downloadMB: pin.bytes / 1_000_000, installedMB: 70,
                                       runtime: runtime.path, url: downloadOverride?.absoluteString ?? pin.url,
                                       freeMB: free, replacing: broken)
        if let free = free, free < 150 {
            ui.showFailure(Messages.lowDisk(freeMB: free))
            return .failed
        }
        guard ui.askConsent(consent) else {
            ui.showFailure(Messages.declined)
            return .declined
        }

        try? manager.createDirectory(at: runtime, withIntermediateDirectories: true)
        guard manager.fileExists(atPath: runtime.path) else {
            ui.showFailure(Messages.folder(runtime: runtime.path))
            return .failed
        }

        acquireLock()
        defer { releaseLock() }
        // Another window may have finished the install while this one waited.
        if manager.isExecutableFile(atPath: privatePython),
           PythonSupport.probe(privatePython, workFolder: workFolder) != nil {
            return .installed(privatePython)
        }

        let archive = runtime.appendingPathComponent("python-\(Pins.pythonVersion).tar.gz")
        try? manager.removeItem(at: archive)
        defer { try? manager.removeItem(at: archive) }

        ui.showProgress("Downloading Python \(Pins.pythonVersion)...", fraction: 0)
        defer { ui.hideProgress() }
        let source = downloadOverride ?? URL(string: pin.url)
        guard let from = source else {
            ui.showFailure(Messages.network(code: -1))
            return .failed
        }
        switch download(from, to: archive) {
        case .success: break
        case .cancelled: return .cancelled
        case .failure(let dialog):
            ui.showFailure(dialog)
            return .failed
        }
        guard manager.fileExists(atPath: archive.path) else {
            ui.showFailure(Messages.removed)
            return .failed
        }

        ui.showProgress("Checking the download against its pinned SHA-256 fingerprint...", fraction: nil)
        guard let actual = PythonInstaller.sha256Hex(of: archive) else {
            try? manager.removeItem(at: archive)
            ui.showFailure(Messages.cannotVerify)
            return .failed
        }
        if actual != pin.sha256 {
            try? manager.removeItem(at: archive)
            ui.showFailure(Messages.badHash)
            return .failed
        }

        ui.showProgress("Unpacking...", fraction: nil)
        let staging = runtime.appendingPathComponent("python.new")
        try? manager.removeItem(at: staging)
        try? manager.createDirectory(at: staging, withIntermediateDirectories: true)
        defer { try? manager.removeItem(at: staging) }
        guard FileManager.default.isExecutableFile(atPath: "/usr/bin/tar") else {
            ui.showFailure(Messages.tools)
            return .failed
        }
        if !untar(archive, into: staging) {
            ui.showFailure(Messages.extract)
            return .failed
        }
        let stagedPython = staging.appendingPathComponent("python/bin/python3").path
        guard manager.isExecutableFile(atPath: stagedPython),
              PythonSupport.probe(stagedPython, workFolder: workFolder) != nil else {
            ui.showFailure(Messages.removed)
            return .failed
        }

        let target = runtime.appendingPathComponent("python")
        if manager.fileExists(atPath: target.path) {
            try? manager.removeItem(at: target)
            if manager.fileExists(atPath: target.path) {
                ui.showFailure(Messages.replace(runtime: runtime.path))
                return .failed
            }
        }
        do {
            try manager.moveItem(at: staging.appendingPathComponent("python"), to: target)
        } catch {
            ui.showFailure(Messages.removed)
            return .failed
        }
        guard manager.isExecutableFile(atPath: privatePython) else {
            ui.showFailure(Messages.removed)
            return .failed
        }
        return .installed(privatePython)
    }

    // MARK: lock

    // Only one app installs at a time. mkdir is atomic; the lock names its holder, so a lock left by an app that
    // has gone (or one older than any install can take) is replaced.
    private func acquireLock() {
        let manager = FileManager.default
        var waited = false
        var emptyChecks = 0
        while true {
            do {
                try manager.createDirectory(at: lock, withIntermediateDirectories: false)
                break
            } catch {
                var holder: pid_t = 0
                if let text = try? String(contentsOf: lock.appendingPathComponent("pid"), encoding: .utf8),
                   let number = Int32(text.trimmingCharacters(in: .whitespacesAndNewlines)) {
                    holder = number
                }
                emptyChecks = holder == 0 ? emptyChecks + 1 : 0
                let attributes = try? manager.attributesOfItem(atPath: lock.path)
                let age = Date().timeIntervalSince(attributes?[.modificationDate] as? Date ?? Date())
                let holderGone = holder != 0 && kill(holder, 0) != 0 && errno == ESRCH
                if holderGone || emptyChecks >= 10 || age > 3600 {
                    try? manager.removeItem(at: lock)
                    emptyChecks = 0
                    continue
                }
                if !waited {
                    ui.note(Messages.alreadyInstalling)
                    waited = true
                }
                Thread.sleep(forTimeInterval: 1)
            }
        }
        holdsLock = true
        try? "\(getpid())\n".write(to: lock.appendingPathComponent("pid"), atomically: true, encoding: .utf8)
    }

    private func releaseLock() {
        if holdsLock {
            try? FileManager.default.removeItem(at: lock)
            holdsLock = false
        }
    }

    // MARK: download and unpack

    private enum DownloadResult {
        case success
        case cancelled
        case failure(Dialog)
    }

    private func download(_ url: URL, to destination: URL) -> DownloadResult {
        let delegate = DownloadDelegate(ui: ui, destination: destination)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest = 30
        configuration.timeoutIntervalForResource = 900
        let session = URLSession(configuration: configuration, delegate: delegate, delegateQueue: nil)
        session.downloadTask(with: url).resume()
        delegate.finished.wait()
        session.finishTasksAndInvalidate()
        if delegate.wasCancelled { return .cancelled }
        guard let error = delegate.error else { return .success }
        let code = (error as NSError).code
        if (error as NSError).domain == NSURLErrorDomain {
            return .failure(code == NSURLErrorTimedOut ? Messages.timeout : Messages.network(code: code))
        }
        if (error as NSError).domain == NSCocoaErrorDomain, code == NSFileWriteOutOfSpaceError {
            return .failure(Messages.diskWrite)
        }
        if let status = delegate.httpStatus, status >= 400 { return .failure(Messages.network(code: status)) }
        return .failure(Messages.network(code: code))
    }

    private func untar(_ archive: URL, into folder: URL) -> Bool {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/tar")
        process.arguments = ["-xzf", archive.path, "-C", folder.path]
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
}

private final class DownloadDelegate: NSObject, URLSessionDownloadDelegate {
    let ui: InstallerUI
    let destination: URL
    let finished = DispatchSemaphore(value: 0)
    var error: Error?
    var httpStatus: Int?
    var wasCancelled = false

    init(ui: InstallerUI, destination: URL) {
        self.ui = ui
        self.destination = destination
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didWriteData bytesWritten: Int64,
                    totalBytesWritten: Int64, totalBytesExpectedToWrite: Int64) {
        if ui.cancelRequested() {
            wasCancelled = true
            downloadTask.cancel()
            return
        }
        let fraction = totalBytesExpectedToWrite > 0 ? Double(totalBytesWritten) / Double(totalBytesExpectedToWrite) : nil
        ui.showProgress("Downloading Python \(Pins.pythonVersion)...", fraction: fraction)
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo location: URL) {
        if let response = downloadTask.response as? HTTPURLResponse {
            httpStatus = response.statusCode
            if response.statusCode >= 400 {
                error = NSError(domain: NSURLErrorDomain, code: response.statusCode)
                return
            }
        }
        do {
            try? FileManager.default.removeItem(at: destination)
            try FileManager.default.moveItem(at: location, to: destination)
        } catch {
            self.error = error
        }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        if let error = error, !wasCancelled { self.error = error }
        finished.signal()
    }
}
