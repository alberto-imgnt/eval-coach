import Foundation

// Test program for the pure parts of the app and the Python installer. tests/test_macapp_python.py compiles it with
// swiftc together with Pins.swift, Messages.swift, PythonSupport.swift and Installer.swift, and runs one scenario:
//   <program> pure <folder>
//   <program> decline|badhash|install|two <folder> <archive> <sha256>

final class FakeUI: InstallerUI {
    var consent = true
    var consents = 0
    var downloads = 0
    var failures: [String] = []
    private let lock = NSLock()

    func askConsent(_ dialog: Dialog) -> Bool {
        lock.lock(); consents += 1; lock.unlock()
        return consent
    }
    func showProgress(_ text: String, fraction: Double?) {
        if text.hasPrefix("Downloading") && fraction == 0 { lock.lock(); downloads += 1; lock.unlock() }
    }
    func cancelRequested() -> Bool { false }
    func hideProgress() {}
    func showFailure(_ dialog: Dialog) { lock.lock(); failures.append(dialog.title); lock.unlock() }
    func note(_ text: String) {}
}

var problems = 0

func check(_ condition: Bool, _ message: String) {
    if !condition {
        print("FAIL: \(message)")
        problems += 1
    }
}

let arguments = CommandLine.arguments
let scenario = arguments.count > 1 ? arguments[1] : ""
let folder = URL(fileURLWithPath: arguments.count > 2 ? arguments[2] : NSTemporaryDirectory())

func fakePython(_ name: String, body: String) -> String {
    let path = folder.appendingPathComponent(name)
    try? body.write(to: path, atomically: true, encoding: .utf8)
    chmod(path.path, 0o755)
    return path.path
}

switch scenario {
case "pure":
    check(PythonSupport.pickPin(machine: "arm64", translated: "").url == Pins.arm64URL, "arm64 pin")
    check(PythonSupport.pickPin(machine: "x86_64", translated: "").url == Pins.x64URL, "intel pin")
    check(PythonSupport.pickPin(machine: "x86_64", translated: "1").url == Pins.arm64URL, "Rosetta takes the Apple Silicon pin")
    check(PythonSupport.macOSAtLeast("14.5", 13), "14.5 is supported")
    check(PythonSupport.macOSAtLeast("13.0", 13), "13.0 is supported")
    check(!PythonSupport.macOSAtLeast("12.7", 13), "12.7 is too old")
    check(PythonSupport.macOSAtLeast("", 13), "unreadable text counts as supported")
    check(PythonSupport.parseProbeOutput("ECtoken\n/usr/bin/x\n", token: "ECtoken") == "/usr/bin/x", "probe output is read")
    check(PythonSupport.parseProbeOutput("other\n/usr/bin/x\n", token: "ECtoken") == nil, "a wrong token is refused")
    check(PythonSupport.parseProbeOutput("ECtoken\nrelative\n", token: "ECtoken") == nil, "a relative path is refused")

    let good = fakePython("python-good", body: """
        #!/bin/sh
        token=$(printf '%s' "$2" | /usr/bin/sed "s/.*print('\\(EC[0-9]*\\)').*/\\1/")
        echo "$token"
        echo "$0"
        exit 0
        """)
    let probed = PythonSupport.probe(good, workFolder: folder)
    func resolved(_ path: String?) -> String? { path.map { URL(fileURLWithPath: $0).resolvingSymlinksInPath().path } }
    check(resolved(probed) == resolved(good), "a working Python is found and reports its own path: got \(String(describing: probed)), expected \(good)")
    let old = fakePython("python-old", body: "#!/bin/sh\nexit 1\n")
    check(PythonSupport.probe(old, workFolder: folder) == nil, "a Python older than 3.9 is refused")
    let noToken = fakePython("python-notoken", body: "#!/bin/sh\necho hello\necho \"$0\"\nexit 0\n")
    check(PythonSupport.probe(noToken, workFolder: folder) == nil, "a program that prints no token is refused")
    let slow = fakePython("python-slow", body: "#!/bin/sh\nsleep 30\n")
    let started = Date()
    check(PythonSupport.probe(slow, workFolder: folder, timeout: 1) == nil, "a hanging Python is refused")
    check(Date().timeIntervalSince(started) < 10, "the hanging Python is stopped at the timeout")
    check(PythonSupport.probe("/nonexistent/python3", workFolder: folder) == nil, "a missing Python is refused")
    check(PythonSupport.candidates(path: "/a:/b", pathOnly: true).isEmpty, "only existing programs are candidates")

case "decline", "badhash", "install", "two":
    let archive = URL(fileURLWithPath: arguments[3])
    let realHash = arguments[4]
    let home = folder.appendingPathComponent("home/.eval-coach")
    try? FileManager.default.createDirectory(at: home, withIntermediateDirectories: true)
    let hash = scenario == "badhash" ? String(repeating: "0", count: 64) : realHash
    let pin = Pin(url: "https://example.invalid/never-used.tar.gz", sha256: hash, bytes: 1_000_000)

    func installer(_ ui: FakeUI) -> PythonInstaller {
        PythonInstaller(home: home, pin: pin, downloadOverride: archive, ui: ui)
    }
    let runtime = home.appendingPathComponent("runtime")
    switch scenario {
    case "decline":
        let ui = FakeUI()
        ui.consent = false
        check(installer(ui).run(broken: false, workFolder: folder) == .declined, "declining installs nothing")
        check(ui.consents == 1, "the question was asked once")
        check(ui.downloads == 0, "nothing was downloaded after declining")
        check(!FileManager.default.fileExists(atPath: runtime.path), "no runtime folder was made after declining")
    case "badhash":
        let ui = FakeUI()
        check(installer(ui).run(broken: false, workFolder: folder) == .failed, "a wrong hash installs nothing")
        check(ui.failures == [Messages.badHash.title], "the safety check dialog was shown: \(ui.failures)")
        check(!FileManager.default.fileExists(atPath: runtime.appendingPathComponent("python").path), "nothing was put in place")
        let left = (try? FileManager.default.contentsOfDirectory(atPath: runtime.path)) ?? []
        check(left.filter { $0.hasSuffix(".tar.gz") }.isEmpty, "the downloaded file was deleted: \(left)")
    case "install":
        let ui = FakeUI()
        let result = installer(ui).run(broken: false, workFolder: folder)
        check(result == .installed(runtime.appendingPathComponent("python/bin/python3").path), "installed: \(result) \(ui.failures)")
    default:
        let first = FakeUI()
        let second = FakeUI()
        var results: [InstallResult] = []
        let resultLock = NSLock()
        let group = DispatchGroup()
        for ui in [first, second] {
            group.enter()
            Thread.detachNewThread {
                let result = installer(ui).run(broken: false, workFolder: folder)
                resultLock.lock(); results.append(result); resultLock.unlock()
                group.leave()
            }
        }
        group.wait()
        let expected = InstallResult.installed(runtime.appendingPathComponent("python/bin/python3").path)
        check(results == [expected, expected], "both installs end with the same Python: \(results)")
        check(first.downloads + second.downloads == 1, "only one of the two downloaded")
        check(!FileManager.default.fileExists(atPath: runtime.appendingPathComponent("install.lock").path), "the lock was released")
    }
default:
    print("FAIL: unknown scenario \(scenario)")
    problems += 1
}

print(problems == 0 ? "OK \(scenario)" : "FAILED \(scenario)")
exit(problems == 0 ? 0 : 1)
