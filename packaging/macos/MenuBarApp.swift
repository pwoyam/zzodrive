import Cocoa
import Foundation
import Darwin

/// Native macOS menu-bar wrapper for zzoDrive.
///
/// It starts the bundled zzoDrive server as a child process, lives in the
/// menu bar (no Dock icon) and gives quick access to the dashboard.
final class AppDelegate: NSObject, NSApplicationDelegate {
    private var statusItem: NSStatusItem!
    private var statusMenuItem: NSMenuItem!
    private var openMenuItem: NSMenuItem!
    private var copyMenuItem: NSMenuItem!
    private var mountMenuItem: NSMenuItem!
    private var copyDavMenuItem: NSMenuItem!
    private var restartMenuItem: NSMenuItem!
    private var dataFolderMenuItem: NSMenuItem!

    private var serverProcess: Process?
    private var ownsServer = false
    private var logHandle: FileHandle?
    private var port = 8765
    private var isReady = false
    private var pendingOpen = false
    private var startDeadline: Date?
    private var launchGeneration = 0

    private let defaultPort = 8765
    private let scanUpperBound = 8790

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.accessory)
        setupStatusItem()
        setupMenu()
        updateMenu()

        // If a zzoDrive server is already running (e.g. the menu-bar app was
        // opened again), attach to it instead of starting a second server.
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let existing = Self.findServerPort()
            DispatchQueue.main.async {
                guard let self = self else { return }
                if let p = existing {
                    self.port = p
                    self.isReady = true
                    self.ownsServer = false
                    self.updateMenu()
                    self.openDashboard()
                } else {
                    self.pendingOpen = true
                    self.startServer()
                }
            }
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        stopServer()
    }

    // MARK: - Menu bar

    private func setupStatusItem() {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let button = statusItem.button {
            let iconURL = Bundle.main.resourceURL?.appendingPathComponent("MenuBarIcon.png")
            if let iconURL = iconURL, let img = NSImage(contentsOf: iconURL) {
                img.isTemplate = true
                img.size = NSSize(width: 18, height: 18)
                button.image = img
            } else if let img = NSImage(systemSymbolName: "externaldrive.fill", accessibilityDescription: "zzoDrive") {
                img.isTemplate = true
                img.size = NSSize(width: 18, height: 18)
                button.image = img
            } else {
                button.title = "Z"
            }
            button.toolTip = "zzoDrive"
        }
    }

    private func setupMenu() {
        let menu = NSMenu()

        statusMenuItem = NSMenuItem(title: "در حال بررسی…", action: nil, keyEquivalent: "")
        statusMenuItem.isEnabled = false
        menu.addItem(statusMenuItem)
        menu.addItem(.separator())

        openMenuItem = NSMenuItem(title: "باز کردن داشبورد", action: #selector(openDashboard), keyEquivalent: "o")
        openMenuItem.target = self
        menu.addItem(openMenuItem)

        copyMenuItem = NSMenuItem(title: "کپی آدرس داشبورد", action: #selector(copyURL), keyEquivalent: "c")
        copyMenuItem.target = self
        menu.addItem(copyMenuItem)

        mountMenuItem = NSMenuItem(title: "اتصال درایو در Finder", action: #selector(mountInFinder), keyEquivalent: "m")
        mountMenuItem.target = self
        menu.addItem(mountMenuItem)

        copyDavMenuItem = NSMenuItem(title: "کپی آدرس WebDAV", action: #selector(copyDavURL), keyEquivalent: "")
        copyDavMenuItem.target = self
        menu.addItem(copyDavMenuItem)
        menu.addItem(.separator())

        restartMenuItem = NSMenuItem(title: "شروع مجدد سرور", action: #selector(restartServer), keyEquivalent: "r")
        restartMenuItem.target = self
        menu.addItem(restartMenuItem)

        dataFolderMenuItem = NSMenuItem(title: "باز کردن پوشهٔ داده", action: #selector(openDataFolder), keyEquivalent: "")
        dataFolderMenuItem.target = self
        menu.addItem(dataFolderMenuItem)
        menu.addItem(.separator())

        let quitItem = NSMenuItem(title: "خروج", action: #selector(quitApp), keyEquivalent: "q")
        quitItem.target = self
        menu.addItem(quitItem)

        statusItem.menu = menu
    }

    private func updateMenu() {
        guard statusMenuItem != nil else { return }
        let starting = ownsServer && !isReady && serverProcess != nil
        if starting {
            statusMenuItem.title = "در حال راه‌اندازی سرور…"
        } else if isReady {
            statusMenuItem.title = "سرور فعال است — پورت \(port)"
        } else if ownsServer && serverProcess != nil {
            statusMenuItem.title = "در حال راه‌اندازی سرور…"
        } else {
            statusMenuItem.title = "سرور متوقف است"
        }

        let ready = isReady
        openMenuItem.isEnabled = ready || ownsServer
        copyMenuItem.isEnabled = ready
        mountMenuItem.isEnabled = ready
        copyDavMenuItem.isEnabled = ready
        let canRestart = ownsServer || (!ready && serverProcess == nil)
        restartMenuItem.isEnabled = canRestart
        restartMenuItem.title = ownsServer ? "شروع مجدد سرور" : "راه‌اندازی سرور"
        dataFolderMenuItem.isEnabled = true

        if let button = statusItem.button {
            button.appearsDisabled = !(ready || starting)
        }
    }

    // MARK: - Server lifecycle

    private func serverBinaryURL() -> URL? {
        guard let res = Bundle.main.resourceURL else { return nil }
        return res.appendingPathComponent("server/zzodrive")
    }

    private func openLogFile() -> FileHandle? {
        let fm = FileManager.default
        let dataDir = fm.homeDirectoryForCurrentUser.appendingPathComponent(".zzodrive")
        try? fm.createDirectory(at: dataDir, withIntermediateDirectories: true)
        let logURL = dataDir.appendingPathComponent("server.log")
        if !fm.fileExists(atPath: logURL.path) {
            fm.createFile(atPath: logURL.path, contents: nil)
        }
        guard let fh = try? FileHandle(forWritingTo: logURL) else { return nil }
        fh.seekToEndOfFile()
        return fh
    }

    private func startServer() {
        guard serverProcess == nil else { return }
        guard let binary = serverBinaryURL(), FileManager.default.isExecutableFile(atPath: binary.path) else {
            statusMenuItem.title = "فایل سرور پیدا نشد"
            updateMenu()
            return
        }

        launchGeneration += 1
        let generation = launchGeneration

        let proc = Process()
        proc.executableURL = binary
        var env = ProcessInfo.processInfo.environment
        env["ZZODRIVE_NO_BROWSER"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        env["ZZODRIVE_PORT"] = String(defaultPort)
        proc.environment = env
        proc.currentDirectoryURL = FileManager.default.homeDirectoryForCurrentUser

        let fh = openLogFile()
        logHandle = fh
        if let fh = fh {
            proc.standardOutput = fh
            proc.standardError = fh
        }

        proc.terminationHandler = { [weak self] finished in
            DispatchQueue.main.async {
                guard let self = self, self.launchGeneration == generation else { return }
                if self.serverProcess === finished {
                    self.serverProcess = nil
                    self.ownsServer = false
                    self.isReady = false
                    self.updateMenu()
                }
            }
        }

        do {
            try proc.run()
            serverProcess = proc
            ownsServer = true
            isReady = false
            updateMenu()
            waitForServer(generation: generation)
        } catch {
            logHandle?.closeFile()
            logHandle = nil
            statusMenuItem.title = "خطا در اجرای سرور"
            updateMenu()
            let alert = NSAlert()
            alert.messageText = "zzoDrive اجرا نشد"
            alert.informativeText = error.localizedDescription
            alert.alertStyle = .warning
            alert.runModal()
        }
    }

    private func waitForServer(generation: Int) {
        let deadline = Date().addingTimeInterval(30)
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            var found: Int?
            while Date() < deadline {
                if let p = Self.findServerPort() {
                    found = p
                    break
                }
                Thread.sleep(forTimeInterval: 0.35)
            }
            DispatchQueue.main.async {
                guard let self = self, self.launchGeneration == generation else { return }
                if let p = found {
                    self.port = p
                    self.isReady = true
                    self.updateMenu()
                    if self.pendingOpen {
                        self.pendingOpen = false
                        self.openDashboard()
                    }
                } else {
                    self.isReady = false
                    self.updateMenu()
                    self.pendingOpen = false
                }
            }
        }
    }

    private func stopServer() {
        launchGeneration += 1
        guard let proc = serverProcess else { return }
        if proc.isRunning {
            proc.terminate()
            let deadline = Date().addingTimeInterval(3)
            while proc.isRunning && Date() < deadline {
                usleep(50_000)
            }
            if proc.isRunning {
                kill(proc.processIdentifier, SIGKILL)
            }
        }
        serverProcess = nil
        ownsServer = false
        isReady = false
        logHandle?.closeFile()
        logHandle = nil
    }

    // MARK: - Actions

    @objc private func openDashboard() {
        if !isReady {
            if serverProcess == nil {
                pendingOpen = true
                startServer()
            }
            return
        }
        if let url = URL(string: "http://127.0.0.1:\(port)/") {
            NSWorkspace.shared.open(url)
        }
    }

    @objc private func copyURL() {
        let text = "http://127.0.0.1:\(port)"
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.setString(text, forType: .string)
    }

    @objc private func copyDavURL() {
        let text = "http://127.0.0.1:\(port)/dav/"
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.setString(text, forType: .string)
    }

    @objc private func mountInFinder() {
        guard isReady else { return }
        let url = "http://127.0.0.1:\(port)/dav/"
        let script = "tell application \"Finder\" to mount volume \"\(url)\""
        var errorInfo: NSDictionary?
        if let appleScript = NSAppleScript(source: script) {
            appleScript.executeAndReturnError(&errorInfo)
        }
        if let errorInfo = errorInfo {
            let alert = NSAlert()
            alert.messageText = "اتصال درایو در Finder انجام نشد"
            alert.informativeText = (errorInfo[NSAppleScript.errorMessage] as? String)
                ?? "می‌توانی دستی از منوی Finder → Go → Connect to Server آدرس \(url) را وارد کنی."
            alert.alertStyle = .warning
            alert.runModal()
        }
    }

    @objc private func restartServer() {
        pendingOpen = false
        if ownsServer {
            stopServer()
            // Give the old process a moment to release the port.
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { [weak self] in
                self?.startServer()
            }
        } else if serverProcess == nil {
            startServer()
        }
    }

    @objc private func openDataFolder() {
        let fm = FileManager.default
        let dir = fm.homeDirectoryForCurrentUser.appendingPathComponent(".zzodrive")
        if !fm.fileExists(atPath: dir.path) {
            try? fm.createDirectory(at: dir, withIntermediateDirectories: true)
        }
        NSWorkspace.shared.open(dir)
    }

    @objc private func quitApp() {
        stopServer()
        NSApp.terminate(nil)
    }

    // MARK: - Port probing

    private static func isZzoDrive(at port: Int) -> Bool {
        guard let url = URL(string: "http://127.0.0.1:\(port)/api/stats") else { return false }
        var req = URLRequest(url: url)
        req.timeoutInterval = 0.45
        req.cachePolicy = .reloadIgnoringLocalCacheData
        let sem = DispatchSemaphore(value: 0)
        var ok = false
        URLSession.shared.dataTask(with: req) { data, _, _ in
            if let data = data,
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               obj["total_size"] != nil, obj["count"] != nil {
                ok = true
            }
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 0.7)
        return ok
    }

    private static func findServerPort() -> Int? {
        // Prefer the default port; only scan further when needed.
        for p in 8765...8790 {
            if isZzoDrive(at: p) {
                return p
            }
        }
        return nil
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.run()
