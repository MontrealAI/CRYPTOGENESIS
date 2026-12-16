. ./environment.sh
export PYTHONPATH="$BEACON_HOME/stream2:$continuous/mesh:$PYTHONPATH"
printf '%s  %s\n' 01d130abde18db7bd618423a4642f7af60187dfc95be8f80728c295861985179 "$BEACON_HOME/stream2/reader.py" | sha256sum -c --quiet -
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/lib/x86_64-linux-gnu/libcrypto.so.3
