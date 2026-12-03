import AppKit

// The native part of the app: dialogs, the progress window, the Dock menu and Quit.

final class AppUI: InstallerUI {
    private var panel: NSPanel?
    private var label: NSTextField?
    private var bar: NSProgressIndicator?
    private var cancelled = false
    private let lock = NSLock()

    private func onMain<T>(_ work: () -> T) -> T {
        if Thread.isMainThread { return work() }
        return DispatchQueue.main.sync(execute: work)
    }

    func askConsent(_ dialog: Dialog) -> Bool {
        return onMain {
            NSApp.activate(ignoringOtherApps: true)
            let alert = NSAlert()
            alert.messageText = dialog.title
            alert.informativeText = dialog.body
            alert.addButton(withTitle: "Install")
            alert.addButton(withTitle: "Not now")
            return alert.runModal() == .alertFirstButtonReturn
        }
    }

    func showFailure(_ dialog: Dialog) {
        onMain {
            NSApp.activate(ignoringOtherApps: true)
            let alert = NSAlert()
            alert.alertStyle = .warning
            alert.messageText = dialog.title
            alert.informativeText = dialog.body
            alert.addButton(withTitle: "OK")
            alert.runModal()
        }
    }

    func note(_ text: String) {
        showProgress(text, fraction: nil)
    }

    func showProgress(_ text: String, fraction: Double?) {
        onMain {
            if panel == nil { buildPanel() }
            label?.stringValue = text
            if let fraction = fraction {
                bar?.isIndeterminate = false
                bar?.doubleValue = fraction * 100
            } else {
                bar?.isIndeterminate = true
                bar?.startAnimation(nil)
            }
            panel?.makeKeyAndOrderFront(nil)
        }
    }

    func hideProgress() {
        onMain {
            panel?.orderOut(nil)
            panel = nil
        }
    }

    func cancelRequested() -> Bool {
        lock.lock()
        defer { lock.unlock() }
        return cancelled
    }

    @objc private func cancelPressed() {
        lock.lock()
        cancelled = true
        lock.unlock()
        label?.stringValue = "Cancelling..."
    }

