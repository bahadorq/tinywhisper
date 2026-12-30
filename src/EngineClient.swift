import Foundation

enum LanguageMode: String, CaseIterable {
    case auto = "auto"
    case en = "en"
    case fa = "fa"

    var label: String {
        switch self {
        case .auto: return "Auto (EN / FA)"
        case .en: return "English"
        case .fa: return "Persian (فارسی)"
        }
    }

    var badge: String {
        switch self {
        case .auto: return "AUTO"
        case .en: return "EN"
        case .fa: return "FA"
        }
    }
}

/// Manages the warm persistent Node.js TinyASR + tinylid worker subprocess.
final class EngineClient {
    private var process: Process?
    private var stdinHandle: FileHandle?
    private var stdoutPipe: Pipe?
    private var stderrPipe: Pipe?
    private var readBuffer = Data()
    private let writeQueue = DispatchQueue(label: "com.tinywhisper.app.engine.write")
    private var isStopping = false
    private var ready = false

    var onReady: ((_ loadMs: Int, _ lastLang: String) -> Void)?
    var onPartial: ((_ text: String, _ lang: String) -> Void)?
    var onFinal: ((_ text: String, _ lang: String, _ durationSec: Double, _ ms: Int) -> Void)?
    var onLangChanged: ((_ lang: String, _ confidence: Double?) -> Void)?
    var onError: ((String) -> Void)?
    var onExit: ((Int32) -> Void)?

    var isReady: Bool { ready }

    private static func log(_ line: String) {
        let logURL = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Logs/TinyWhisper.log")
        let entry = "[\(ISO8601DateFormatter().string(from: Date()))] \(line)\n"
        if let data = entry.data(using: .utf8) {
            if FileManager.default.fileExists(atPath: logURL.path),
               let handle = try? FileHandle(forWritingTo: logURL) {
                handle.seekToEndOfFile()
                handle.write(data)
                try? handle.close()
            } else {
                try? data.write(to: logURL)
            }
        }
    }

