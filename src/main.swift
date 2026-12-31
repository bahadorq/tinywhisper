import Cocoa
import ServiceManagement

final class AppDelegate: NSObject, NSApplicationDelegate {
    private var statusItem: NSStatusItem!
    private let engine = EngineClient()
    private let recorder = AudioRecorder()
    private let hud = HUDPanel()
    private let settingsWindow = SettingsWindow()
    private var keyListener: F5KeyListener!

    private var languageMode: LanguageMode {
        get {
            if let raw = UserDefaults.standard.string(forKey: "languageMode"),
               let mode = LanguageMode(rawValue: raw) {
                return mode
            }
            return .auto
        }
        set {
            UserDefaults.standard.set(newValue.rawValue, forKey: "languageMode")
        }
    }

    private var triggerMode: TriggerKeyMode {
        get {
            if let raw = UserDefaults.standard.string(forKey: "triggerMode"),
               let mode = TriggerKeyMode(rawValue: raw) {
                return mode
            }
            return .f5Dictation
        }
        set {
            UserDefaults.standard.set(newValue.rawValue, forKey: "triggerMode")
        }
    }

    private enum State {
        case loading
        case ready
        case recording
        case finishing
        case error(String)
    }

    private var state: State = .loading {
        didSet { updateIconAndMenu() }
    }

    private var currentDetectedLang: String = "EN"
    private var lastTranscript: String = ""
    private var lastStats: String = ""
    private var pressStartTime: Date?
    private var recordingIsToggled = false
    private var suppressNextRelease = false
    private var axPollTimer: Timer?
    private let holdThresholdSec: TimeInterval = 0.35
    private let supportURL = URL(string: "https://bahadorq.github.io/tinywhisper/#support")!

    // Menu items we update dynamically
    private var statusLineItem: NSMenuItem!
    private var lastTranscriptItem: NSMenuItem!
    private var permissionMenuItem: NSMenuItem!
    private var f5RemapItem: NSMenuItem!
    private var langMenuItems: [LanguageMode: NSMenuItem] = [:]
    private var triggerMenuItems: [TriggerKeyMode: NSMenuItem] = [:]
    private var launchAtLoginItem: NSMenuItem!

    func applicationDidFinishLaunching(_ notification: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        statusItem.autosaveName = "TinyWhisperStatusItem"
        buildMenu()
        wireSettingsWindow()

        keyListener = F5KeyListener(mode: triggerMode)
        keyListener.onPress = { [weak self] in self?.handleTriggerPress() }
        keyListener.onRelease = { [weak self] in self?.handleTriggerRelease() }

        recorder.onChunk = { [weak self] data in
            self?.engine.pushAudio(data)
        }
        recorder.onLevel = { [weak self] level in
            self?.hud.updateLevel(level)
        }
        recorder.onError = { [weak self] msg in
            self?.cancelActiveRecording()
            self?.hud.showNotice(message: msg, isError: true)
        }

        engine.onReady = { [weak self] loadMs, lastLang in
            guard let self = self else { return }
            self.currentDetectedLang = lastLang.uppercased()
            self.state = .ready
            self.hud.showNotice(message: "TinyWhisper ready (\(loadMs) ms)", duration: 1.4)
        }
        engine.onLangChanged = { [weak self] lang, _ in
            guard let self = self else { return }
            self.currentDetectedLang = lang.uppercased()
        }
        engine.onPartial = { [weak self] text, lang in
            guard let self = self else { return }
            if !lang.isEmpty {
                self.currentDetectedLang = lang.uppercased()
            }
            if case .recording = self.state {
                self.hud.updatePartial(text: text, langBadge: self.activeBadge())
            }
        }
        engine.onFinal = { [weak self] text, lang, durationSec, ms in
            guard let self = self else { return }
            if !lang.isEmpty {
                self.currentDetectedLang = lang.uppercased()
            }
            self.state = self.engine.isReady ? .ready : .loading
            let clean = text.trimmingCharacters(in: .whitespacesAndNewlines)
            if clean.isEmpty {
                self.hud.showNotice(message: "No speech detected", duration: 1.0)
                return
            }

            self.lastTranscript = clean
            self.lastStats = String(format: "%@ · %.1fs audio · %dms", lang.uppercased(), durationSec, ms)
            let pasted = TextInjector.insertText(clean)
            if pasted {
                let preview = clean.count > 44 ? String(clean.prefix(44)) + "…" : clean
                self.hud.showDone(message: preview, langBadge: lang.uppercased(), duration: 0.9)
            } else {
                self.hud.showNotice(message: "Copied (enable Accessibility to auto-paste)", isError: false, duration: 2.5)
            }
            self.updateIconAndMenu()
        }
        engine.onError = { [weak self] msg in
            guard let self = self else { return }
            self.state = .error(msg)
            self.hud.showNotice(message: msg, isError: true, duration: 3.0)
        }
        engine.onExit = { [weak self] status in
            guard let self = self else { return }
            self.state = .error("Engine stopped (\(status)). Restarting…")
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
                self.engine.start()
            }
        }

