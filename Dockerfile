FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    binutils-arm-none-eabi \
    gcc-arm-none-eabi \
    libnewlib-arm-none-eabi \
    libpng-dev \
    mgba-sdl \
    xvfb \
    git \
    ca-certificates \
    curl \
    unzip \
    python3 \
    && rm -rf /var/lib/apt/lists/*

# Install Poryscript
RUN mkdir -p /opt/poryscript && \
    curl -L https://github.com/huderlem/poryscript/releases/download/3.6.1/poryscript-linux.zip -o /tmp/poryscript.zip && \
    unzip -o /tmp/poryscript.zip -d /tmp/poryscript_extract && \
    mv /tmp/poryscript_extract/poryscript-linux/* /opt/poryscript/ && \
    chmod +x /opt/poryscript/poryscript && \
    rm -rf /tmp/poryscript.zip /tmp/poryscript_extract

# Pre-build agbcc
RUN git clone --depth 1 https://github.com/pret/agbcc.git /opt/agbcc && \
    cd /opt/agbcc && ./build.sh
