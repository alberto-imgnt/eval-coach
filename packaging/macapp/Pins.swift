// The pinned Python values. tools/build_pyz.py stamps them from packaging/runtime-manifest.json, and
// tests/test_launcher_manifest.py fails when this file, launcher.sh or hostos.py disagrees.
// No environment value changes a required hash.
enum Pins {
    static let pythonVersion = "3.13.18"
    static let arm64URL = "https://github.com/astral-sh/python-build-standalone/releases/download/20261110/cpython-3.13.18%2B20261110-aarch64-apple-darwin-install_only.tar.gz"
    static let arm64SHA256 = "1afd3983237c2a10277345f235be730e9cb49a123e0574ed252dbf3a841a24e4"
    static let arm64Bytes = "25598083"
    static let x64URL = "https://github.com/astral-sh/python-build-standalone/releases/download/20261110/cpython-3.13.18%2B20261110-x86_64-apple-darwin-install_only.tar.gz"
    static let x64SHA256 = "a46bcdeecd28ba253522b321dcb3806da1b0ff581479fc1d27e9613e3ac44764"
    static let x64Bytes = "25349864"
}
