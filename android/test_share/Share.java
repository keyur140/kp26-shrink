// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// SPDX-License-Identifier: AGPL-3.0-only
package lab.kp26.testshare;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import java.util.ArrayList;

/** For tests only: shares the pictures named in "uris" with KP26 Shrink OS. */
public class Share extends Activity {
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        ArrayList<Uri> uris = new ArrayList<>();
        for (String u : getIntent().getStringExtra("uris").split(",")) uris.add(Uri.parse(u));
        Intent send = new Intent(Intent.ACTION_SEND_MULTIPLE);
        send.setClassName("lab.kp26.shrink", "lab.kp26.shrink.MainActivity");
        send.setType("image/*");
        send.putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris);
        ClipData clip = ClipData.newRawUri("pictures", uris.get(0));
        for (Uri u : uris.subList(1, uris.size())) clip.addItem(new ClipData.Item(u));
        send.setClipData(clip);
        send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivity(send);
        finish();
    }
}