        // Start permissions + engine + hotkey listener
        AudioRecorder.requestPermission { [weak self] granted in
            if !granted {
                self?.hud.showNotice(message: "Grant Microphone access in System Settings", isError: true, duration: 3.5)
            }
            self?.updateIconAndMenu()
        }
        keyListener.start()
        engine.start()
        updateIconAndMenu()

        // If setup permissions are still missing (or Ice clips the menu bar icon), surface the window immediately.
        if !F5KeyListener.hasAccessibilityPermission(prompt: false) || AudioRecorder.authorizationStatus() != .authorized {
            showSettingsWindow()
            startAccessibilityPolling()
        }
    }

    private func startAccessibilityPolling() {
        axPollTimer?.invalidate()
        axPollTimer = Timer.scheduledTimer(withTimeInterval: 1.5, repeats: true) { [weak self] timer in
            guard let self = self else {
                timer.invalidate()
                return
            }
            if F5KeyListener.hasAccessibilityPermission(prompt: false) {
                timer.invalidate()
                self.axPollTimer = nil
                self.keyListener.start()
                self.updateIconAndMenu()
                self.hud.showNotice(message: "Accessibility OK — F5 ready!", duration: 1.8)
            }
        }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showSettingsWindow()
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        axPollTimer?.invalidate()
        recorder.stop()
        keyListener.stop()
        engine.stop()
    }

    private func wireSettingsWindow() {
        settingsWindow.onLanguageChanged = { [weak self] mode in
            guard let self = self else { return }
            self.languageMode = mode
            if mode != .auto { self.currentDetectedLang = mode.badge }
            self.updateIconAndMenu()
        }
        settingsWindow.onTriggerChanged = { [weak self] mode in
            guard let self = self else { return }
            self.triggerMode = mode
            self.keyListener.mode = mode
            self.updateIconAndMenu()
        }
        settingsWindow.onF5RemapToggled = { [weak self] enabled in
            guard let self = self else { return }
            _ = F5KeyListener.setF5RemapEnabled(enabled)
            self.keyListener.start()
            self.updateIconAndMenu()
        }
        settingsWindow.onGrantAccessibility = { [weak self] in
            self?.openAccessibilitySettings()
        }
        settingsWindow.onOpenMicrophone = { [weak self] in
            self?.openMicrophoneSettings()
        }
        settingsWindow.onReloadListener = { [weak self] in
            self?.reloadHotkeyListener()
        }
        settingsWindow.onCopyLast = { [weak self] in
            self?.copyLastTranscript()
        }
        settingsWindow.onSupport = { [weak self] in
            self?.openSupportPage()
        }
        settingsWindow.onQuit = { [weak self] in
            self?.quitApp()
        }
    }

    private func activeBadge() -> String {
        switch languageMode {
        case .auto: return currentDetectedLang.isEmpty ? "AUTO" : currentDetectedLang
        case .en: return "EN"
        case .fa: return "FA"
        }
    }

    private func handleTriggerPress() {
        // If already recording in hands-free toggle mode, pressing again stops & finishes.
        if case .recording = state, recordingIsToggled {
            recordingIsToggled = false
            suppressNextRelease = true
            finishActiveRecording()
            return
        }

        switch state {
        case .ready:
            break
        case .loading:
            hud.showNotice(message: "Loading TinyASR models…", duration: 1.2)
            return
        case .recording, .finishing:
            return
        case .error(let msg):
            hud.showNotice(message: msg, isError: true, duration: 2.5)
            return
        }

        guard AudioRecorder.authorizationStatus() == .authorized else {
            AudioRecorder.requestPermission { [weak self] granted in
                if !granted {
                    self?.hud.showNotice(message: "Enable Microphone for TinyWhisper", isError: true, duration: 2.5)
                }
            }
            return
        }

        if languageMode != .auto {
            currentDetectedLang = languageMode.badge
        }
        recordingIsToggled = false
        suppressNextRelease = false
        pressStartTime = Date()
        engine.startSession(mode: languageMode)
        guard recorder.start() else {
            engine.cancelSession()
            pressStartTime = nil
            return
        }
        state = .recording
        hud.showListening(langBadge: activeBadge(), toggled: false)
    }

    private func handleTriggerRelease() {
        if suppressNextRelease {
            suppressNextRelease = false
            return
        }
        guard case .recording = state else { return }

        let heldFor = pressStartTime.map { Date().timeIntervalSince($0) } ?? holdThresholdSec
        pressStartTime = nil

        // Quick tap (< 0.35s) switches into hands-free toggle mode.
        if heldFor < holdThresholdSec {
            recordingIsToggled = true
            hud.showListening(langBadge: activeBadge(), toggled: true)
            return
        }

        finishActiveRecording()
    }

    private func finishActiveRecording() {
        recorder.stop()
        state = .finishing
        hud.showProcessing(langBadge: activeBadge())
        engine.finishSession()
    }

    private func cancelActiveRecording() {
        recordingIsToggled = false
        suppressNextRelease = false
        pressStartTime = nil
        recorder.stop()
        engine.cancelSession()
        state = engine.isReady ? .ready : .loading
        hud.hide()
    }

    private func buildMenu() {
        let menu = NSMenu()

        let openWindowItem = NSMenuItem(title: "Open TinyWhisper Window…", action: #selector(showSettingsWindow), keyEquivalent: ",")
        openWindowItem.target = self
        menu.addItem(openWindowItem)

        statusLineItem = NSMenuItem(title: "Loading TinyASR…", action: nil, keyEquivalent: "")
        statusLineItem.isEnabled = false
        menu.addItem(statusLineItem)

        lastTranscriptItem = NSMenuItem(title: "Copy Last Transcript", action: #selector(copyLastTranscript), keyEquivalent: "c")
        lastTranscriptItem.target = self
        lastTranscriptItem.isEnabled = false
        menu.addItem(lastTranscriptItem)

        menu.addItem(.separator())

        // Language Mode submenu items inline for speed
        let langHeader = NSMenuItem(title: "Language", action: nil, keyEquivalent: "")
        langHeader.isEnabled = false
        menu.addItem(langHeader)
        for mode in LanguageMode.allCases {
            let item = NSMenuItem(title: mode.label, action: #selector(selectLanguage(_:)), keyEquivalent: "")
            item.target = self
            item.representedObject = mode.rawValue
            langMenuItems[mode] = item
            menu.addItem(item)
        }

        menu.addItem(.separator())

        let triggerHeader = NSMenuItem(title: "Shortcut (Tap or Hold)", action: nil, keyEquivalent: "")
        triggerHeader.isEnabled = false
        menu.addItem(triggerHeader)
        for mode in TriggerKeyMode.allCases {
            let item = NSMenuItem(title: mode.label, action: #selector(selectTrigger(_:)), keyEquivalent: "")
            item.target = self
            item.representedObject = mode.rawValue
            triggerMenuItems[mode] = item
            menu.addItem(item)
        }

        menu.addItem(.separator())

        f5RemapItem = NSMenuItem(title: "Claim F5 Key (Stop Siri / Dictation)", action: #selector(toggleF5Remap), keyEquivalent: "")
        f5RemapItem.target = self
        menu.addItem(f5RemapItem)

        permissionMenuItem = NSMenuItem(title: "Permissions…", action: nil, keyEquivalent: "")
        let permSubmenu = NSMenu()

        let axItem = NSMenuItem(title: "Grant Accessibility (Auto-Paste & F5)", action: #selector(openAccessibilitySettings), keyEquivalent: "")
        axItem.target = self
        permSubmenu.addItem(axItem)

        let micItem = NSMenuItem(title: "Open Microphone Settings", action: #selector(openMicrophoneSettings), keyEquivalent: "")
        micItem.target = self
        permSubmenu.addItem(micItem)

        let kbItem = NSMenuItem(title: "Open Keyboard Settings (Mac Dictation)", action: #selector(openKeyboardSettings), keyEquivalent: "")
        kbItem.target = self
        permSubmenu.addItem(kbItem)

        let restartListenerItem = NSMenuItem(title: "Reload Hotkey Listener", action: #selector(reloadHotkeyListener), keyEquivalent: "")
        restartListenerItem.target = self
        permSubmenu.addItem(restartListenerItem)

        permissionMenuItem.submenu = permSubmenu
        menu.addItem(permissionMenuItem)

        launchAtLoginItem = NSMenuItem(title: "Launch at Login", action: #selector(toggleLaunchAtLogin), keyEquivalent: "")
        launchAtLoginItem.target = self
        menu.addItem(launchAtLoginItem)

        let restartEngineItem = NSMenuItem(title: "Restart Engine", action: #selector(restartEngine), keyEquivalent: "r")
        restartEngineItem.target = self
        menu.addItem(restartEngineItem)

        menu.addItem(.separator())

        let supportItem = NSMenuItem(title: "Support TinyWhisper…", action: #selector(openSupportPage), keyEquivalent: "")
        supportItem.target = self
        menu.addItem(supportItem)

        let quitItem = NSMenuItem(title: "Quit TinyWhisper", action: #selector(quitApp), keyEquivalent: "q")
        quitItem.target = self
        menu.addItem(quitItem)

        statusItem.menu = menu
    }

    private func updateIconAndMenu() {
        if let button = statusItem.button {
            let symbolName: String
            var tint: NSColor? = nil
            switch state {
            case .loading:
                symbolName = "waveform.badge.magnifyingglass"
            case .ready:
                symbolName = "waveform"
            case .recording:
                symbolName = "record.circle.fill"
                tint = .systemRed
            case .finishing:
                symbolName = "ellipsis.circle.fill"
                tint = .systemOrange
            case .error:
                symbolName = "exclamationmark.triangle"
                tint = .systemYellow
            }
            if let img = NSImage(systemSymbolName: symbolName, accessibilityDescription: "TinyWhisper") {
                img.isTemplate = (tint == nil)
                button.image = img
                button.contentTintColor = tint
            }
        }

        switch state {
        case .loading:
            statusLineItem.title = "Loading TinyASR (EN + FA + LID)…"
        case .ready:
            let ax = F5KeyListener.hasAccessibilityPermission(prompt: false)
            let suffix = ax ? "Ready" : "Ready (Grant Accessibility)"
            statusLineItem.title = lastStats.isEmpty ? suffix : "\(suffix) · \(lastStats)"
        case .recording:
            statusLineItem.title = "Listening (\(activeBadge()))…"
        case .finishing:
            statusLineItem.title = "Transcribing…"
        case .error(let msg):
            statusLineItem.title = "Error: \(msg)"
        }

        for (mode, item) in langMenuItems {
            item.state = (mode == languageMode) ? .on : .off
        }
        for (mode, item) in triggerMenuItems {
            item.state = (mode == triggerMode) ? .on : .off
        }

        lastTranscriptItem.isEnabled = !lastTranscript.isEmpty
        if !lastTranscript.isEmpty {
            let preview = lastTranscript.count > 30 ? String(lastTranscript.prefix(30)) + "…" : lastTranscript
            lastTranscriptItem.title = "Copy: \"\(preview)\""
        } else {
            lastTranscriptItem.title = "Copy Last Transcript"
        }

        let axOK = F5KeyListener.hasAccessibilityPermission(prompt: false)
        let micOK = AudioRecorder.authorizationStatus() == .authorized
        let f5Remapped = F5KeyListener.isF5RemappedToF18()
        f5RemapItem.state = f5Remapped ? .on : .off
        permissionMenuItem.title = (axOK && micOK) ? "Permissions (All OK)" : "Permissions (Setup Needed)"

        if #available(macOS 13.0, *) {
            launchAtLoginItem.state = (SMAppService.mainApp.status == .enabled) ? .on : .off
        }

        settingsWindow.update(
            status: statusLineItem.title,
            languageMode: languageMode,
            triggerMode: triggerMode,
            f5Remapped: f5Remapped,
            micOK: micOK,
            axOK: axOK,
            lastTranscript: lastTranscript
        )
    }

    @objc private func showSettingsWindow() {
        updateIconAndMenu()
        settingsWindow.show()
    }

    @objc private func toggleF5Remap() {
        let next = !F5KeyListener.isF5RemappedToF18()
        _ = F5KeyListener.setF5RemapEnabled(next)
        keyListener.start()
        hud.showNotice(message: next ? "F5 claimed (Siri/Dictation stopped)" : "F5 restored to macOS default", duration: 1.6)
        updateIconAndMenu()
    }

    @objc private func selectLanguage(_ sender: NSMenuItem) {
        guard let raw = sender.representedObject as? String,
              let mode = LanguageMode(rawValue: raw) else { return }
        languageMode = mode
        if mode != .auto {
            currentDetectedLang = mode.badge
        }
        updateIconAndMenu()
    }

    @objc private func selectTrigger(_ sender: NSMenuItem) {
        guard let raw = sender.representedObject as? String,
              let mode = TriggerKeyMode(rawValue: raw) else { return }
        triggerMode = mode
        keyListener.mode = mode
        updateIconAndMenu()
    }

    @objc private func copyLastTranscript() {
        guard !lastTranscript.isEmpty else { return }
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.setString(lastTranscript, forType: .string)
        hud.showNotice(message: "Copied last transcript", duration: 1.0)
    }

    @objc private func openAccessibilitySettings() {
        _ = F5KeyListener.hasAccessibilityPermission(prompt: true)
        startAccessibilityPolling()
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility") {
            NSWorkspace.shared.open(url)
        }
    }

    @objc private func openMicrophoneSettings() {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone") {
            NSWorkspace.shared.open(url)
        }
    }

    @objc private func openKeyboardSettings() {
        if let url = URL(string: "x-apple.systempreferences:com.apple.Keyboard-Settings.extension") {
            NSWorkspace.shared.open(url)
        }
    }

    @objc private func reloadHotkeyListener() {
        keyListener.start()
        hud.showNotice(message: "Hotkey listener reloaded", duration: 1.0)
        updateIconAndMenu()
    }

    @objc private func toggleLaunchAtLogin() {
        if #available(macOS 13.0, *) {
            do {
                if SMAppService.mainApp.status == .enabled {
                    try SMAppService.mainApp.unregister()
                } else {
                    try SMAppService.mainApp.register()
                }
            } catch {
                hud.showNotice(message: "Launch at login failed: \(error.localizedDescription)", isError: true)
            }
            updateIconAndMenu()
        }
    }

    @objc private func restartEngine() {
        cancelActiveRecording()
        state = .loading
        engine.start()
    }

    @objc private func openSupportPage() {
        NSWorkspace.shared.open(supportURL)
    }

    @objc private func quitApp() {
        NSApp.terminate(nil)
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
