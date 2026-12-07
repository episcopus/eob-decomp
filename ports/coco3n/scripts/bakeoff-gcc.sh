#!/bin/sh
# bakeoff-gcc.sh: build one of the bake-off's GCC compilers for the 6809 (step N5.0, docs/PLAN.md 4.5), inside
# the eob-bakeoff image (docker/bakeoff.Dockerfile), with the build trees in the eob-bakeoff-build volume and
# the compiler installed in build/bakeoff/tc/<name>. The sources are the ones downloaded into build/bakeoff/dl/.
#
#   scripts/bakeoff-gcc.sh lw16     GCC 16.1.0 with lwtools 4.25's gcc6809lw-16.1.0-1.patch, lwasm and lwlink
#   scripts/bakeoff-gcc.sh jk       JKBert's GCC 16.2.0 port and its binutils (20261124), 6809 and 6309
#
# Only the compiler and libgcc are built: the rules need no C library.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
if [ ! -f /.dockerenv ]; then
	docker build -q -t eob-bakeoff -f "$HERE/docker/bakeoff.Dockerfile" "$HERE/docker" >/dev/null
	exec docker run --rm -v "$HERE:/work" -v eob-bakeoff-build:/bb -w /work eob-bakeoff sh /work/scripts/bakeoff-gcc.sh "$@"
fi
DL=/work/build/bakeoff/dl
J=$(nproc)
case "$1" in
lw16)
	P=/work/build/bakeoff/tc/gcc-lw16
	T=m6809-unknown-none
	X=$DL/lwtools/lwtools-4.25/extra
	cd /bb
	[ -d lw16-src ] || { mkdir lw16-src; tar xf $DL/gnu/gcc-16.1.0.tar.xz -C lw16-src --strip-components=1; }
	if [ ! -f lw16-src/.patched ]; then
		(cd lw16-src && patch -p1 --silent < $X/gcc6809lw-16.1.0-1.patch && touch .patched)
	fi
	mkdir -p $P/bin
	for t in as ld ar; do cp $X/$t $P/bin/$T-$t; chmod +x $P/bin/$T-$t; done
	for t in nm objdump ranlib strip; do ln -sf /usr/bin/true $P/bin/$T-$t; done
	export PATH=$P/bin:$PATH AWK=gawk
	mkdir -p lw16-build && cd lw16-build
	[ -f Makefile ] || ../lw16-src/configure --enable-languages=c --target=$T --program-prefix=$T- \
		--disable-threads --disable-nls --disable-libssp --with-newlib --without-headers --prefix=$P \
		--with-as=$P/bin/$T-as --with-ld=$P/bin/$T-ld --with-ar=$P/bin/$T-ar \
		--disable-libstdcxx --disable-multilib --disable-lto --disable-decimal-float --disable-libquadmath \
		--with-system-zlib
	make -j$J all-gcc
	make -j$J all-target-libgcc
	make install-gcc install-target-libgcc
	;;
jk)
	P=/work/build/bakeoff/tc/gcc-jk
	T=m6809-unknown-elf
	cd /bb
	[ -d jk-binutils ] || { mkdir jk-binutils; tar xf $DL/jkbert/binutils-20261124.tar.bz2 -C jk-binutils --strip-components=1; }
	[ -d jk-gcc ] || { mkdir jk-gcc; tar xf $DL/jkbert/gcc-16_2_0-20261124.tar.bz2 -C jk-gcc --strip-components=1; }
	mkdir -p jk-binutils-build && cd jk-binutils-build
	[ -f Makefile ] || ../jk-binutils/configure --target=$T --prefix=$P --disable-sim --disable-gprofng \
		--disable-gdb --disable-gdbserver --without-python --without-guile --without-babeltrace --without-debuginfod \
		--disable-nls --disable-werror
	make -j$J
	make install
	export PATH=$P/bin:$PATH
	cd /bb && mkdir -p jk-gcc-build && cd jk-gcc-build
	[ -f Makefile ] || ../jk-gcc/configure --target=$T --disable-libssp --with-newlib --without-headers \
		--enable-languages=c --disable-nls --disable-lto --disable-threads --prefix=$P
	make -j$J all-gcc
	make -j$J all-target-libgcc
	make install-gcc install-target-libgcc
	;;
*)
	echo "usage: $0 lw16|jk" >&2
	exit 1
	;;
esac
echo "bakeoff-gcc: $1 installed in $P"
