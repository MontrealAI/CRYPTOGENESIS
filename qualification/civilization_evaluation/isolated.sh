#!/bin/sh
set -eu
# This script runs inside an unprivileged, mapped-user mount namespace and a new network namespace.
root=$1
input=$2
output=$3
python_prefix=$4
selected_python=$5
shift 5
mount --make-rprivate /
mkdir -p "$root/usr" "$root/etc" "$root/dev" "$root/input" "$root/output" "$root/tmp" "$root$python_prefix"
mount --bind /usr "$root/usr"
mount -o remount,bind,ro "$root/usr"
ln -s usr/lib "$root/lib"
ln -s usr/lib64 "$root/lib64"
ln -s usr/bin "$root/bin"
mount --bind "$python_prefix" "$root$python_prefix"
mount -o remount,bind,ro "$root$python_prefix"
if [ "$selected_python" != "$python_prefix" ]; then
    mkdir -p "$root$selected_python"
    mount --bind "$selected_python" "$root$selected_python"
    mount -o remount,bind,ro "$root$selected_python"
fi
for name in null urandom; do
    touch "$root/dev/$name"
    mount --bind "/dev/$name" "$root/dev/$name"
done
if [ -f /etc/ld.so.cache ]; then cp /etc/ld.so.cache "$root/etc/ld.so.cache"; fi
mount --bind "$input" "$root/input"
mount -o remount,bind,ro "$root/input"
mount --bind "$output" "$root/output"
exec chroot "$root" /usr/bin/setpriv --bounding-set=-all --inh-caps=-all --ambient-caps=-all --no-new-privs "$selected_python/bin/python" -I -B -c 'import runpy,sys;sys.path.insert(0,"/input");sys.argv[0]="/input/solution.py";runpy.run_path("/input/solution.py",run_name="__main__")' "$@"
