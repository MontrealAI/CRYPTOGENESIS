package ai.montreal.sovereign.watch;

import com.google.zxing.*;
import com.google.zxing.common.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.Locale;

/** Interoperate with a packet exported from independently pinned certified native history. */
final class VerifyCard {
    static void refused(Runnable task) {
        try { task.run(); } catch (IllegalArgumentException expected) { return; }
        throw new AssertionError("invalid snapshot accepted");
    }
    static String pin(String raw) throws Exception {
        StringBuilder out = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-384").digest(raw.getBytes(StandardCharsets.US_ASCII)))
            out.append(String.format(Locale.ROOT,"%02x",b & 255));
        return out.toString();
    }
    public static void main(String[] args) throws Exception {
        String raw = new String(Files.readAllBytes(Paths.get(args[0])), StandardCharsets.US_ASCII);
        WatchCard card = WatchCard.open(raw,args[1]);
        if (!card.address().equals(args[2])) throw new AssertionError("native address differs");
        card.checkFloor(card.height,card.tip,card.root);
        refused(() -> WatchCard.open(raw+"0",args[1]));
        refused(() -> card.checkFloor(card.height + 1,card.tip,card.root));
        refused(() -> card.checkFloor(card.height,card.chain,card.root));
        refused(() -> card.prepareTransfer("sovereign:v1:"+card.tip+":"+args[4],"1"));
        refused(() -> card.prepareTransfer("sovereign:v1:"+card.chain+":"+args[4],"9223372036854775808"));
        Files.write(Paths.get(args[3]),card.prepareTransfer("sovereign:v1:"+card.chain+":"+args[4],"1").getBytes(StandardCharsets.US_ASCII));
        String[] example = raw.split("\n");
        example[6] = "9007199254740993"; example[9] = "LAB"; example[10] = "6";
        String large = String.join("\n",example);
        if (!WatchCard.open(large,pin(large)).amount("units").equals("9007199254.740993 LAB"))
            throw new AssertionError("lost base unit precision");
        BitMatrix qr = new MultiFormatWriter().encode(card.address(),BarcodeFormat.QR_CODE,360,360);
        int[] pixels = new int[360*360];
        for(int y=0;y<360;y++) for(int x=0;x<360;x++) pixels[360*y+x] = qr.get(x,y) ? 0xff000000 : 0xffffffff;
        BinaryBitmap image = new BinaryBitmap(new HybridBinarizer(new RGBLuminanceSource(360,360,pixels)));
        if (!card.address().equals(new MultiFormatReader().decode(image).getText()))
            throw new AssertionError("QR round trip differs");
        System.out.println("Passed certified account import, native address, QR decode, changed packet, stale height, conflicting head, exact 53-bit boundary.");
    }
}
