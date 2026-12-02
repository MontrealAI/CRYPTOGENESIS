package ai.montreal.sovereign.watch;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

final class WatchCard {
    private static final String COMMITMENT = "[a-f0-9]{96}:[a-f0-9]{96}";
    final String chain, tip, root, account, units, nonce, version, symbol, transferFee;
    final long height;
    final int precision;

    private WatchCard(String[] f) {
        chain = f[1]; height = exact(f[2]); tip = f[3]; root = f[4];
        account = f[5]; units = f[6]; nonce = f[7]; version = f[8]; symbol = f[9];
        precision = f[10].equals("-") ? -1 : Math.toIntExact(exact(f[10]));
        transferFee = f[11];
        exact(units); exact(nonce); exact(transferFee);
        if (height < 1 || exact(version) < 1 || !chain.matches(COMMITMENT) || !tip.matches(COMMITMENT)
                || !root.matches(COMMITMENT) || !account.matches("[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}")
                || precision > 18 || (precision == -1 ? !symbol.equals("-") : !symbol.matches("[A-Z][A-Z0-9]{0,11}"))) {
            throw new IllegalArgumentException();
        }
    }

    private static long exact(String value) {
        if (!value.matches("0|[1-9][0-9]{0,18}")) throw new IllegalArgumentException();
        return Long.parseLong(value);
    }

    static WatchCard open(String raw, String pin) {
        if (raw.length() > 2048 || !pin.matches("[a-f0-9]{96}")) throw new IllegalArgumentException();
        byte[] bytes = raw.getBytes(StandardCharsets.US_ASCII);
        if (!raw.equals(new String(bytes, StandardCharsets.US_ASCII))) throw new IllegalArgumentException();
        StringBuilder hex = new StringBuilder();
        try {
            for (byte b : MessageDigest.getInstance("SHA-384").digest(bytes)) {
                hex.append(String.format(Locale.ROOT, "%02x", b & 255));
            }
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
        if (!MessageDigest.isEqual(hex.toString().getBytes(StandardCharsets.US_ASCII),
                pin.getBytes(StandardCharsets.US_ASCII))) throw new IllegalArgumentException();
        String[] fields = raw.split("\n", -1);
        if (fields.length != 12 || !fields[0].equals("sovereign.watch.account.v1")) throw new IllegalArgumentException();
        return new WatchCard(fields);
    }

    void checkFloor(long minimum, String pinnedTip, String pinnedRoot) {
        if (height < minimum || (height == minimum && (!tip.equals(pinnedTip) || !root.equals(pinnedRoot)))) {
            throw new IllegalArgumentException();
        }
    }

    String address() {
        return "sovereign:v1:" + chain + ":" + account;
    }

    String prepareTransfer(String receivingAddress, String requested) {
        String prefix = "sovereign:v1:" + chain + ":";
        if (!receivingAddress.startsWith(prefix)) throw new IllegalArgumentException();
        String to = receivingAddress.substring(prefix.length());
        long amount = exact(requested), fee = exact(transferFee), available = exact(units);
        if (!to.matches("[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}") || amount <= 0 || fee > available || amount > available - fee) {
            throw new IllegalArgumentException();
        }
        // All fields above are restricted to ASCII identifier, hash and integer alphabets.
        return "{\"actor\":\"" + account + "\",\"amount\":\"" + requested + "\",\"chain_id\":\"" + chain
                + "\",\"fee\":\"" + transferFee + "\",\"recipient\":\"" + to + "\",\"schema\":\"cryptogenesis.wallet.transfer-handoff.v1\"}";
    }

    String amount(String baseUnits) {
        return precision < 0 ? units + " " + baseUnits
                : new BigDecimal(new BigInteger(units), precision).toPlainString() + " " + symbol;
    }
}
