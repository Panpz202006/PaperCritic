import AppKit
import SwiftUI

struct PaperCriticApp: App {
    var body: some Scene {
        WindowGroup("PaperCritic") {
            ReviewView().frame(minWidth: 560, minHeight: 450)
        }
        .windowResizability(.contentMinSize)
    }
}

@main
enum Bootstrap {
    static func main() {
        let args = CommandLine.arguments
        if args.count == 4, args[1] == "--smoke-test" {
            let output = URL(fileURLWithPath: args[3], isDirectory: true)
            let log = output.deletingLastPathComponent().appendingPathComponent(output.lastPathComponent + ".log")
            do {
                try FileManager.default.createDirectory(at: output.deletingLastPathComponent(), withIntermediateDirectories: true)
                try Data().write(to: log)
                let handle = try FileHandle(forWritingTo: log)
                defer { try? handle.close() }
                let process = ReviewRunner.process(for: ReviewOptions(
                    manuscript: URL(fileURLWithPath: args[2]), destination: output,
                    apiKey: ProcessInfo.processInfo.environment["OPENAI_API_KEY"] ?? ""
                ), log: handle)
                try process.run()
                process.waitUntilExit()
                if process.terminationStatus != 0 {
                    fputs(ReviewRunner.failureMessage(log: log) + "\n", stderr)
                }
                exit(process.terminationStatus)
            } catch {
                fputs(error.localizedDescription + "\n", stderr)
                exit(1)
            }
        }
        PaperCriticApp.main()
    }
}

