package ai.montreal.sovereign.watch.probe;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Base64;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

/** Drives the installed Activity through its public edit fields, buttons and real system clipboard. */
public final class WatchExercise extends Instrumentation {
    private Bundle args;
    private JSONObject input;
    private String actual, received;
    private Throwable failure;

    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments); args = arguments; start();
    }

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private interface Action { void run() throws Exception; }
    private void ui(Action action) {
        runOnMainSync(() -> {
            try { action.run(); } catch (Throwable e) { failure = e; }
        });
        if (failure != null) throw new AssertionError(failure);
        waitForIdleSync();
    }

    private Activity launch() {
        Intent intent = new Intent(Intent.ACTION_MAIN);
        intent.setClassName("ai.montreal.sovereign.watch", "ai.montreal.sovereign.watch.MainActivity");
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Activity activity = startActivitySync(intent);
        waitForIdleSync();
        long deadline = SystemClock.elapsedRealtime() + 30_000;
        boolean[] focused = new boolean[1];
        do {
            runOnMainSync(() -> focused[0] = activity.hasWindowFocus());
            if (focused[0]) return activity;
            SystemClock.sleep(100);
        } while (SystemClock.elapsedRealtime() < deadline);
        throw new AssertionError("Activity has no foreground window after 30 seconds");
    }

    private static <T extends TextView> T lookup(View view, Class<T> type, String value) {
        if (type.isInstance(view)) {
            TextView t = (TextView)view;
            CharSequence label = t instanceof EditText ? t.getHint() : t.getText();
            if (label != null && value.contentEquals(label)) return type.cast(view);
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup)view;
            for (int i=0; i<group.getChildCount(); i++) {
                T hit = lookup(group.getChildAt(i), type, value);
                if (hit != null) return hit;
            }
        }
        return null;
    }

    private static <T extends TextView> T field(Activity app, Class<T> type, String value) {
        T found=lookup(app.getWindow().getDecorView(),type,value);
        require(found!=null, "Missing Activity control: "+value);
        return found;
    }

    private static String clipboard(Activity app) {
        ClipboardManager c=(ClipboardManager)app.getSystemService(Context.CLIPBOARD_SERVICE);
        require(c.getPrimaryClip()!=null,"No system clipboard data");
        return c.getPrimaryClip().getItemAt(0).getText().toString();
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            input = new JSONObject(new String(Base64.decode(args.getString("fixture"),Base64.DEFAULT),StandardCharsets.UTF_8));
            Activity first = launch();
            ui(() -> {
                field(first,EditText.class,"Public snapshot").setText(input.getString("watch"));
                field(first,EditText.class,"Trusted fingerprint").setText(input.getString("fingerprint"));
                field(first,Button.class,"Verify snapshot").performClick();
                require(field(first,TextView.class,input.getString("receive_address")).isShown(),"Address unavailable");
                field(first,Button.class,"Copy receiving address").performClick();
                received=clipboard(first);
                require(received.equals(input.getString("receive_address")),"Receiving clipboard mismatch");
                first.finish();
            });
            Activity app=launch();
            ui(() -> {
                require(field(app,TextView.class,input.getString("receive_address")).isShown(),"Stored snapshot did not reopen");
                field(app,EditText.class,"Recipient’s full receiving address").setText(input.getString("recipient_address"));
                field(app,EditText.class,"Amount in base units").setText("1");
                field(app,Button.class,"Copy unsigned wallet proposal").performClick();
                actual=clipboard(app);
                field(app,EditText.class,"Public snapshot").setText(input.getString("watch")+"0");
                field(app,EditText.class,"Trusted fingerprint").setText(input.getString("fingerprint"));
                field(app,Button.class,"Verify snapshot").performClick();
                require(!field(app,Button.class,"Copy receiving address").isShown(),"Altered snapshot was accepted");
                app.finish();
            });
            JSONObject receipt=new JSONObject();
            receipt.put("unsigned_proposal",new JSONObject(actual));
            receipt.put("receiving_clipboard",received);
            receipt.put("reopened_persisted_snapshot",true);
            receipt.put("altered_snapshot_refused",true);
            result.putString("watch_result",Base64.encodeToString(receipt.toString().getBytes(StandardCharsets.UTF_8),Base64.NO_WRAP));
            finish(Activity.RESULT_OK,result);
        } catch (Throwable e) {
            result.putString("watch_failure",android.util.Log.getStackTraceString(e));
            finish(Activity.RESULT_CANCELED,result);
        }
    }
}
