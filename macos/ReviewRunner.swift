import AppKit
import Foundation

struct ReviewOptions {
    let manuscript: URL
    let destination: URL
    let apiKey: String
    var mode = "review"
}

enum ReviewRunner {
    static var resources: URL { Bundle.main.resourceURL! }

    static var environment: [String: String] {
        var env = ProcessInfo.processInfo.environment
        for key in env.keys.filter({ $0.hasPrefix("PYTHON") }) {
            env.removeValue(forKey: key)
        }
        let prefixes = ["/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
        env["PATH"] = (prefixes + [env["PATH"] ?? ""]).joined(separator: ":")
        return env
    }

    static func process(for options: ReviewOptions, log: FileHandle) -> Process {
        let process = Process()
        process.executableURL = resources.appendingPathComponent("Python/bin/python3.12")
        process.arguments = [
            "-I", "-B", resources.appendingPathComponent("run_review.py").path,
            options.manuscript.path, "--out", options.destination.path, "--verbose", "--section-comments", "--mode", options.mode,
        ]
        process.arguments! += [
            "--config", resources.appendingPathComponent("openai.yaml").path,
            "--allow-external",
        ]
        var env = environment
        env["OPENAI_API_KEY"] = options.apiKey
        process.environment = env
        process.standardOutput = log
        process.standardError = log
        return process
    }

    static func failureMessage(log: URL) -> String {
        let text = (try? String(contentsOf: log, encoding: .utf8)) ?? ""
        return text.split(whereSeparator: \.isNewline).last.map(String.init) ?? "Open the run log for details."
    }

    static func isDirectory(_ url: URL) -> Bool {
        (try? url.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) ?? false
    }

    static func accepts(_ url: URL) -> Bool {
        url.isFileURL && !isDirectory(url) && ["pdf", "docx"].contains(url.pathExtension.lowercased())
    }
}
