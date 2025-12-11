FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    git gcc g++ cmake make libsodium-dev libssl-dev pkg-config openssl curl wget \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/sogou/workflow.git /tmp/workflow && \
    cd /tmp/workflow && make && make install && ldconfig && rm -rf /tmp/workflow

WORKDIR /app
COPY . /app/

RUN mkdir -p build && cd build && \
    cmake .. -DCMAKE_BUILD_TYPE=Release && \
    make && make cdn server hash-cdn hash-server

RUN mkdir -p test/share/cert && \
    [ -f test/share/cert/localhost.crt ] || \
    openssl req -x509 -newkey rsa:4096 \
    -keyout test/share/cert/localhost.key \
    -out test/share/cert/localhost.crt \
    -sha256 -days 3650 -nodes \
    -subj "/C=US/O=PreAcher/CN=localhost"

EXPOSE 8000 8001
CMD ["/bin/bash"]
