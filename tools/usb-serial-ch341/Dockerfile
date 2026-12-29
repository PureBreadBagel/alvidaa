FROM ubuntu:24.04
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends make gcc libc6-dev flex bison bc libssl-dev libelf-dev perl python3 kmod cpio libmpfr6 libgmp10 libmpc3 && ln -s libmpfr.so.6 /usr/lib/x86_64-linux-gnu/libmpfr.so.4
