# Pi coding agent in a container. Pi has no permission prompts, so it only ever runs here.
# Base image pinned by digest (node:22-slim, pulled 2026-12-08). Pi needs Node >= 22.19.0.
FROM node:22-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb

ARG PI_VERSION=1.8.0

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates ripgrep \
 && rm -rf /var/lib/apt/lists/*

# --ignore-scripts: the only install script in the tree (protobufjs postinstall) was reviewed
# on 2026-12-08 and only prints a version warning; we skip it anyway.
RUN npm install -g --ignore-scripts --no-audit --no-fund \
      @earendil-works/pi-coding-agent@${PI_VERSION} \
 && npm cache clean --force

# Run as the non-root "node" user that the base image provides.
USER node
WORKDIR /work

ENTRYPOINT ["pi"]
