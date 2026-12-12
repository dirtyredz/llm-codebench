# Polyglot scoring image: the pinned Aider Polyglot exercises plus the six toolchains, mirroring the
# upstream aider benchmark image (benchmark/Dockerfile at aider 5dc9490) but pinned and offline at run
# time. Every dependency the exercises need is fetched here, at build time; scoring containers run with
# --network none as uid 10001. Build context: this directory (Dockerfile + grade.sh).
FROM buildpack-deps:jammy@sha256:db25bd3b60b73e1081e151e2fcdcd584a02ea5a5178bf251fd34bcac628549ee

ARG POLYGLOT_SHA=7e0611e77b54e2dea774cdc0aa00cf9f7ed6144f
ARG GO_VERSION=1.21.5
ARG GO_SHA256=e2bc0b3e4b64111ec117295c088bde5f00eeed1567999ff77bc859d7df70078e
ARG NODE_VERSION=20.18.1
ARG NODE_SHA256=c6fa75c841cbffac851678a472f2a5bd612fff8308ef39236190e1f8dbb0e567
ARG RUST_TOOLCHAIN=1.91.0

RUN apt-get update \
 && apt-get install -y --no-install-recommends software-properties-common cmake \
      libboost-date-time-dev libtbb-dev openjdk-21-jdk-headless \
 && add-apt-repository -y ppa:deadsnakes/ppa \
 && apt-get update \
 && apt-get install -y --no-install-recommends python3.11 python3.11-venv \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home --shell /bin/bash scorer \
 && mkdir -p /opt/go /opt/node /opt/rust /opt/cargo /opt/gradle-home /npm-install /opt/py \
 && chown 10001:10001 /opt/rust /opt/cargo /opt/gradle-home /npm-install /opt/py

# Go and Node from their official tarballs, checksum-verified.
RUN curl -fsSL "https://go.dev/dl/go${GO_VERSION}.linux-amd64.tar.gz" -o /tmp/go.tgz \
 && echo "${GO_SHA256}  /tmp/go.tgz" | sha256sum -c - \
 && tar -C /opt/go --strip-components=1 -xzf /tmp/go.tgz && rm /tmp/go.tgz \
 && curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" -o /tmp/node.txz \
 && echo "${NODE_SHA256}  /tmp/node.txz" | sha256sum -c - \
 && tar -C /opt/node --strip-components=1 -xJf /tmp/node.txz && rm /tmp/node.txz

# The exercises, pinned. Read-only to the scorer; grade.sh copies one exercise into a scratch dir.
RUN git clone -q https://github.com/Aider-AI/polyglot-benchmark /opt/polyglot \
 && git -C /opt/polyglot checkout -q "${POLYGLOT_SHA}" \
 && rm -rf /opt/polyglot/.git \
 && chmod -R a+rX /opt/polyglot

ENV PATH=/opt/py/bin:/opt/cargo/bin:/opt/go/bin:/opt/node/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    RUSTUP_HOME=/opt/rust CARGO_HOME=/opt/cargo GRADLE_USER_HOME=/opt/gradle-home \
    GOTOOLCHAIN=local GOPROXY=off GOFLAGS=-mod=mod CARGO_NET_OFFLINE=true \
    PYTHONDONTWRITEBYTECODE=1

# Everything below is owned by the scorer so the tools can take their cache locks at run time
# (writes land in the container's throw-away layer).
USER 10001:10001
RUN python3.11 -m venv /opt/py && /opt/py/bin/pip install -q --no-cache-dir pytest==8.3.4

RUN curl -fsSL https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init -o /tmp/rustup-init \
 && chmod +x /tmp/rustup-init \
 && /tmp/rustup-init -y -q --no-modify-path --profile minimal --default-toolchain "${RUST_TOOLCHAIN}" \
 && rm /tmp/rustup-init \
 && for d in /opt/polyglot/rust/exercises/practice/*/; do \
      grep -q '^\[dependencies\]' "$d/Cargo.toml" || continue; \
      cp -r "$d" /tmp/warm && (cd /tmp/warm && CARGO_NET_OFFLINE=false cargo fetch -q) && rm -rf /tmp/warm || exit 1; \
    done

# Same JS packages as the upstream image's /npm-install, versions pinned.
RUN cd /npm-install && npm init -y >/dev/null && npm install -s --no-audit --no-fund \
      jest@29.7.0 @babel/core@7.25.2 @exercism/babel-preset-javascript@0.2.1 \
      @exercism/eslint-config-javascript@0.6.0 @types/jest@29.5.12 @types/node@20.12.12 \
      babel-jest@29.6.4 core-js@3.37.1 eslint@8.49.0

# Warm Gradle: the wrapper distribution (8.7, shared by all Java exercises) and every distinct
# dependency set (the common build.gradle, hangman's rxjava, rest-api's org.json).
RUN for e in bowling hangman rest-api; do \
      cp -r "/opt/polyglot/java/exercises/practice/$e" /tmp/warm \
      && (cd /tmp/warm && ./gradlew -q --no-daemon test >/dev/null 2>&1; ./gradlew -q --no-daemon dependencies >/dev/null) \
      && rm -rf /tmp/warm || exit 1; \
    done

USER 0:0
COPY grade.sh /opt/grade.sh
RUN chmod 755 /opt/grade.sh
USER 10001:10001
RUN { echo "polyglot=${POLYGLOT_SHA}"; go version; node --version; rustc --version; cargo --version; \
      java -version 2>&1 | head -1; python3.11 --version; pytest --version; cmake --version | head -1; \
      g++ --version | head -1; } > /home/scorer/versions.txt
WORKDIR /home/scorer
ENV HOME=/home/scorer
