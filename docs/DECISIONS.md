# Decisions

1. Preserve existing FastAPI/Windows adapter and vanilla PWA. Alternatives such as a native app or frontend framework add cost and do not resolve current security blockers. Revisit when evidence warrants it.
2. Keep loopback default and propose private Tailscale Serve for M1, pending security fixes and user approval of installation/network configuration. Direct LAN HTTPS is an independent future design. No public Funnel or port forwarding.
3. Keep the working httpx test client pending a separately verified httpx2 migration; a deprecation warning alone does not justify changing FastAPI or installed packages.
4. Keep production and test-only dependency lists separate; requirements remain ranges and are not a reproducible lock.