    private static func findNodeExecutable() -> String? {
        let candidates = [
            FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".local/bin/node").path,
            "/opt/homebrew/bin/node",
            "/usr/local/bin/node",
            "/usr/bin/node"
        ]
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            return path
        }
        return nil
    }

    private static func findWorkerScript() -> URL? {
        if let bundled = Bundle.main.resourceURL?.appendingPathComponent("engine/worker.mjs"),
           FileManager.default.fileExists(atPath: bundled.path) {
            return bundled
        }
        let dev = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
            .appendingPathComponent("engine/worker.mjs")
        if FileManager.default.fileExists(atPath: dev.path) {
            return dev
        }
        return nil
    }

    func start() {
        stop()
        isStopping = false
        ready = false
        readBuffer.removeAll()

        guard let nodePath = Self.findNodeExecutable() else {
            onError?("Node.js not found. Checked ~/.local/bin/node, /opt/homebrew/bin/node, /usr/local/bin/node.")
            return
        }
        guard let workerURL = Self.findWorkerScript() else {
            onError?("TinyASR worker script missing.")
            return
        }

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: nodePath)
        proc.arguments = [workerURL.path]
        proc.currentDirectoryURL = workerURL.deletingLastPathComponent()

        let stdin = Pipe()
        let stdout = Pipe()
        let stderr = Pipe()
        proc.standardInput = stdin
        proc.standardOutput = stdout
        proc.standardError = stderr

        stdout.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            if data.isEmpty { return }
            self?.handleStdout(data)
        }

        stderr.fileHandleForReading.readabilityHandler = { handle in
            let data = handle.availableData
            if !data.isEmpty, let msg = String(data: data, encoding: .utf8) {
                Self.log("worker stderr: \(msg.trimmingCharacters(in: .whitespacesAndNewlines))")
            }
        }

        proc.terminationHandler = { [weak self] p in
            guard let self = self else { return }
            DispatchQueue.main.async {
                self.ready = false
                stdout.fileHandleForReading.readabilityHandler = nil
                stderr.fileHandleForReading.readabilityHandler = nil
                Self.log("worker exited with status \(p.terminationStatus)")
                if !self.isStopping {
                    self.onExit?(p.terminationStatus)
                }
            }
        }

        do {
            try proc.run()
            self.process = proc
            self.stdinHandle = stdin.fileHandleForWriting
            self.stdoutPipe = stdout
            self.stderrPipe = stderr
            Self.log("started worker: \(nodePath) \(workerURL.path)")
        } catch {
            onError?("Failed to launch TinyASR engine: \(error.localizedDescription)")
        }
    }

    func stop() {
        isStopping = true
        ready = false
        if let proc = process, proc.isRunning {
            sendJSON(["cmd": "quit"])
            usleep(50_000)
            if proc.isRunning {
                proc.terminate()
            }
        }
        stdoutPipe?.fileHandleForReading.readabilityHandler = nil
        stderrPipe?.fileHandleForReading.readabilityHandler = nil
        try? stdinHandle?.close()
        process = nil
        stdinHandle = nil
        stdoutPipe = nil
        stderrPipe = nil
    }

    func startSession(mode: LanguageMode) {
        sendJSON(["cmd": "start", "lang": mode.rawValue])
    }

    func pushAudio(_ pcmFloat32Data: Data) {
        let b64 = pcmFloat32Data.base64EncodedString()
        sendJSON(["cmd": "audio", "pcm": b64])
    }

    func finishSession() {
        sendJSON(["cmd": "stop"])
    }

    func cancelSession() {
        sendJSON(["cmd": "cancel"])
    }

    private func sendJSON(_ object: [String: Any]) {
        guard let handle = stdinHandle else { return }
        writeQueue.async {
            guard var data = try? JSONSerialization.data(withJSONObject: object) else { return }
            data.append(0x0A) // newline
            do {
                try handle.write(contentsOf: data)
            } catch {
                Self.log("stdin write error: \(error.localizedDescription)")
            }
        }
    }

    private func handleStdout(_ chunk: Data) {
        readBuffer.append(chunk)
        while let newlineIndex = readBuffer.firstIndex(of: 0x0A) {
            let lineData = readBuffer.subdata(in: readBuffer.startIndex..<newlineIndex)
            readBuffer.removeSubrange(readBuffer.startIndex...newlineIndex)
            guard !lineData.isEmpty,
                  let obj = try? JSONSerialization.jsonObject(with: lineData) as? [String: Any],
                  let type = obj["type"] as? String else {
                continue
            }

            DispatchQueue.main.async { [weak self] in
                guard let self = self else { return }
                switch type {
                case "ready":
                    self.ready = true
                    let loadMs = obj["loadMs"] as? Int ?? 0
                    let lastLang = obj["lastLang"] as? String ?? "en"
                    Self.log("engine ready in \(loadMs) ms (lastLang=\(lastLang))")
                    self.onReady?(loadMs, lastLang)
                case "partial":
                    let text = obj["text"] as? String ?? ""
                    let lang = obj["lang"] as? String ?? ""
                    self.onPartial?(text, lang)
                case "lang":
                    let lang = obj["lang"] as? String ?? ""
                    let conf = obj["confidence"] as? Double
                    self.onLangChanged?(lang, conf)
                case "final":
                    let text = obj["text"] as? String ?? ""
                    let lang = obj["lang"] as? String ?? ""
                    let durationSec = obj["durationSec"] as? Double ?? 0
                    let ms = obj["ms"] as? Int ?? 0
                    self.onFinal?(text, lang, durationSec, ms)
                case "error":
                    let msg = obj["message"] as? String ?? "Unknown engine error"
                    Self.log("engine error: \(msg)")
                    self.onError?(msg)
                default:
                    break
                }
            }
        }
    }
}
