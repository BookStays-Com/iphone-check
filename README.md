# iphone-check

Opens a public website in real Safari on Apple's iPhone simulator, presses things the way a visitor would, and takes pictures of the screen.

- `checks/iphone.py` is the test. It goes up to the payment step and never presses Pay.
- `.github/workflows/iphone.yml` runs it on one of GitHub's Macs, on every push and by hand under Actions. The pictures are at the bottom of each run.
- `python3 checks/iphone.py rehearse` walks the same way in Chromium, to try a change first. That says nothing about iPhones.

This repository is public. Keep keys, settings and the website's own code out of it.
