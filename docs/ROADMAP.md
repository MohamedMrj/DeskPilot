# Internal roadmap

M0 baseline audit and documentation; M1 secure iPhone connectivity and physical validation; M2 cohesive UI and accessibility; M3 touch/gesture safety and latency; M4 keyboard and media; M5 monitoring, launcher, preview, files, power and tray; M6 profiles and bounded macros; M7 security, reliability, benchmarks and independent review; M8 packaging and single public release. Requirements and evidence are in REQUIREMENTS.md. M1 begins with SECURITY.md blockers; no milestone implies public readiness.

UI plan for M2: establish tokens, responsive safe-area shell and four bottom tabs. Replace `#pad`'s `clamp(180px,41dvh,360px)` with a viewport-aware flexible area; header, section padding, mode selector and buttons currently consume vertical space. Advanced keys have been grouped in a collapsible section and metric labels/wrapping improved, but neither has been visually verified. Use large icon-led media controls and genuine capability state. Improve hierarchy and feedback, contrast, keyboard focus, reduced motion and landscape behavior. Verify on narrow iPhone Safari and installed PWA before claiming success.

## Release readiness

**Current state: not ready for production or sharing.** User confirmed local startup, pairing, delayed text into Notepad, and basic iPhone connection and mouse movement over private Serve. Other physical gestures, input paths and failure recovery remain unverified. Automated tests are useful evidence for their covered paths, not a security review or a release approval.

Before a private test on personally owned devices: resolve or disable sensitive features with open security issues; review the private HTTPS architecture and access policy; configure it only under the user's authorized boundaries; verify pairing, device revocation, input release, reconnect and PWA installation on actual devices. This checkpoint does not authorize distribution.

Before sharing with others or production use: complete the agreed v1 requirements in REQUIREMENTS.md; address the unresolved findings in SECURITY.md, including race-safe file access or omission of that feature; test physical Windows and multiple iPhone/iOS scenarios, including failure recovery and accessibility; measure performance and long-running stability; obtain independent security review and resolve its findings; prepare and test installation, uninstallation, onboarding, release notes, licensing and an integrity-verified release process. Disabled or technically constrained features must be clearly disclosed. The product owner must make the release decision based on the resulting evidence.

No defensible release date has been established. Reassess effort after secure iPhone connectivity and core input testing are completed; the full redesign, advanced features, hardening and packaging remain substantial work.

## Shortest path to sharing (as of 2026-12-04)

Done with simulated/limited evidence: secure private connectivity, QR pairing (user-confirmed), UI polish, gestures, panels, portable build. Remaining, in order:
1. Live test the portable build: close the running DeskPilot, run `dist\DeskPilot\DeskPilot.exe --origin <https-origin> --show-qr`, then pair, move, type and revoke. Check what Windows Defender/SmartScreen says.
2. Owner decisions: name (and trademark check), licence (MIT/GPL/other; without one nobody may legally reuse the code), support contact, privacy statement.
3. Physical iPhone checks still unconfirmed: text/Backspace, gestures (pinch, three-finger, edge scroll, long press), installed home-screen app, reconnect after sleep, revocation.
4. Installer: needs an installer tool (e.g. Inno Setup) installed with approval; otherwise ship the zipped portable folder with clear SmartScreen instructions. Code signing needs a purchased certificate.
5. Keep file transfer disabled in the public build until path races are fixed; label the release beta; the security review so far is AI plus tests, not independent.
6. Android is untested (no device).