    private func buildPanel() {
        let panel = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 420, height: 120),
                            styleMask: [.titled], backing: .buffered, defer: false)
        panel.title = "Eval Coach"
        panel.center()
        let label = NSTextField(labelWithString: "")
        label.frame = NSRect(x: 20, y: 80, width: 380, height: 20)
        let bar = NSProgressIndicator(frame: NSRect(x: 20, y: 52, width: 380, height: 16))
        bar.minValue = 0
        bar.maxValue = 100
        let cancel = NSButton(title: "Cancel", target: self, action: #selector(cancelPressed))
        cancel.frame = NSRect(x: 320, y: 12, width: 80, height: 28)
        panel.contentView?.addSubview(label)
        panel.contentView?.addSubview(bar)
        panel.contentView?.addSubview(cancel)
        self.panel = panel
        self.label = label
        self.bar = bar
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    private let ui = AppUI()
    private let environment = ProcessInfo.processInfo.environment
    private var server: ServerController?
    private var serverURL: URL?
    private var quitting = false
    private var signalSources: [DispatchSourceSignal] = []

    private var home: URL {
        let base = environment["HOME"] ?? NSHomeDirectory()
        return URL(fileURLWithPath: base).appendingPathComponent(".eval-coach")
    }

    private var runFolder: URL { home.appendingPathComponent("run") }

    // What the server prints to standard error goes to logs/launcher.log in the storage folder, appended, so a
    // failure at start-up survives a double-click launch. Past about 256 KB the older half is dropped. Every step
    // ignores failure: the log never stops the launch.
    private func launcherLogFile() -> URL {
        let folder = home.appendingPathComponent("logs")
        let file = folder.appendingPathComponent("launcher.log")
        let limit = 256 * 1024
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true,
                                                 attributes: [.posixPermissions: 0o700])
        if let data = try? Data(contentsOf: file), data.count > limit {
            try? data.suffix(limit / 2).write(to: file)
        }
        return file
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        if anotherInstanceIsRunning() {
            NSApp.terminate(nil)
            return
        }
        buildMenu()
        watchSignals()
        DispatchQueue.global().async { self.start() }
    }

    // Quit stops everything first; the window of the process stays until the stop sequence is done.
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let server = server, !quitting else { return .terminateNow }
        quitting = true
        // If the stop sequence somehow hangs, the app still ends.
        DispatchQueue.global().asyncAfter(deadline: .now() + 20) { exit(0) }
        DispatchQueue.global().async {
            server.stop()
            DispatchQueue.main.async { NSApp.reply(toApplicationShouldTerminate: true) }
        }
        return .terminateLater
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        openInBrowser()
        return false
    }

    func applicationDockMenu(_ sender: NSApplication) -> NSMenu? {
        let menu = NSMenu()
        menu.addItem(NSMenuItem(title: "Open Eval Coach in browser", action: #selector(openFromMenu), keyEquivalent: ""))
        return menu
    }

    // MARK: menu and signals

    private func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(NSMenuItem(title: "Open Eval Coach in browser", action: #selector(openFromMenu), keyEquivalent: "o"))
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(NSMenuItem(title: "Quit Eval Coach", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"))
        appItem.submenu = appMenu
        NSApp.mainMenu = main
    }

    // Quitting by a signal (SIGTERM from a test or the system) takes the same road as Command-Q.
    private func watchSignals() {
        for number in [SIGTERM, SIGINT] {
            signal(number, SIG_IGN)
            let source = DispatchSource.makeSignalSource(signal: number, queue: .main)
            source.setEventHandler { [weak self] in self?.quitFromSignal() }
            source.resume()
            signalSources.append(source)
        }
    }

    // A signal does not wait for AppKit's terminate handshake: stop everything, then leave.
    private func quitFromSignal() {
        guard !quitting else { return }
        quitting = true
        let controller = server
        DispatchQueue.global().async {
            controller?.stop()
            exit(0)
        }
    }

    @objc private func openFromMenu() {
        openInBrowser()
    }

    private func openInBrowser() {
        guard let url = serverURL else { return }
        if environment["EVAL_COACH_TEST_NO_BROWSER"] == "1" { return }
        NSWorkspace.shared.open(url)
    }

    private func anotherInstanceIsRunning() -> Bool {
        guard let identifier = Bundle.main.bundleIdentifier else { return false }
        let others = NSRunningApplication.runningApplications(withBundleIdentifier: identifier)
            .filter { $0.processIdentifier != getpid() }
        if let first = others.first {
            first.activate(options: [])
            return true
        }
        return false
    }

    // MARK: start

    private func fail(_ dialog: Dialog, quit: Bool = true) {
        ui.showFailure(dialog)
        if quit { DispatchQueue.main.async { NSApp.terminate(nil) } }
    }

    private func start() {
        let version = ProcessInfo.processInfo.operatingSystemVersion
        let versionText = "\(version.majorVersion).\(version.minorVersion)"
        guard PythonSupport.macOSAtLeast(versionText, PythonSupport.minimumMacOS) else {
            fail(Messages.oldMacOS(version: versionText, minimum: PythonSupport.minimumMacOS))
            return
        }
        guard let archive = Bundle.main.url(forResource: "eval-coach", withExtension: "pyz")?.path else {
            fail(Messages.serverUnreadable)
            return
        }
        let work = FileManager.default.temporaryDirectory.appendingPathComponent("ec-setup-\(UUID().uuidString)")
        do {
            try FileManager.default.createDirectory(at: work, withIntermediateDirectories: true)
        } catch {
            fail(Messages.temp)
            return
        }
        defer { try? FileManager.default.removeItem(at: work) }

        guard let python = findOrInstallPython(work: work) else { return }
        launchServer(python: python, archive: archive)
    }

    private func findOrInstallPython(work: URL) -> String? {
        if let forced = environment["EVAL_COACH_TEST_PYTHON"], !forced.isEmpty {
            // The hook names the program to run, so a stand-in wrapper stays in charge of the server it starts.
            if PythonSupport.probe(forced, workFolder: work) != nil { return forced }
            fail(Messages.removed)
            return nil
        }
        let pathOnly = environment["EVAL_COACH_PATH_ONLY"] == "1"
        if let found = PythonSupport.findPython(path: environment["PATH"] ?? "", pathOnly: pathOnly, workFolder: work) {
            return found
        }
        let machine = machineName()
        let translated = sysctlString("sysctl.proc_translated")
        let installer = PythonInstaller(home: home, pin: PythonSupport.pickPin(machine: machine, translated: translated),
                                        downloadOverride: environment["EVAL_COACH_PYTHON_URL"].flatMap { URL(string: $0) },
                                        ui: ui)
        let broken = FileManager.default.fileExists(atPath: installer.privatePython)
            && PythonSupport.probe(installer.privatePython, workFolder: work) == nil
        if !broken, PythonSupport.probe(installer.privatePython, workFolder: work) != nil {
            return installer.privatePython
        }
        switch installer.run(broken: broken, workFolder: work) {
        case .installed(let path):
            return path
        case .declined, .cancelled, .failed:
            DispatchQueue.main.async { NSApp.terminate(nil) }
            return nil
        }
    }

    private func machineName() -> String {
        var info = utsname()
        uname(&info)
        return withUnsafePointer(to: &info.machine) {
            $0.withMemoryRebound(to: CChar.self, capacity: Int(_SYS_NAMELEN)) { String(cString: $0) }
        }
    }

    private func sysctlString(_ name: String) -> String {
        var value: Int32 = 0
        var size = MemoryLayout<Int32>.size
        guard sysctlbyname(name, &value, &size, nil, 0) == 0 else { return "" }
        return String(value)
    }

    private func launchServer(python: String, archive: String) {
        guard let port = ServerController.freePort() else {
            fail(Messages.serverUnreadable)
            return
        }
        try? FileManager.default.createDirectory(at: runFolder, withIntermediateDirectories: true,
                                                 attributes: [.posixPermissions: 0o700])
        // Stop a server left behind by an earlier app that was force-quit, before starting a new one.
        runGuard(["sweep"], wait: true)

        let controller = ServerController(runFolder: runFolder)
        let started = DispatchSemaphore(value: 0)
        controller.onURL = { [weak self] url in
            self?.serverURL = url
            if let path = self?.environment["EVAL_COACH_TEST_URL_FILE"] {
                try? url.absoluteString.write(toFile: path, atomically: true, encoding: .utf8)
            }
            started.signal()
            DispatchQueue.main.async { self?.openInBrowser() }
        }
        controller.onExit = { [weak self] code in
            started.signal()
            DispatchQueue.main.async { self?.serverEnded(code) }
        }
        guard controller.start(python: python, archive: archive, port: port, logFile: launcherLogFile()) else {
            fail(Messages.serverUnreadable)
            return
        }
        server = controller
        controller.writeRecord(appPid: getpid())
        runGuard(["watch", String(getpid())], wait: false)

        if started.wait(timeout: .now() + 60) == .timedOut {
            controller.stop()
            fail(Messages.serverSlow)
        }
    }

    private func serverEnded(_ code: Int32) {
        guard !quitting else { return }
        // The sweep catches strays in the server's group; the app then leaves the Dock.
        DispatchQueue.global().async {
            self.server?.stop()
            DispatchQueue.main.async {
                self.server = nil
                if code != 0 {
                    self.ui.showFailure(Messages.serverStopped(code: code))
                }
                NSApp.terminate(nil)
            }
        }
    }

    // The guard lives in the bundle's Resources and outlives the app, which is what covers a force-quit.
    private func runGuard(_ arguments: [String], wait: Bool) {
        guard let script = Bundle.main.url(forResource: "guard", withExtension: "sh")?.path else { return }
        var pidOut: pid_t = 0
        var actions: posix_spawn_file_actions_t? = nil
        posix_spawn_file_actions_init(&actions)
        defer { posix_spawn_file_actions_destroy(&actions) }
        posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0)
        posix_spawn_file_actions_addopen(&actions, STDOUT_FILENO, "/dev/null", O_WRONLY, 0)
        posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0)
        var attributes: posix_spawnattr_t? = nil
        posix_spawnattr_init(&attributes)
        defer { posix_spawnattr_destroy(&attributes) }
        posix_spawnattr_setflags(&attributes, 0x0400)  // POSIX_SPAWN_SETSID: a session of its own, so the guard outlives the app
        var cArguments: [UnsafeMutablePointer<CChar>?] = (["/bin/sh", script] + arguments).map { strdup($0) }
        cArguments.append(nil)
        defer { cArguments.forEach { free($0) } }
        guard posix_spawn(&pidOut, "/bin/sh", &actions, &attributes, cArguments, environ) == 0 else { return }
        if wait {
            var status: Int32 = 0
            while waitpid(pidOut, &status, 0) < 0 && errno == EINTR {}
        }
    }
}
