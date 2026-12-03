import CryptoKit
import CoreImage.CIFilterBuiltins
import SwiftUI
import UIKit

enum SnapshotError: Error { case invalid }

struct WatchCard {
    let chain: String, tip: String, root: String, account: String, balance: String, policy: String, fee: String
    let height: Int64, symbol: String, decimals: Int?
    var address: String { "sovereign:v1:\(chain):\(account)" }

    static func number(_ s: String) throws -> Int64 {
        guard s.range(of: #"\A(?:0|[1-9][0-9]{0,18})\z"#, options: .regularExpression) != nil,
              let n = Int64(s) else { throw SnapshotError.invalid }
        return n
    }

    init(text: String, pin: String) throws {
        let bytes = Data(text.utf8)
        guard bytes.count <= 2048, bytes.allSatisfy({ $0 < 128 }),
              SHA384.hash(data: bytes).map({ String(format: "%02x", $0) }).joined() == pin else {
            throw SnapshotError.invalid
        }
        let f = text.components(separatedBy: "\n")
        let commitment = #"\A[0-9a-f]{96}:[0-9a-f]{96}\z"#
        guard f.count == 12, f[0] == "sovereign.watch.account.v1",
              [f[1], f[3], f[4]].allSatisfy({ $0.range(of: commitment, options: .regularExpression) != nil }),
              f[5].range(of: #"\A[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}\z"#, options: .regularExpression) != nil else {
            throw SnapshotError.invalid
        }
        chain = f[1]; height = try Self.number(f[2]); tip = f[3]; root = f[4]
        account = f[5]; balance = f[6]; policy = f[8]; symbol = f[9]; fee = f[11]
        _ = try Self.number(fee)
        _ = try Self.number(balance)
        _ = try Self.number(f[7])
        guard height > 0, try Self.number(policy) > 0 else { throw SnapshotError.invalid }
        if symbol == "-" {
            guard f[10] == "-" else { throw SnapshotError.invalid }
            decimals = nil
        } else {
            guard symbol.range(of: #"\A[A-Z][A-Z0-9]{0,11}\z"#, options: .regularExpression) != nil else {
                throw SnapshotError.invalid
            }
            let scale = try Self.number(f[10])
            guard scale <= 18 else { throw SnapshotError.invalid }
            decimals = Int(scale)
        }
    }

    func proposal(recipient: String, amount: String) throws -> String {
        let prefix = "sovereign:v1:" + chain + ":"
        guard recipient.hasPrefix(prefix) else { throw SnapshotError.invalid }
        let to = String(recipient.dropFirst(prefix.count))
        let requested = try Self.number(amount), charge = try Self.number(fee), available = try Self.number(balance)
        guard to.range(of: #"\A[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}\z"#, options: .regularExpression) != nil,
              requested > 0, charge <= available, requested <= available - charge else { throw SnapshotError.invalid }
        let payload = ["actor":account,"amount":amount,"chain_id":chain,"fee":fee,"recipient":to,
                       "schema":"cryptogenesis.wallet.transfer-handoff.v1"]
        return String(decoding: try JSONSerialization.data(withJSONObject: payload, options: .sortedKeys), as: UTF8.self)
    }

    func formatted(baseUnits: String) -> String {
        guard let scale = decimals else { return "\(balance) \(baseUnits)" }
        guard scale > 0 else { return "\(balance) \(symbol)" }
        let digits = String(repeating: "0", count: max(0, scale + 1 - balance.count)) + balance
        return "\(digits.dropLast(scale)).\(digits.suffix(scale)) \(symbol)"
    }

    func receiveImage() -> UIImage? {
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(address.utf8)
        filter.correctionLevel = "M"
        guard let output = filter.outputImage,
              let image = CIContext().createCGImage(output, from: output.extent) else { return nil }
        return UIImage(cgImage: image)
    }
}

struct WatchScreen: View {
    @State private var packet = ""
    @State private var pin = ""
    @State private var failure = false
    @State private var card: WatchCard?
    @State private var recipient = ""
    @State private var amount = ""
    @State private var transferStatus = ""
    private enum Input: Hashable { case packet, pin, recipient, amount }
    @FocusState private var input: Input?
    private var french: Bool { Locale.preferredLanguages.first?.hasPrefix("fr") == true }
    private func t(_ en: String, _ fr: String) -> String { french ? fr : en }

    private func paste(_ value: Binding<String>, id: String, label: String) -> some View {
        PasteButton(payloadType: String.self) { values in
            if let pasted = values.first { value.wrappedValue = pasted; input = nil }
        }.labelStyle(.iconOnly).accessibilityLabel(label).accessibilityIdentifier(id)
    }

    var body: some View {
        NavigationView {
            Form {
                Section(t("Verify a public snapshot","Vérifier un relevé public")) {
                    Text(t("Paste the public snapshot and the SHA-384 fingerprint received separately from the verified wallet.",
                           "Collez le relevé public et l’empreinte SHA-384 reçue séparément du portefeuille vérifié."))
                    HStack(alignment: .top) {
                        TextEditor(text: $packet).frame(height: 100)
                            .accessibilityLabel(t("Public snapshot","Relevé public"))
                            .accessibilityIdentifier("snapshot.packet").focused($input, equals: .packet)
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                        paste($packet, id: "snapshot.pastePacket", label: t("Paste public snapshot", "Coller le relevé public"))
                    }
                    HStack {
                        TextField(t("Trusted fingerprint","Empreinte de confiance"), text: $pin)
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                            .accessibilityIdentifier("snapshot.pin").focused($input, equals: .pin)
                        paste($pin, id: "snapshot.pastePin", label: t("Paste trusted fingerprint", "Coller l’empreinte de confiance"))
                    }
                    Button(t("Verify snapshot","Vérifier le relevé")) { input = nil; verify(packet, pin) }
                        .accessibilityIdentifier("snapshot.verify")
                    if failure {
                        Text(t("Verification failed. Check the snapshot, fingerprint and certified height.",
                               "Échec de la vérification. Vérifiez le relevé, l’empreinte et la hauteur certifiée."))
                            .accessibilityIdentifier("snapshot.failure")
                    }
                }
                if let card {
                    Section(card.account) {
                        Text(card.formatted(baseUnits: t("base units","unités de base"))).font(.title2).accessibilityIdentifier("snapshot.balance")
                        Text(t("Verified snapshot at block ","Relevé vérifié au bloc ") + String(card.height)).accessibilityIdentifier("snapshot.height")
                        Text(t("Policy version ","Version de la politique ") + card.policy)
                    }
                    Section(t("Prepare a transfer","Préparer un virement")) {
                        Text(t("Native fee (base units): ","Frais natifs (unités de base) : ") + card.fee)
                        HStack {
                            TextField(t("Full receiving address","Adresse de réception complète"), text: $recipient)
                                .textInputAutocapitalization(.never).autocorrectionDisabled()
                                .accessibilityIdentifier("proposal.recipient").focused($input, equals: .recipient)
                            paste($recipient, id: "proposal.pasteRecipient", label: t("Paste receiving address", "Coller l’adresse de réception"))
                        }
                        HStack {
                            TextField(t("Amount in base units","Montant en unités de base"), text: $amount).keyboardType(.numberPad)
                                .accessibilityIdentifier("proposal.amount").focused($input, equals: .amount)
                            paste($amount, id: "proposal.pasteAmount", label: t("Paste amount", "Coller le montant"))
                        }
                        Button(t("Copy unsigned wallet proposal","Copier la proposition non signée")) {
                            do {
                                UIPasteboard.general.string = try card.proposal(recipient: recipient, amount: amount)
                                transferStatus = t("Copied. Review and sign in your native wallet.","Proposition copiée. Vérifiez-la et signez-la dans le portefeuille natif.")
                            } catch { transferStatus = t("Check the address, balance and fee.","Vérifiez l’adresse, le solde et les frais.") }
                        }
                        .accessibilityIdentifier("proposal.copy")
                        if !transferStatus.isEmpty { Text(transferStatus).accessibilityIdentifier("proposal.status") }
                    }
                    Section(t("Receive","Recevoir")) {
                        if let image = card.receiveImage() {
                            Image(uiImage: image).interpolation(.none).resizable().scaledToFit().padding(22)
                                .background(Color.white).accessibilityLabel(t("Receiving address QR code","Code QR de réception"))
                        }
                        Text(card.address).font(.caption.monospaced()).textSelection(.enabled)
                            .accessibilityIdentifier("receive.address")
                        Button(t("Copy receiving address","Copier l’adresse de réception")) {
                            UIPasteboard.general.string = card.address
                        }
                    }
                }
            }.navigationTitle(t("Native account","Compte natif"))
                .toolbar {
                    ToolbarItemGroup(placement: .keyboard) {
                        Spacer()
                        Button(t("Done", "Terminer")) { input = nil }.accessibilityIdentifier("editor.done")
                    }
                }
        }.onAppear {
            let defaults = UserDefaults.standard
            if let old = defaults.string(forKey: "packet"), let proof = defaults.string(forKey: "pin") {
                verify(old, proof)
            }
        }
    }

    private func verify(_ raw: String, _ fingerprint: String) {
        card = nil; failure = false; transferStatus = ""
        do {
            let clean = fingerprint.trimmingCharacters(in: .whitespacesAndNewlines)
            let checked = try WatchCard(text: raw, pin: clean)
            let db = UserDefaults.standard
            let key = "head." + checked.chain
            if let floor = db.dictionary(forKey: key) {
                guard let h = floor["height"] as? String, let height = Int64(h), checked.height >= height,
                      checked.height != height || (floor["tip"] as? String == checked.tip && floor["root"] as? String == checked.root)
                else { throw SnapshotError.invalid }
            }
            db.set(["height":String(checked.height), "tip":checked.tip, "root":checked.root], forKey:key)
            db.set(raw, forKey:"packet"); db.set(clean, forKey:"pin")
            card = checked
        } catch { failure = true }
    }
}

@main struct SovereignWatch: App {
    var body: some Scene { WindowGroup { WatchScreen() } }
}
