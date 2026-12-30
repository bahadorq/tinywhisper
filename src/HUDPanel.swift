import Cocoa

/// Minimal floating non-activating pill HUD displayed at the bottom center of the active screen.
final class HUDPanel {
    private let panel: NSPanel
    private let container: NSVisualEffectView
    private let dotView = NSView()
    private let badgeLabel = NSTextField(labelWithString: "AUTO")
    private let textLabel = NSTextField(labelWithString: "")
    private let barsStack = NSStackView()
    private var barViews: [NSView] = []
    private var barHeights: [NSLayoutConstraint] = []
    private var hideWorkItem: DispatchWorkItem?

    private let minWidth: CGFloat = 210
    private let maxWidth: CGFloat = 540
    private let baseHeight: CGFloat = 44

    init() {
        panel = NSPanel(
            contentRect: NSRect(x: 0, y: 0, width: minWidth, height: baseHeight),
            styleMask: [.nonactivatingPanel, .borderless],
            backing: .buffered,
            defer: false
        )
        panel.level = .statusBar
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.hasShadow = true
        panel.ignoresMouseEvents = true
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .transient]

        container = NSVisualEffectView()
        container.material = .hudWindow
        container.state = .active
        container.blendingMode = .behindWindow
        container.wantsLayer = true
        container.layer?.cornerRadius = 22
        container.layer?.masksToBounds = true
        container.layer?.borderWidth = 0.75
        container.layer?.borderColor = NSColor.white.withAlphaComponent(0.16).cgColor
        container.translatesAutoresizingMaskIntoConstraints = false

        dotView.wantsLayer = true
        dotView.layer?.cornerRadius = 4.5
        dotView.layer?.backgroundColor = NSColor.systemRed.cgColor
        dotView.translatesAutoresizingMaskIntoConstraints = false

        badgeLabel.font = NSFont.monospacedSystemFont(ofSize: 10, weight: .bold)
        badgeLabel.textColor = NSColor.white.withAlphaComponent(0.88)
        badgeLabel.backgroundColor = NSColor.white.withAlphaComponent(0.14)
        badgeLabel.drawsBackground = true
        badgeLabel.isBordered = false
        badgeLabel.alignment = .center
        badgeLabel.wantsLayer = true
        badgeLabel.layer?.cornerRadius = 5
        badgeLabel.layer?.masksToBounds = true
        badgeLabel.translatesAutoresizingMaskIntoConstraints = false

        barsStack.orientation = .horizontal
        barsStack.alignment = .centerY
        barsStack.spacing = 2.5
        barsStack.translatesAutoresizingMaskIntoConstraints = false
        for _ in 0..<5 {
            let bar = NSView()
            bar.wantsLayer = true
            bar.layer?.cornerRadius = 1.5
            bar.layer?.backgroundColor = NSColor.white.withAlphaComponent(0.85).cgColor
            bar.translatesAutoresizingMaskIntoConstraints = false
            let h = bar.heightAnchor.constraint(equalToConstant: 4)
            NSLayoutConstraint.activate([
                bar.widthAnchor.constraint(equalToConstant: 3),
                h
            ])
            barViews.append(bar)
            barHeights.append(h)
            barsStack.addArrangedSubview(bar)
        }

        textLabel.font = NSFont.systemFont(ofSize: 13.5, weight: .medium)
        textLabel.textColor = .white
        textLabel.lineBreakMode = .byTruncatingHead
        textLabel.maximumNumberOfLines = 2
        textLabel.alignment = .natural
        textLabel.cell?.wraps = true
        textLabel.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        textLabel.translatesAutoresizingMaskIntoConstraints = false

        let row = NSStackView(views: [dotView, barsStack, textLabel, badgeLabel])
        row.orientation = .horizontal
        row.alignment = .centerY
        row.spacing = 10
        row.edgeInsets = NSEdgeInsets(top: 10, left: 16, bottom: 10, right: 14)
        row.translatesAutoresizingMaskIntoConstraints = false

        container.addSubview(row)
        let contentView = NSView()
        contentView.addSubview(container)
        panel.contentView = contentView

