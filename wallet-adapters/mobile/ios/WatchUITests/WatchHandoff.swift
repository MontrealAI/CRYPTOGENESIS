import Foundation
import UIKit
import XCTest

final class WatchHandoff: XCTestCase {
    private struct Fixture: Decodable {
        let watch: String
        let fingerprint: String
        let balance: String
        let recipient_address: String
        let receive_address: String
    }

    private func reveal(_ element: XCUIElement, in app: XCUIApplication) {
        let visible = app.frame.insetBy(dx: 4, dy: 72)
        func reachable() -> Bool {
            guard element.exists, element.isHittable else { return false }
            let box = element.frame
            return visible.contains(CGPoint(x: box.midX, y: box.midY))
        }
        for _ in 0..<5 {
            if reachable() { return }
            app.swipeUp()
        }
        for _ in 0..<5 {
            if reachable() { return }
            app.swipeDown()
        }
        XCTAssertTrue(reachable(), "Control remains off screen: " + element.debugDescription + "\n" + app.debugDescription)
    }

    private func paste(_ text: String, using identifier: String, into field: XCUIElement, in app: XCUIApplication) {
        UIPasteboard.general.string = text
        let button = app.descendants(matching: .any).matching(identifier: identifier).firstMatch
        reveal(button, in: app)
        let enabled = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true"), object: button)
        XCTAssertEqual(XCTWaiter.wait(for: [enabled], timeout: 7), .completed, "The native Paste control did not enable")
        button.tap()
        let exact = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == %@", text), object: field)
        XCTAssertEqual(XCTWaiter.wait(for: [exact], timeout: 7), .completed, "The native field did not receive the exact public input")
    }

    func testWatchAndUnsignedHandoff() throws {
        continueAfterFailure = false
        let url = try XCTUnwrap(Bundle(for: WatchHandoff.self).url(forResource: "public-watch", withExtension: "json"))
        let f = try JSONDecoder().decode(Fixture.self, from: Data(contentsOf: url))
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US"]
        app.launch()

        // An ordinary launch leaves account actions unavailable until the public data is verified.
        let verify = app.buttons["snapshot.verify"]
        XCTAssertTrue(verify.waitForExistence(timeout: 15))
        verify.tap()
        XCTAssertTrue(app.staticTexts["snapshot.failure"].exists)
        let pin = app.descendants(matching: .any).matching(identifier: "snapshot.pin").firstMatch
        paste(f.fingerprint, using: "snapshot.pastePin", into: pin, in: app)
        let packet = app.textViews["snapshot.packet"]
        paste(f.watch, using: "snapshot.pastePacket", into: packet, in: app)
        reveal(verify, in: app); verify.tap()
        let balance = app.staticTexts["snapshot.balance"]
        XCTAssertTrue(balance.waitForExistence(timeout: 10))
        XCTAssertEqual(balance.label, f.balance + " base units")
        XCTAssertFalse(app.staticTexts["snapshot.failure"].exists)

        app.terminate(); app.launch()
        XCTAssertTrue(balance.waitForExistence(timeout: 10))
        let address = app.staticTexts["receive.address"]
        reveal(address, in: app)
        XCTAssertEqual(address.label, f.receive_address)
        let observedAddress = XCTAttachment(string: address.label)
        observedAddress.name = "Receiving address displayed by the native SwiftUI application"
        observedAddress.lifetime = .keepAlways
        add(observedAddress)
        app.terminate(); app.launch()
        let recipient = app.textFields["proposal.recipient"]
        paste(f.recipient_address, using: "proposal.pasteRecipient", into: recipient, in: app)
        let amount = app.textFields["proposal.amount"]
        paste("1", using: "proposal.pasteAmount", into: amount, in: app)
        let copy = app.buttons["proposal.copy"]
        reveal(copy, in: app); copy.tap()
        XCTAssertEqual(app.staticTexts["proposal.status"].label, "Copied. Review and sign in your native wallet.")
        let capture = XCTAttachment(screenshot: app.screenshot())
        capture.name = "Native watch-only unsigned handoff"
        capture.lifetime = .keepAlways
        add(capture)
        // The host reads the actual simulator pasteboard and compares every unsigned field.
    }
}