struct ReviewView: View {
    @State private var manuscript: URL?
    @State private var apiKey = ProcessInfo.processInfo.environment["OPENAI_API_KEY"] ?? ""
    @State private var confirmReview = false
    @State private var mode = "review"
    @State private var destination = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("PaperCritic Reviews", isDirectory: true)
    @State private var isRunning = false
    @State private var isTargeted = false
    @State private var result: URL?
    @State private var runLog: URL?
    @State private var error: String?
    @State private var showOptions = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 19) {
                VStack(alignment: .leading, spacing: 6) {
                    Text("PaperCritic").font(.largeTitle.weight(.semibold))
                    Text("Scientific manuscript review").foregroundStyle(.secondary)
                }
                input
                SecureField("OpenAI API key", text: $apiKey)
                    .textFieldStyle(.roundedBorder)
                    .disabled(isRunning)
                Picker("Work mode", selection: $mode) {
                    Text("Review").tag("review")
                    Text("Suggest Rewrites").tag("rewrite")
                    Text("Both").tag("review-rewrite")
                }
                .pickerStyle(.segmented)
                .disabled(isRunning)
                options
                HStack(spacing: 12) {
                    Button("Review with OpenAI") { confirmReview = true }
                        .buttonStyle(.borderedProminent)
                        .keyboardShortcut(.defaultAction)
                        .disabled(manuscript == nil || apiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || isRunning)
                    if isRunning {
                        ProgressView().controlSize(.small).accessibilityLabel("Review in progress")
                        Text("Reviewing manuscript…").foregroundStyle(.secondary)
                    }
                    Spacer()
                }
                if let error {
                    Text(error).foregroundStyle(.red).textSelection(.enabled)
                }
                if let result {
                    resultButtons(result)
                }
                if let runLog, error != nil {
                    Button("Open Run Log") { NSWorkspace.shared.open(runLog) }
                }
            }
            .padding(26)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .confirmationDialog("Send manuscript text to OpenAI?", isPresented: $confirmReview, titleVisibility: .visible) {
            Button("Send and Review", action: start)
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("PaperCritic sends the extracted text of this draft to the OpenAI API for review. API usage charges may apply.")
        }
    }

    private var input: some View {
        VStack(spacing: 9) {
            Image(systemName: manuscript == nil ? "doc.badge.plus" : "doc.text")
                .font(.system(size: 28)).foregroundStyle(Color.accentColor)
            Text(manuscript?.lastPathComponent ?? "Drop a manuscript here")
                .font(.headline).lineLimit(1).truncationMode(.middle)
            Text(manuscript?.deletingLastPathComponent().path ?? "Word (.docx) or text-searchable PDF")
                .foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
            Button("Choose Manuscript…") { chooseManuscript() }.disabled(isRunning)
        }
        .padding(18)
        .frame(maxWidth: .infinity)
        .background(isTargeted ? Color.accentColor.opacity(0.12) : Color.secondary.opacity(0.07))
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(
            isTargeted ? Color.accentColor : Color.secondary.opacity(0.28),
            style: StrokeStyle(lineWidth: 1, dash: [5, 4])
        ))
        .dropDestination(for: URL.self) { items, _ in
            guard !isRunning, let first = items.first else { return false }
            return select(first)
        } isTargeted: { isTargeted = $0 }
    }

    private var options: some View {
        DisclosureGroup("Review Options", isExpanded: $showOptions) {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Text(destination.path).lineLimit(1).truncationMode(.middle)
                    Spacer()
                    Button("Change Output Folder…") { chooseDestination() }
                }
            }
            .padding(.top, 9)
            .disabled(isRunning)
        }
    }

    private func resultButtons(_ folder: URL) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Review ready").font(.headline)
            HStack {
                artifact("Open Annotated Document", "annotated.docx", in: folder)
                artifact("Open Annotated Document", "annotated_original.pdf", in: folder)
                Spacer()
                Button("Open Output Folder") { NSWorkspace.shared.open(folder) }
            }
        }
    }

    @ViewBuilder
    private func artifact(_ title: String, _ name: String, in folder: URL) -> some View {
        let file = folder.appendingPathComponent(name)
        if FileManager.default.fileExists(atPath: file.path) {
            Button(title) { NSWorkspace.shared.open(file) }
        }
    }

    private func chooseManuscript() {
        let panel = NSOpenPanel()
        panel.message = "Choose a Word (.docx) document or a text-searchable PDF."
        panel.canChooseDirectories = false
        panel.canChooseFiles = true
        present(panel) { url in
            _ = select(url)
        }
    }

    private func select(_ url: URL) -> Bool {
        guard ReviewRunner.accepts(url) else {
            error = "Choose a Word (.docx) document or a PDF."
            return false
        }
        manuscript = url
        result = nil
        runLog = nil
        error = nil
        return true
    }

    private func chooseDestination() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = true
        present(panel) { destination = $0 }
    }

    private func present(_ panel: NSOpenPanel, onSelection: @escaping (URL) -> Void) {
        let completion: (NSApplication.ModalResponse) -> Void = { response in
            if response == .OK, let url = panel.url {
                onSelection(url)
            }
        }
        if let window = NSApp.keyWindow {
            panel.beginSheetModal(for: window, completionHandler: completion)
        } else {
            panel.begin(completionHandler: completion)
        }
    }

    private func start() {
        guard let manuscript, !isRunning else { return }
        error = nil
        result = nil
        runLog = nil
        let name = ReviewRunner.isDirectory(manuscript) ? manuscript.lastPathComponent : manuscript.deletingPathExtension().lastPathComponent
        let suffix = UUID().uuidString.prefix(8).lowercased()
        let folder = destination.appendingPathComponent("\(name.prefix(100)) Review \(suffix)", isDirectory: true)
        let options = ReviewOptions(manuscript: manuscript, destination: folder, apiKey: apiKey.trimmingCharacters(in: .whitespacesAndNewlines), mode: mode)
        do {
            try FileManager.default.createDirectory(at: destination, withIntermediateDirectories: true)
            let logDirectory = try FileManager.default.url(
                for: .cachesDirectory, in: .userDomainMask, appropriateFor: nil, create: true
            ).appendingPathComponent("PaperCritic/Logs", isDirectory: true)
            try FileManager.default.createDirectory(at: logDirectory, withIntermediateDirectories: true)
            let log = logDirectory.appendingPathComponent("\(suffix).log")
            try Data().write(to: log)
            runLog = log
            let handle = try FileHandle(forWritingTo: log)
            let process = ReviewRunner.process(for: options, log: handle)
            process.terminationHandler = { completed in
                let status = completed.terminationReason == .exit ? completed.terminationStatus : -1
                try? handle.close()
                DispatchQueue.main.async {
                    isRunning = false
                    switch status {
                    case 0:
                        result = folder
                    default:
                        error = ReviewRunner.failureMessage(log: log)
                    }
                }
            }
            isRunning = true
            do {
                try process.run()
            } catch {
                try? handle.close()
                throw error
            }
        } catch {
            isRunning = false
            self.error = error.localizedDescription
        }
    }
}
