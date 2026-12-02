import com.android.apksig.ApkSigner;
import com.android.apksig.ApkVerifier;
import java.io.*;
import java.security.*;
import java.security.cert.X509Certificate;
import java.util.Collections;

/** Sign only with a disposable local qualification key and verify the resulting package. */
final class QualifyApk {
    public static void main(String[] args) throws Exception {
        if (args.length != 3 || new File(args[2]).exists()) throw new IllegalArgumentException();
        char[] pass = System.getenv("QUALIFICATION_KEY_PASSWORD").toCharArray();
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (FileInputStream input = new FileInputStream(args[0])) { store.load(input, pass); }
        X509Certificate cert = (X509Certificate)store.getCertificate("qualification");
        ApkSigner.SignerConfig config = new ApkSigner.SignerConfig.Builder("QUALIFICATION",
                (PrivateKey)store.getKey("qualification",pass), Collections.singletonList(cert)).build();
        new ApkSigner.Builder(Collections.singletonList(config)).setInputApk(new File(args[1]))
                .setOutputApk(new File(args[2])).setMinSdkVersion(26)
                .setV1SigningEnabled(false).setV2SigningEnabled(true).setV3SigningEnabled(true)
                .setV4SigningEnabled(false).build().sign();
        ApkVerifier.Result verified = new ApkVerifier.Builder(new File(args[2])).setMinCheckedPlatformVersion(26)
                .build().verify();
        if (!verified.isVerified() || !verified.isVerifiedUsingV2Scheme() || !verified.isVerifiedUsingV3Scheme()
                || !verified.getSignerCertificates().equals(Collections.singletonList(cert))) {
            throw new IllegalStateException("APK signature mismatch: " + verified.getErrors());
        }
        System.out.println("APK v2 and v3 signature verification passed using the disposable qualification certificate.");
    }
}
