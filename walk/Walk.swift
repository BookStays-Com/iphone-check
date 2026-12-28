import UIKit
import XCTest

/// Walks through the live site in Safari the way a person does: a finger on the glass, the phone's own keyboard, and what VoiceOver would read out to find things by.
/// It never presses Pay and never types a card number. Pictures and notes land in OUT.
@MainActor
final class Walk: XCTestCase {
    lazy var safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    let setting = ProcessInfo.processInfo.environment
    var part = "", pictures = 0, bad: [String] = []
    let began = Date()
    /// Two nights far enough out that rooms are for sale.
    let trip = "?in=2027-02-16&out=2027-02-18&guests=2"

    // MARK: What it found

    func write(_ text: String, to name: String) {
        let url = URL(fileURLWithPath: (setting["OUT"] ?? NSTemporaryDirectory()) + "/" + name)
        if let file = try? FileHandle(forWritingTo: url) { file.seekToEndOfFile(); file.write(Data(text.utf8)); try? file.close() } else { try? Data(text.utf8).write(to: url) }
    }
    func note(_ text: String) {
        write(String(format: "%4.0fs %@\n", Date().timeIntervalSince(began), text), to: part + ".txt")
    }
    func must(_ ok: Bool, _ what: String, _ more: String = "") {
        note((ok ? "ok    " : "BAD   ") + what + (more.isEmpty ? "" : ": " + more))
        if !ok { bad.append(what); tree("bad-\(bad.count)") }
    }
    func picture(_ name: String) {
        pictures += 1
        let file = String(format: "%@-%02d-%@.jpg", part, pictures, name)
        try? XCUIScreen.main.screenshot().image.jpegData(compressionQuality: 0.6)?.write(to: URL(fileURLWithPath: (setting["OUT"] ?? NSTemporaryDirectory()) + "/" + file))
        note("picture " + file)
    }
    /// Everything Safari says is on the screen, for finding out why something wasn't found.
    func tree(_ name: String) { write(safari.debugDescription, to: part + "-" + name + ".tree") }

    // MARK: Finding and pressing

    func name(_ thing: XCUIElement) -> String { (try? thing.snapshot())?.label ?? "nothing" }

