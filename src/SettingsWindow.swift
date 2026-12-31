import Cocoa

/// Compact control window so TinyWhisper is always easy to configure even if
/// a menu bar manager (like Ice) hides or clips its status bar icon.
final class SettingsWindow: NSWindowController {
    private let statusLabel = NSTextField(labelWithString: "")
    private let langPopup = NSPopUpButton()
    private let triggerPopup = NSPopUpButton()
    private let f5RemapCheck = NSButton(checkboxWithTitle: "Claim F5 key (stops Siri & Mac Dictation popup)", target: nil, action: nil)
    private let micBadge = NSTextField(labelWithString: "")
    private let axBadge = NSTextField(labelWithString: "")
    private let transcriptLabel = NSTextField(wrappingLabelWithString: "No transcript yet.")

    var onLanguageChanged: ((LanguageMode) -> Void)?
    var onTriggerChanged: ((TriggerKeyMode) -> Void)?
    var onF5RemapToggled: ((Bool) -> Void)?
    var onGrantAccessibility: (() -> Void)?
    var onOpenMicrophone: (() -> Void)?
    var onReloadListener: (() -> Void)?
    var onCopyLast: (() -> Void)?
    var onSupport: (() -> Void)?
    var onQuit: (() -> Void)?

    init() {
        let win = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 420, height: 394),
            styleMask: [.titled, .closable, .miniaturizable],
            backing: .buffered,
            defer: false
        )
        win.title = "TinyWhisper"
        win.center()
        win.isReleasedWhenClosed = false
        super.init(window: win)
        buildUI(in: win)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    private func buildUI(in win: NSWindow) {
        let root = NSStackView()
        root.orientation = .vertical
        root.alignment = .leading
        root.spacing = 12
        root.edgeInsets = NSEdgeInsets(top: 18, left: 20, bottom: 18, right: 20)
        root.translatesAutoresizingMaskIntoConstraints = false

        let title = NSTextField(labelWithString: "TinyWhisper — Local EN / FA Dictation")
        title.font = .systemFont(ofSize: 15, weight: .semibold)
        statusLabel.font = .systemFont(ofSize: 12)
        statusLabel.textColor = .secondaryLabelColor

        root.addArrangedSubview(title)
        root.addArrangedSubview(statusLabel)

        // Language row
        let langRow = makeLabeledRow("Language:")
        for mode in LanguageMode.allCases {
            langPopup.addItem(withTitle: mode.label)
            langPopup.lastItem?.representedObject = mode.rawValue
        }
        langPopup.target = self
        langPopup.action = #selector(langChanged)
        langRow.addArrangedSubview(langPopup)
        root.addArrangedSubview(langRow)

        // Trigger row
        let triggerRow = makeLabeledRow("Shortcut:")
        for mode in TriggerKeyMode.allCases {
            triggerPopup.addItem(withTitle: mode.label)
            triggerPopup.lastItem?.representedObject = mode.rawValue
        }
        triggerPopup.target = self
        triggerPopup.action = #selector(triggerChanged)
        triggerRow.addArrangedSubview(triggerPopup)
        root.addArrangedSubview(triggerRow)

        let note = NSTextField(wrappingLabelWithString: "Quick tap (<0.35s) toggles hands-free. Hold (≥0.35s) records while held.")
        note.font = .systemFont(ofSize: 11)
        note.textColor = .secondaryLabelColor
        note.preferredMaxLayoutWidth = 380
        root.addArrangedSubview(note)

        // F5 Siri remap toggle
        f5RemapCheck.target = self
        f5RemapCheck.action = #selector(f5RemapChanged)
        root.addArrangedSubview(f5RemapCheck)

        // Permissions row
        let permRow = NSStackView()
        permRow.orientation = .horizontal
        permRow.spacing = 10
        let micBtn = NSButton(title: "Mic Settings", target: self, action: #selector(micClicked))
        let axBtn = NSButton(title: "Grant Accessibility", target: self, action: #selector(axClicked))
        let reloadBtn = NSButton(title: "Reload Keys", target: self, action: #selector(reloadClicked))
        micBadge.font = .systemFont(ofSize: 11.5, weight: .medium)
        axBadge.font = .systemFont(ofSize: 11.5, weight: .medium)
        permRow.addArrangedSubview(micBadge)
        permRow.addArrangedSubview(micBtn)
        permRow.addArrangedSubview(axBadge)
        permRow.addArrangedSubview(axBtn)
        root.addArrangedSubview(permRow)

        // Last transcript
        let txHeader = NSTextField(labelWithString: "Last transcript:")
        txHeader.font = .systemFont(ofSize: 11.5, weight: .semibold)
        txHeader.textColor = .secondaryLabelColor
        transcriptLabel.font = .systemFont(ofSize: 12.5)
        transcriptLabel.maximumNumberOfLines = 3
        transcriptLabel.preferredMaxLayoutWidth = 380
        root.addArrangedSubview(txHeader)
        root.addArrangedSubview(transcriptLabel)

        // Footer buttons
        let footer = NSStackView()
        footer.orientation = .horizontal
        footer.spacing = 8
        let copyBtn = NSButton(title: "Copy Last", target: self, action: #selector(copyClicked))
        let quitBtn = NSButton(title: "Quit TinyWhisper", target: self, action: #selector(quitClicked))
        footer.addArrangedSubview(reloadBtn)
        footer.addArrangedSubview(copyBtn)
        let spacer = NSView()
        spacer.setContentHuggingPriority(.defaultLow, for: .horizontal)
        footer.addArrangedSubview(spacer)
        footer.addArrangedSubview(quitBtn)
        footer.translatesAutoresizingMaskIntoConstraints = false
        root.addArrangedSubview(footer)

        let supportRow = NSStackView()
        supportRow.orientation = .horizontal
        supportRow.spacing = 6
        let supportBtn = NSButton(title: "Support TinyWhisper ↗", target: self, action: #selector(supportClicked))
        supportBtn.isBordered = false
        supportBtn.font = .systemFont(ofSize: 11.5)
        supportBtn.contentTintColor = .secondaryLabelColor
        supportRow.addArrangedSubview(supportBtn)
        let supportSpacer = NSView()
        supportSpacer.setContentHuggingPriority(.defaultLow, for: .horizontal)
        supportRow.addArrangedSubview(supportSpacer)
        supportRow.translatesAutoresizingMaskIntoConstraints = false
        root.addArrangedSubview(supportRow)

        let content = NSView()
        content.addSubview(root)
        win.contentView = content

        NSLayoutConstraint.activate([
            root.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            root.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            root.topAnchor.constraint(equalTo: content.topAnchor),
            root.bottomAnchor.constraint(lessThanOrEqualTo: content.bottomAnchor),
            footer.widthAnchor.constraint(equalToConstant: 380),
            supportRow.widthAnchor.constraint(equalToConstant: 380),
        ])
    }

    private func makeLabeledRow(_ text: String) -> NSStackView {
        let row = NSStackView()
        row.orientation = .horizontal
        row.spacing = 10
        let lbl = NSTextField(labelWithString: text)
        lbl.font = .systemFont(ofSize: 12.5, weight: .medium)
        lbl.alignment = .right
        lbl.translatesAutoresizingMaskIntoConstraints = false
        lbl.widthAnchor.constraint(equalToConstant: 90).isActive = true
        row.addArrangedSubview(lbl)
        return row
    }

    func update(
        status: String,
        languageMode: LanguageMode,
        triggerMode: TriggerKeyMode,
        f5Remapped: Bool,
        micOK: Bool,
        axOK: Bool,
        lastTranscript: String
    ) {
        statusLabel.stringValue = status
        if let idx = LanguageMode.allCases.firstIndex(of: languageMode) {
            langPopup.selectItem(at: idx)
        }
        if let idx = TriggerKeyMode.allCases.firstIndex(of: triggerMode) {
            triggerPopup.selectItem(at: idx)
        }
        f5RemapCheck.state = f5Remapped ? .on : .off
        micBadge.stringValue = micOK ? "Mic: OK" : "Mic: Need"
        micBadge.textColor = micOK ? .systemGreen : .systemOrange
        axBadge.stringValue = axOK ? "AX: OK" : "AX: Need"
        axBadge.textColor = axOK ? .systemGreen : .systemOrange
        transcriptLabel.stringValue = lastTranscript.isEmpty ? "No transcript yet." : lastTranscript
    }

    func show() {
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    @objc private func langChanged() {
        if let raw = langPopup.selectedItem?.representedObject as? String,
           let mode = LanguageMode(rawValue: raw) {
            onLanguageChanged?(mode)
        }
    }

    @objc private func triggerChanged() {
        if let raw = triggerPopup.selectedItem?.representedObject as? String,
           let mode = TriggerKeyMode(rawValue: raw) {
            onTriggerChanged?(mode)
        }
    }

    @objc private func f5RemapChanged() {
        onF5RemapToggled?(f5RemapCheck.state == .on)
    }

    @objc private func micClicked() { onOpenMicrophone?() }
    @objc private func axClicked() { onGrantAccessibility?() }
    @objc private func reloadClicked() { onReloadListener?() }
    @objc private func copyClicked() { onCopyLast?() }
    @objc private func supportClicked() { onSupport?() }
    @objc private func quitClicked() { onQuit?() }
}
