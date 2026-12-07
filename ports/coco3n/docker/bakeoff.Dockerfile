# bakeoff.Dockerfile: the coco-dev image with what building GCC needs (step N5.0, scripts/bakeoff-gcc.sh).
# docker build -t eob-bakeoff -f docker/bakeoff.Dockerfile docker
FROM jamieleecho/coco-dev:latest
RUN apt-get update && apt-get install -y --no-install-recommends gawk texinfo libgmp-dev libmpfr-dev libmpc-dev \
    zlib1g-dev && rm -rf /var/lib/apt/lists/*
