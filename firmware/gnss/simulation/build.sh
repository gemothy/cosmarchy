#!/usr/bin/env bash
# Pass client.c on stdin. The only stdout is the ARM ELF.
set -eu
d=$(mktemp -d /tmp/gnss-abi.XXXXXXXX)
trap 'rm -f "$d"/{stub.c,hal.c,test.c,stub.o,hal.o,test.o,libc.so,gps.default.so,sim}; rmdir "$d"' EXIT
cd "$d"
cat > test.c
cc=arm-none-eabi-gcc
flags="-marm -march=armv7-a -mfloat-abi=softfp -fPIC -nostdlib -fno-builtin -O2"
echo 'int fork(void){return 0;} int execv(const char *s,char *const *v){return 0;} void _exit(int s){} unsigned sleep(unsigned t){return 0;} int write(int f,const void *buf,unsigned len){return 0;}' >stub.c
echo 'int hal2mnl_gps_init(void){return 0;} int hal2mnl_gps_start(void){return 0;} int hal2mnl_gps_stop(void){return 0;} int hal2mnl_gps_cleanup(void){return 0;}' >hal.c
$cc $flags -c stub.c hal.c test.c
arm-none-eabi-ld -shared -soname libc.so -o libc.so stub.o
arm-none-eabi-ld -shared -soname gps.default.so -o gps.default.so hal.o
arm-none-eabi-ld -pie --dynamic-linker /system/bin/linker -z noexecstack -z now --hash-style=both -o sim test.o ./gps.default.so ./libc.so
arm-none-eabi-readelf -d sim |grep NEEDED >&2
cat sim
