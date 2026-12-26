# Native OpenCode v2 web server (standalone binary, no Node/npm required).
FROM debian:bookworm-slim

# Defaults are the reproducible pin for `docker compose build`; the Dashboard's
# "Update & rebuild agents" button passes the latest anomalyco/opencode release.
ARG OPENCODE_VERSION=2.6.7
LABEL opencode.version="${OPENCODE_VERSION}"

RUN apt-get update && apt-get install -y --no-install-recommends \
      git ca-certificates ripgrep tini curl \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL "https://opencode.ai/files/bin/${OPENCODE_VERSION}/opencode-linux-x64-baseline.tar.gz" \
    | tar -xz -C /usr/local/bin opencode \
    && chmod +x /usr/local/bin/opencode \
    && opencode --version

# Runs as the host user (see docker-compose `user:`) so files created in the
# mounted repos are not root-owned.
ENV HOME=/home/agent
RUN mkdir -p /home/agent/.local/share /home/agent/.local/state \
             /home/agent/.config /home/agent/.cache \
    && chmod -R 0777 /home/agent

WORKDIR /home/agent/git
USER 1000:1000
EXPOSE 3002
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["opencode", "serve", "--hostname", "127.0.0.1", "--port", "3002"]