    func go(_ path: String, on site: String? = nil) {
        XCUIDevice.shared.system.open(URL(string: (site ?? setting["SITE"] ?? "https://www.goodvacancy.com") + path)!)
        _ = safari.wait(for: .runningForeground, timeout: 60)
        pause(3)
    }
    func pause(_ seconds: TimeInterval) { Thread.sleep(forTimeInterval: seconds) }
    func find(_ kind: XCUIElement.ElementType, _ format: String, _ words: String) -> XCUIElement {
        safari.descendants(matching: kind).matching(NSPredicate(format: "label " + format + " %@", words)).firstMatch
    }
    /// A button that opens something, or that stays pressed, isn't a "button" to the phone but an "other". So this takes anything that isn't plain text, a picture or a box to type in.
    func button(_ words: String) -> XCUIElement {
        let not = [XCUIElement.ElementType.staticText, .image, .webView, .textField].map { NSNumber(value: $0.rawValue) }
        return safari.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH %@ AND NOT (elementType IN %@)", words, not)).firstMatch
    }
    /// Where it is, or nothing when it has just gone. Asking the thing itself then ends the whole walk.
    func box(_ thing: XCUIElement) -> CGRect? { (try? thing.snapshot())?.frame }
    func at(_ x: CGFloat, _ y: CGFloat) -> XCUICoordinate { safari.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: x, dy: y)) }
    func drag(_ x1: CGFloat, _ y1: CGFloat, _ x2: CGFloat, _ y2: CGFloat, fast: Bool = false) {
        at(x1, y1).press(forDuration: 0.05, thenDragTo: at(x2, y2), withVelocity: fast ? .fast : .default, thenHoldForDuration: fast ? 0 : 0.15)
    }
    var wide: CGFloat { safari.frame.width }
    var tall: CGFloat { safari.frame.height }
    /// The lowest spot a finger can press: above the keyboard when it's up, above Safari's own bar when it isn't.
    var floor: CGFloat { let keys = safari.keyboards.firstMatch; return keys.exists && keys.frame.minY > 100 ? keys.frame.minY - 70 : tall - 120 }
    /// Moves the page with a finger until the thing is in reach, and answers where it is.
    func reach(_ thing: XCUIElement) -> CGPoint? {
        for _ in 0..<14 {
            guard let y = box(thing)?.midY else { return nil }
            let low = floor
            if y > 120 && y < low { break }
            let by = max(-low * 0.5, min(low * 0.5, y - (low + 120) / 2)), middle = (low + 120) / 2
            drag(wide * 0.5, middle + by / 2, wide * 0.5, middle - by / 2)
            pause(0.4)
        }
        return box(thing).map { CGPoint(x: $0.midX, y: $0.midY) }
    }
    @discardableResult
    func press(_ thing: XCUIElement, _ what: String, wait: TimeInterval = 30) -> Bool {
        guard thing.waitForExistence(timeout: wait) else { must(false, "\(what) is there"); tree("missing-\(pictures)"); picture("missing"); return false }
        // The one button nobody may press here.
        guard let label = (try? thing.snapshot())?.label.lowercased() else { must(false, "\(what) stays there"); return false }
        guard label == "continue to payment" || !(label.contains("pay") || label.contains("place order") || label.contains("book now")) else { must(false, "\(what) looks like the pay button, so it wasn't pressed", label); return false }
        guard let spot = reach(thing) else { must(false, "\(what) stays there"); return false }
        at(spot.x, spot.y).tap()
        return true
    }
    func start(_ name: String) {
        part = name; continueAfterFailure = true
        // The site's own switch, so these visits don't end up in its numbers.
        go("/privacy#choices")
        let on = button("Stop tracking my visits"), off = button("Count my visits again")
        // The phone remembers it from the walk before. And a tap before the page has woken up does nothing.
        for _ in 0..<6 where !off.waitForExistence(timeout: 10) { if on.exists, let spot = reach(on) { at(spot.x, spot.y).tap() } }
        must(off.exists, "this visit isn't counted")
    }
    func finish() { note(bad.isEmpty ? "Nothing found by machine. Now look at the pictures." : "\(bad.count) things need a look."); XCTAssert(bad.isEmpty, bad.joined(separator: "; ")) }

    /// Safari's little menu (Copy, Look Up) over a word that got selected.
    var selected: Int { safari.menuItems.count + safari.descendants(matching: .any).matching(NSPredicate(format: "label IN %@", ["Copy", "Look Up", "Select All"])).count }

    /// Safari's own list of open tabs took over: there's no page on the screen then.
    var tabs: Bool { !safari.webViews.firstMatch.exists }

    // MARK: The walks

    /// A small page of its own (try/index.html), to see what Safari does with something before it's on the site.
    func testTry() {
        part = "try"; continueAfterFailure = true; go("/", on: "http://localhost:8000")
        must(button("Hold on").waitForExistence(timeout: 60), "the page is there"); pause(2); picture("page")
        // Two fingers apart, then together, in the photo alone and over the whole page. Safari must not answer with its own list of tabs.
        for which in ["four", "nine", "ten"] { for place in ["Area", "Page"] {
            go("/", on: "http://localhost:8000"); _ = button("Hold on").waitForExistence(timeout: 30); pause(2)
            press(button("Open " + which), which); pause(1); press(button("Go on to " + which), "the photo"); pause(1.5)
            let area = find(.any, "BEGINSWITH", "Area " + which), target = place == "Area" && area.exists ? area : safari.webViews.firstMatch
            note("\(which) \(place): the target is at \(box(target).map { "\($0)" } ?? "nowhere")"); if !target.exists { must(false, "it's there"); continue }
            target.pinch(withScale: 2, velocity: 2); pause(1.5); note("after apart: tabs \(tabs), " + name(find(.staticText, "CONTAINS", "x, page")))
            if tabs { picture("apart-\(which)-\(place)"); continue }
            target.pinch(withScale: 0.3, velocity: -3); pause(2); must(!tabs, "\(which) \(place): together doesn't open Safari's tabs"); note("after together: " + name(find(.staticText, "CONTAINS", "x, page"))); picture("together-\(which)-\(place)")
            go("/", on: "http://localhost:8000"); _ = button("Hold on").waitForExistence(timeout: 30); pause(1); note(name(find(.staticText, "BEGINSWITH", "Last:")))
        } }
        picture("after"); finish()
    }

    func testFront() {
        start("front"); go("/")
        must(button("Find rooms").waitForExistence(timeout: 40), "the front page is there"); picture("front")
        // Some people press slowly. Safari then selects a word in a button, unless the page says its words aren't for selecting.
        if let spot = reach(button("Where to?")) {
            at(spot.x, spot.y).press(forDuration: 0.9); pause(1); picture("slow-press"); let menu = selected
            must(menu == 0, "a slow press on Where to? selects nothing", menu == 0 ? "" : "Copy and Look Up came up"); note("a slow press opens the search: \(button("Close").exists)")
        } else { must(false, "Where to? is there") }
        go("/")
        press(button("Where to?"), "Where to?")
        let keys = safari.keyboards.firstMatch.waitForExistence(timeout: 8); must(keys, "the keyboard comes up by itself"); pause(1); picture("where")
        if keys { safari.typeText("Nashville") }
        pause(2); picture("places")
        press(safari.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Nashville' AND label CONTAINS 'Tennessee'")).firstMatch, "Nashville in the list")
        let done = button("Done"); must(done.waitForExistence(timeout: 15), "the calendar opens"); pause(1); picture("dates")
        drag(wide / 2, tall * 0.65, wide / 2, tall * 0.4); pause(1); picture("dates-moved")
        press(done, "Done"); pause(1); picture("filled")
        press(button("Find rooms"), "Find rooms"); pause(0.6); picture("searching")
        let asked = Date(), found = find(.link, "BEGINSWITH", "See rooms").waitForExistence(timeout: 60)
        must(found, "hotels come up", String(format: "after %.0f seconds", Date().timeIntervalSince(asked))); pause(2); picture("list")
        drag(wide / 2, tall * 0.75, wide / 2, tall * 0.25); pause(1); picture("list-scrolled")
        drag(wide / 2, tall * 0.35, wide / 2, tall * 0.7); pause(1); picture("list-scrolled-back")
        finish()
    }

    func testPhotos() {
        start("photos"); go("/hotels/scottsdale-az" + trip)
        press(find(.link, "BEGINSWITH", "See rooms"), "the first hotel", wait: 60)
        let first = button("The McCormick Scottsdale, photo 1 of"), any = find(.button, "CONTAINS", ", photo 1 of")
        must(first.waitForExistence(timeout: 30) || any.exists, "the hotel page is there"); pause(3); picture("hotel")
        // A swipe through the photos on the page, then a tap on one.
        let strip = box(any) ?? CGRect(x: 20, y: 260, width: wide - 40, height: 190), second = find(.button, "CONTAINS", ", photo 2 of")
        drag(strip.minX + strip.width * 0.85, strip.midY, strip.minX + strip.width * 0.15, strip.midY, fast: true); pause(1.5)
        must((box(second)?.midX).map { $0 > 0 && $0 < wide } ?? false, "a swipe goes to the next photo on the page"); picture("swiped")
        let sets = safari.descendants(matching: .any).matching(NSPredicate(format: "label MATCHES 'Hotel [0-9]+'")).firstMatch
        at(wide * 0.4, strip.midY).tap()
        must(sets.waitForExistence(timeout: 20), "a tap opens all the photos"); pause(2); picture("all-photos")
        at(wide * 0.5, tall * 0.62).tap()
        let out = button("Zoom out"), near = button("Zoom in")
        must(out.waitForExistence(timeout: 20), "a tap on one opens it big, zoomed in"); pause(2); picture("big")
        drag(wide * 0.7, tall * 0.5, wide * 0.3, tall * 0.5); pause(1); picture("big-moved")
        at(wide * 0.5, tall * 0.5).tap(); must(near.waitForExistence(timeout: 10), "a tap shows the whole photo again"); pause(1); picture("whole")
        drag(wide * 0.85, tall * 0.5, wide * 0.15, tall * 0.5, fast: true); pause(1.5); picture("next")
        at(wide * 0.5, tall * 0.5).tap(); must(out.waitForExistence(timeout: 10), "a tap on that one zooms in"); pause(1); picture("next-zoomed")
        press(button("Close"), "the cross on the big photo"); pause(1.5); must(sets.exists && !out.exists && !near.exists, "it goes back to all the photos"); picture("closed")
        press(button("Close"), "the cross on all the photos"); pause(1.5); must(any.exists, "and that goes back to the hotel")
        let was = box(any)?.minY ?? 0; drag(wide / 2, tall * 0.75, wide / 2, tall * 0.4); pause(1); must(abs((box(any)?.minY ?? -999) - was) > 50, "the page can be scrolled again"); picture("hotel-after")
        // Last, because it can leave the walk stuck: two fingers on a big photo. The photo grows and the cross stays where it is.
        go("/hotels/scottsdale-az" + trip); press(find(.link, "BEGINSWITH", "See rooms"), "the first hotel again", wait: 60); _ = any.waitForExistence(timeout: 30); pause(3)
        for _ in 0..<3 where !sets.exists { at(wide * 0.4, strip.midY).tap(); _ = sets.waitForExistence(timeout: 10) }
        pause(1.5)
        for _ in 0..<3 where !out.exists { at(wide * 0.5, tall * 0.62).tap(); _ = out.waitForExistence(timeout: 10) }
        must(out.exists, "a photo is open for the pinch"); pause(1); at(wide * 0.5, tall * 0.5).tap(); must(near.waitForExistence(timeout: 10), "and shown whole"); pause(1); picture("pinch-before")
        let web = safari.webViews.firstMatch, cross = { self.box(self.button("Close")).map { "\($0)" } ?? "nowhere" }
        let inSight = { self.box(self.button("Close")).map { $0.minX > 0 && $0.maxX <= self.wide && $0.minY > 0 && $0.maxY < self.tall } ?? false }
        note("before the pinch the cross is at " + cross()); web.pinch(withScale: 2, velocity: 2); pause(1.5); picture("pinched-open"); note("after it, at " + cross())
        must(inSight(), "the cross stays in sight after a pinch"); must(out.exists, "the pinch made the photo bigger")
        drag(wide * 0.5, tall * 0.35, wide * 0.5, tall * 0.7); pause(1); picture("pinched-dragged"); must(inSight(), "and after a drag")
        // Inside the photo: over the whole page one finger can land on Safari's own bar.
        let rows = safari.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Photos of'")), row = rows.element(boundBy: max(0, rows.count - 1))
        note("the photo's own place is " + (box(row).map { "\($0)" } ?? "nowhere")); (row.exists ? row : web).pinch(withScale: 0.3, velocity: -3); pause(1.5); picture("pinched-shut"); must(!tabs, "a pinch shut doesn't open Safari's tabs"); note("shown whole: \(near.exists)")
        if tabs { go("/hotels/scottsdale-az" + trip); press(find(.link, "BEGINSWITH", "See rooms"), "the first hotel once more", wait: 60); _ = any.waitForExistence(timeout: 30); pause(3); for _ in 0..<3 where !sets.exists { at(wide * 0.4, strip.midY).tap(); _ = sets.waitForExistence(timeout: 10) } } else {
        press(button("Close"), "the cross after the pinch"); pause(1.5); must(sets.exists && !out.exists && !near.exists, "and it goes back to all the photos") }
        // In the list the whole page grows. The cross may slide off, but a few drags have to bring it back.
        web.pinch(withScale: 2, velocity: 2); pause(1.5); picture("list-pinched"); note("in the list, after a pinch the cross is at " + cross())
        // Down first, then to the side: Safari moves the page one way at a time.
        for i in 1...4 where !inSight() { if i % 2 == 1 { drag(wide * 0.5, tall * 0.35, wide * 0.5, tall * 0.7) } else { drag(wide * 0.85, tall * 0.5, wide * 0.15, tall * 0.5) }; pause(1); note("after drag \(i) it's at " + cross()) }
        picture("list-dragged"); must(inSight(), "the cross on all the photos comes back")
        if inSight(), let spot = box(button("Close")) { at(spot.midX, spot.midY).tap(); pause(1.5); must(!sets.exists, "and it closes the list"); picture("list-closed") }
        finish()
    }

    func testPay() {
        start("pay")
        var held = false
        // If one room's seller says no, the next hotel gets a try.
        for hotel in 0..<3 where !held {
            go("/hotels/scottsdale-az" + trip)
            guard press(safari.links.matching(NSPredicate(format: "label BEGINSWITH 'See rooms'")).element(boundBy: hotel), "hotel \(hotel + 1)", wait: 60) else { continue }
            guard press(button("See rates"), "See rates", wait: 60) else { continue }
            let review = button("Review my stay"); guard review.waitForExistence(timeout: 20) else { must(false, "the rates open"); picture("no-rates"); continue }
            pause(1.5); picture("rates"); press(review, "Review my stay")
            let on = button("Continue "); guard on.waitForExistence(timeout: 60) else { note("hotel \(hotel + 1) held no room"); picture("no-room"); continue }
            pause(1.5); picture("review"); note("goes on with: " + ((try? on.snapshot())?.label ?? "")); press(on, "Continue")
            held = find(.textField, "BEGINSWITH", "First name").waitForExistence(timeout: 60)
        }
        must(held, "a room is held and the details page is there"); guard held else { tree("details"); return finish() }
        pause(2); picture("details")
        for (name, words) in [("First name", "Test"), ("Last name", "Guest"), ("Email for your confirmation", "support@goodvacancy.com"), ("Phone for the hotel", "6025550134")] {
            let field = find(.textField, "BEGINSWITH", name)
            guard press(field, name) else { continue }
            must(safari.keyboards.firstMatch.waitForExistence(timeout: 8), "\(name): the keyboard comes up"); pause(0.8); picture("typing-" + name.prefix(5).trimmingCharacters(in: .whitespaces).lowercased())
            safari.typeText(words); pause(0.5)
            let has = (try? field.snapshot())?.value as? String ?? ""; must(has.filter(\.isLetterOrDigit).contains(words.filter(\.isLetterOrDigit)), "\(name) holds what was typed", has)
        }
        let agree = safari.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'I agree to the'")).firstMatch
        if agree.waitForExistence(timeout: 10) { if let spot = reach(agree), let place = box(agree) { at(place.minX + 12, spot.y).tap() }; pause(1); note("the box after a tap: \((try? agree.snapshot())?.value ?? "")") } else { must(false, "the box to agree is there"); tree("agree") }
        picture("filled"); press(button("Continue to payment"), "Continue to payment")
        let pay = button("Book and pay"), card = safari.textFields.matching(NSPredicate(format: "label CONTAINS[c] 'card number'")).firstMatch
        let there = pay.waitForExistence(timeout: 90); must(there, "the payment screen is there"); pause(5); picture("payment"); tree("payment")
        guard there else { return finish() }
        for i in 1...3 { drag(wide / 2, tall * 0.7, wide / 2, tall * 0.35); pause(1); picture("payment-\(i)") }
        // Only a finger in the box, to see what Safari does with the keyboard. Nothing is typed.
        if card.exists { press(card, "the card number"); must(safari.keyboards.firstMatch.waitForExistence(timeout: 8), "the keyboard comes up for the card number"); pause(1); picture("payment-card") } else { note("no card number box in sight") }
        must(pay.exists, "the pay button is there. It is not pressed", (try? pay.snapshot())?.label ?? "")
        finish()
    }
}

private extension Character { var isLetterOrDigit: Bool { isLetter || isNumber } }
