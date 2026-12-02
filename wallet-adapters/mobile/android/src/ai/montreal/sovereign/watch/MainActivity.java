package ai.montreal.sovereign.watch;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.text.InputFilter;
import android.view.View;
import android.widget.*;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.MultiFormatWriter;
import com.google.zxing.common.BitMatrix;
import java.util.Locale;

public final class MainActivity extends Activity {
    private LinearLayout layout;
    private EditText packet, fingerprint;
    private TextView summary, address;
    private ImageView code;
    private Button copy;
    private LinearLayout transfer;
    private WatchCard active;
    private boolean french;
    private SharedPreferences prefs;

    private String t(String en, String fr) { return french ? fr : en; }
    private int dp(int size) { return (int)(size * getResources().getDisplayMetrics().density + 0.5f); }
    private TextView label(String value, int size) {
        TextView text = new TextView(this); text.setText(value); text.setTextSize(size);
        text.setTextIsSelectable(true); layout.addView(text); return text;
    }

    private EditText input(String hint, int lines, int maximum) {
        EditText view = new EditText(this); view.setHint(hint); view.setMaxLines(lines);
        view.setSingleLine(lines == 1); view.setInputType(android.text.InputType.TYPE_CLASS_TEXT
                | android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
                | (lines > 1 ? android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE : 0));
        view.setFilters(new InputFilter[]{new InputFilter.LengthFilter(maximum)});
        layout.addView(view); return view;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state); french = "fr".equals(Locale.getDefault().getLanguage());
        prefs = getSharedPreferences("public-watch", MODE_PRIVATE);
        ScrollView scroll = new ScrollView(this); scroll.setFitsSystemWindows(true); layout = new LinearLayout(this); layout.setOrientation(1);
        layout.setPadding(dp(20),dp(20),dp(20),dp(32)); scroll.addView(layout); setContentView(scroll);
        label(t("Native account","Compte natif"), 29);
        label(t("Paste your public snapshot and the SHA-384 fingerprint received separately from the verified wallet.",
                "Collez votre relevé public et l’empreinte SHA-384 reçue séparément du portefeuille vérifié."),16);
        packet = input(t("Public snapshot","Relevé public"),3,2049);
        fingerprint = input(t("Trusted fingerprint","Empreinte de confiance"),2,97);
        Button verify = new Button(this); verify.setText(t("Verify snapshot","Vérifier le relevé")); layout.addView(verify);
        summary = label("",18); address = label("",14); code = new ImageView(this);
        layout.addView(code,new LinearLayout.LayoutParams(-1,dp(220)));
        code.setContentDescription(t("Receiving address QR code","Code QR de l’adresse de réception"));
        copy = new Button(this); copy.setText(t("Copy receiving address","Copier l’adresse de réception")); layout.addView(copy);
        transfer = new LinearLayout(this); transfer.setOrientation(1); layout.addView(transfer);
        TextView heading = new TextView(this); heading.setText(t("Prepare a transfer","Préparer un virement"));
        heading.setTextSize(21); transfer.addView(heading);
        EditText recipient = new EditText(this), quantity = new EditText(this);
        recipient.setHint(t("Recipient’s full receiving address","Adresse de réception complète")); transfer.addView(recipient);
        quantity.setHint(t("Amount in base units","Montant en unités de base"));
        quantity.setInputType(android.text.InputType.TYPE_CLASS_NUMBER); transfer.addView(quantity);
        Button prepare = new Button(this); prepare.setText(t("Copy unsigned wallet proposal","Copier la proposition non signée"));
        transfer.addView(prepare);
        TextView status = new TextView(this); transfer.addView(status);
        prepare.setOnClickListener(v -> {
            try {
                String proposal = active.prepareTransfer(recipient.getText().toString().trim(),quantity.getText().toString());
                ((ClipboardManager)getSystemService(Context.CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("sovereign-transfer.json",proposal));
                status.setText(t("Copied. Review and sign in your native wallet.","Proposition copiée. Vérifiez-la et signez-la dans le portefeuille natif."));
            } catch (IllegalArgumentException ex) {
                status.setText(t("Check the address, available balance and fee.","Vérifiez l’adresse, le solde disponible et les frais."));
            }
        });
        clearDisplay();
        verify.setOnClickListener(v -> show(packet.getText().toString(),fingerprint.getText().toString().trim()));
        copy.setOnClickListener(v -> ((ClipboardManager)getSystemService(Context.CLIPBOARD_SERVICE))
                .setPrimaryClip(ClipData.newPlainText("SOVEREIGN",address.getText())));
        String saved = prefs.getString("packet",null);
        if (saved != null) show(saved,prefs.getString("pin",""));
    }

    private void clearDisplay() {
        active = null; transfer.setVisibility(View.GONE); code.setVisibility(View.GONE); copy.setVisibility(View.GONE); address.setText("");
    }

    private void show(String raw, String pin) {
        clearDisplay();
        try {
            WatchCard card = WatchCard.open(raw,pin);
            card.checkFloor(prefs.getLong("h."+card.chain,0),prefs.getString("t."+card.chain,""),
                    prefs.getString("r."+card.chain,""));
            BitMatrix qr = new MultiFormatWriter().encode(card.address(), BarcodeFormat.QR_CODE, 360, 360);
            int[] pixels = new int[360 * 360];
            for (int y=0;y<360;y++) for (int x=0;x<360;x++) pixels[360*y+x] = qr.get(x,y) ? 0xff000000 : 0xffffffff;
            Bitmap bitmap = Bitmap.createBitmap(pixels,360,360,Bitmap.Config.ARGB_8888);
            if (!prefs.edit().putString("packet",raw).putString("pin",pin).putLong("h."+card.chain,card.height)
                    .putString("t."+card.chain,card.tip).putString("r."+card.chain,card.root).commit()) {
                throw new IllegalStateException();
            }
            summary.setText(card.account+"\n"+card.amount(t("base units","unités de base"))+"\n"
                    +t("Verified snapshot at block ","Relevé vérifié au bloc ")+card.height+"\n"
                    +t("Policy version ","Version de la politique ")+card.version+"\n"
                    +t("Native transfer fee (base units): ","Frais du virement (unités de base) : ")+card.transferFee);
            address.setText(card.address()); code.setImageBitmap(bitmap); code.setVisibility(View.VISIBLE);
            copy.setVisibility(View.VISIBLE); active = card; transfer.setVisibility(View.VISIBLE);
        } catch (Exception error) {
            summary.setText(t("Verification failed. Check the exact snapshot, fingerprint and certified height.",
                    "Échec de la vérification. Vérifiez le relevé exact, l’empreinte et la hauteur certifiée."));
        }
    }
}
