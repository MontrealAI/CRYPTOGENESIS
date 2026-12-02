package ai.montreal.sovereign.watch;
import static org.junit.Assert.*;
import android.app.Activity;
import android.content.ClipboardManager;
import android.content.Context;
import android.view.*;
import android.widget.*;
import java.nio.file.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
@RunWith(RobolectricTestRunner.class) @Config(sdk=28, manifest=Config.NONE)
public class ActivityFlow {
    static <T extends View> T find(View node, Class<T> type, String text) {
        if(type.isInstance(node)) {
            if(node instanceof EditText && text.equals(((EditText)node).getHint().toString())) return type.cast(node);
            if(node instanceof TextView && text.equals(((TextView)node).getText().toString())) return type.cast(node);
        }
        if(node instanceof ViewGroup) for(int i=0;i<((ViewGroup)node).getChildCount();i++) {
            T match=find(((ViewGroup)node).getChildAt(i),type,text); if(match!=null)return match;
        }
        return null;
    }
    @Test public void verifyReceiveProposeReopenAndRejectAlteration()throws Exception{
        String raw=Files.readString(Path.of(System.getProperty("account.watch")));
        String pin=System.getProperty("account.pin"), dest=System.getProperty("recipient");
        WatchCard card=WatchCard.open(raw,pin);
        Activity app=Robolectric.buildActivity(MainActivity.class).setup().get();
        View root=app.getWindow().getDecorView();
        find(root,EditText.class,"Public snapshot").setText(raw);
        find(root,EditText.class,"Trusted fingerprint").setText(pin);
        find(root,Button.class,"Verify snapshot").performClick();
        assertNotNull(find(root,TextView.class,card.address()));
        find(root,Button.class,"Copy receiving address").performClick();
        ClipboardManager clip=(ClipboardManager)app.getSystemService(Context.CLIPBOARD_SERVICE);
        assertEquals(card.address(),clip.getPrimaryClip().getItemAt(0).getText().toString());
        find(root,EditText.class,"Recipient’s full receiving address").setText("sovereign:v1:"+card.chain+":"+dest);
        find(root,EditText.class,"Amount in base units").setText("1");
        find(root,Button.class,"Copy unsigned wallet proposal").performClick();
        assertEquals(card.prepareTransfer("sovereign:v1:"+card.chain+":"+dest,"1"),clip.getPrimaryClip().getItemAt(0).getText().toString());
        Activity reopened=Robolectric.buildActivity(MainActivity.class).setup().get();
        assertNotNull(find(reopened.getWindow().getDecorView(),TextView.class,card.address()));
        find(root,EditText.class,"Public snapshot").setText(raw+"x");
        find(root,Button.class,"Verify snapshot").performClick();
        assertNull(find(root,TextView.class,card.address()));
        assertEquals(View.GONE,find(root,Button.class,"Copy receiving address").getVisibility());
    }
}
