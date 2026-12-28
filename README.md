# iphone-check

Opens a public website in real Safari on Apple's iPhone simulator, presses things the way a visitor would, and takes pictures of the screen.

- `walk/Walk.swift` is the test, in Apple's own testing tool (XCUITest). It goes up to the payment step and never presses Pay.
- `.github/workflows/iphone.yml` runs it on GitHub's Macs, on every push and by hand under Actions. The pictures and notes are at the bottom of each run.
- `iphone.xcodeproj` only tells Xcode to build that one file.

The first version drove Safari with `safaridriver`. In Safari 26.5 on the simulator its taps arrived as long presses, its typing never arrived, and Safari stopped answering after a swipe, so don't go back to it without checking those three.

This repository is public. Keep keys, settings and the website's own code out of it.