        NSLayoutConstraint.activate([
            dotView.widthAnchor.constraint(equalToConstant: 9),
            dotView.heightAnchor.constraint(equalToConstant: 9),
            badgeLabel.widthAnchor.constraint(greaterThanOrEqualToConstant: 38),
            badgeLabel.heightAnchor.constraint(equalToConstant: 18),
            container.leadingAnchor.constraint(equalTo: contentView.leadingAnchor),
            container.trailingAnchor.constraint(equalTo: contentView.trailingAnchor),
            container.topAnchor.constraint(equalTo: contentView.topAnchor),
            container.bottomAnchor.constraint(equalTo: contentView.bottomAnchor),
            row.leadingAnchor.constraint(equalTo: container.leadingAnchor),
            row.trailingAnchor.constraint(equalTo: container.trailingAnchor),
            row.topAnchor.constraint(equalTo: container.topAnchor),
            row.bottomAnchor.constraint(equalTo: container.bottomAnchor),
        ])
    }

    func showListening(langBadge: String, toggled: Bool = false) {
        hideWorkItem?.cancel()
        dotView.layer?.backgroundColor = NSColor.systemRed.cgColor
        barsStack.isHidden = false
        badgeLabel.stringValue = langBadge
        badgeLabel.isHidden = false
        textLabel.stringValue = toggled ? "Listening (tap F5 to stop)…" : "Listening…"
        textLabel.textColor = NSColor.white.withAlphaComponent(0.85)
        updateLayoutAndShow()
    }

    func updatePartial(text: String, langBadge: String) {
        guard panel.isVisible else { return }
        badgeLabel.stringValue = langBadge
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if !trimmed.isEmpty {
            textLabel.stringValue = trimmed
            textLabel.textColor = .white
        }
        updateLayoutAndShow()
    }

    func updateLevel(_ level: Float) {
        let weights: [Float] = [0.45, 0.78, 1.0, 0.72, 0.42]
        for (i, constraint) in barHeights.enumerated() {
            let jitter = Float.random(in: 0.75...1.15)
            let h = 4.0 + CGFloat(min(1.0, level * weights[i] * jitter)) * 16.0
            constraint.constant = h
        }
    }

    func showProcessing(langBadge: String) {
        hideWorkItem?.cancel()
        dotView.layer?.backgroundColor = NSColor.systemOrange.cgColor
        barsStack.isHidden = true
        badgeLabel.stringValue = langBadge
        badgeLabel.isHidden = false
        textLabel.stringValue = "Finishing…"
        textLabel.textColor = NSColor.white.withAlphaComponent(0.9)
        updateLayoutAndShow()
    }

    func showDone(message: String, langBadge: String, duration: TimeInterval = 1.0) {
        hideWorkItem?.cancel()
        dotView.layer?.backgroundColor = NSColor.systemGreen.cgColor
        barsStack.isHidden = true
        badgeLabel.stringValue = langBadge
        badgeLabel.isHidden = langBadge.isEmpty
        textLabel.stringValue = message
        textLabel.textColor = .white
        updateLayoutAndShow()
        scheduleHide(after: duration)
    }

    func showNotice(message: String, isError: Bool = false, duration: TimeInterval = 2.0) {
        hideWorkItem?.cancel()
        dotView.layer?.backgroundColor = (isError ? NSColor.systemRed : NSColor.systemBlue).cgColor
        barsStack.isHidden = true
        badgeLabel.isHidden = true
        textLabel.stringValue = message
        textLabel.textColor = .white
        updateLayoutAndShow()
        scheduleHide(after: duration)
    }

    func hide() {
        hideWorkItem?.cancel()
        panel.orderOut(nil)
    }

    private func scheduleHide(after delay: TimeInterval) {
        let item = DispatchWorkItem { [weak self] in
            self?.panel.orderOut(nil)
        }
        hideWorkItem = item
        DispatchQueue.main.asyncAfter(deadline: .now() + delay, execute: item)
    }

    private func updateLayoutAndShow() {
        let screen = NSScreen.screens.first(where: { NSMouseInRect(NSEvent.mouseLocation, $0.frame, false) })
            ?? NSScreen.main
            ?? NSScreen.screens.first
        guard let visible = screen?.visibleFrame else { return }

        let textAttrs: [NSAttributedString.Key: Any] = [.font: textLabel.font!]
        let textWidth = (textLabel.stringValue as NSString).size(withAttributes: textAttrs).width
        let extra: CGFloat = barsStack.isHidden ? 92 : 120
        let width = min(maxWidth, max(minWidth, textWidth + extra))
        let height: CGFloat = textWidth > (maxWidth - extra) ? 58 : baseHeight

        container.layer?.cornerRadius = height / 2.0
        let x = visible.midX - width / 2.0
        let y = visible.minY + 46
        panel.setFrame(NSRect(x: x, y: y, width: width, height: height), display: true)
        if !panel.isVisible {
            panel.orderFrontRegardless()
        }
    }
}
