# Decisions

1. Preserve existing FastAPI/Windows adapter and vanilla PWA. Alternatives such as a native app or frontend framework add cost and do not resolve current security blockers. Revisit when evidence warrants it.
2. Keep loopback default and propose private Tailscale Serve for M1, pending security fixes and user approval of installation/network configuration. Direct LAN HTTPS is an independent future design. No public Funnel or port forwarding.
3. Keep the working httpx test client pending a separately verified httpx2 migration; a deprecation warning alone does not justify changing FastAPI or installed packages.
4. Keep production and test-only dependency lists separate; requirements remain ranges and are not a reproducible lock.

5. Text sends use request acknowledgements and keep the draft until the adapter returns. If the result is uncertain or the draft changed during a send, require an explicit local review before retry rather than automatically resending. An acknowledgement does not prove which Windows application received the text. Do not persist typed content for recovery; reloading the page can discard an unsent draft.

## Product direction (owner answers, 2026-12-04)

Goal: a better, free alternative to Remote Mouse. Recorded from a 20-question owner interview; these are owner intent, not verified outcomes.

- Audience: free public release. Selling points: security/privacy, easiest setup, best feel/speed, more features, and free.
- Connectivity: home Wi-Fi primary. Chosen approach is a locally generated certificate that the user installs on the phone once (needs a design and owner approval before any OS/network/certificate change). Plain HTTP on the LAN stays forbidden by AGENTS.md. Tailscale remains a supported option, not a requirement.
- Clients: PWA only (no native app). iPhone and Android in scope; no Android device is available, so Android is untested and must be labelled as such.
- PC delivery: Windows installer (.exe). Updates: manual download only, no phoning home. Unsigned builds will trigger SmartScreen; disclose.
- Pairing: scan a QR code on the PC. Implemented as a single-use five-minute ticket in the URL fragment (see STATUS.md); the six-digit code remains as a fallback.
- Touchpad: match Remote Mouse feel; fully tunable. Gestures wanted: three-finger swipe, pinch to zoom, edge scroll strip, long-press right click, double-tap-and-hold drag.
- Panels wanted: app switcher, numpad and function keys, custom layouts. Voice typing: nice to have via the OS keyboard dictation.
- Screen view: occasional peek (current slow JPEG preview) is enough. File transfer: full two-way, opt-in per device; still blocked until the path races are addressed. Power controls: keep current behaviour (off by default, per-device grant, phone confirmation).
- Security review: AI and tests only. This is NOT an independent review and the release must be labelled accordingly.
- Licence: undecided (without one, others have no legal right to reuse the code). Name and icon: rename and new icon set wanted; check for clashes before release.
- Order of work: touchpad feel and gestures first.
- 2026-12-04: Owner asked for the simplest setup. Decision: keep Tailscale Serve as the one supported phone transport and wrap it in `start-phone.ps1` plus QR pairing. The local-certificate LAN mode is deferred because trusting a certificate on iOS takes several manual steps and plain-HTTP LAN is not permitted.
