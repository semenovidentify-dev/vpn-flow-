package media.semenov.vaultfixture;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.view.autofill.AutofillManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Independent native login form used only on clean CI emulator. No network and no credential storage. */
public final class FixtureActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(24,56,24,24);
        TextView status = new TextView(this);
        AutofillManager manager = getSystemService(AutofillManager.class);
        status.setText(manager != null && manager.isEnabled() ? "FIXTURE_AUTOFILL_ENABLED" : "FIXTURE_AUTOFILL_DISABLED");
        form.addView(status);
        EditText login = new EditText(this);
        login.setId(R.id.fixture_username);
        login.setHint("Dummy login");
        login.setSingleLine(true);
        login.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS);
        login.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_YES);
        login.setAutofillHints(View.AUTOFILL_HINT_USERNAME);
        form.addView(login);
        EditText secret = new EditText(this);
        secret.setId(R.id.fixture_password);
        secret.setHint("Dummy password");
        secret.setSingleLine(true);
        secret.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        secret.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_YES);
        secret.setAutofillHints(View.AUTOFILL_HINT_PASSWORD);
        form.addView(secret);
        Button submit = new Button(this);
        submit.setId(R.id.fixture_submit);
        submit.setText("Submit dummy form");
        submit.setOnClickListener(v -> {
            if (manager != null) manager.commit();
        });
        form.addView(submit);
        // Independent selected-text exercise. Dummy shape only, never a real API key.
        EditText api = new EditText(this);
        api.setId(R.id.fixture_api);
        api.setSingleLine(true);
        api.setInputType(InputType.TYPE_CLASS_TEXT);
        String dummy = "github".equals(getIntent().getStringExtra("fixture_case"))
            ? "ghp_TESTONLY" + "0".repeat(28) : "AQVNTESTONLY" + "0".repeat(28);
        api.setText(" " + dummy + " ");
        api.setSelectAllOnFocus(true);
        api.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        form.addView(api);
        Button selected = new Button(this);
        selected.setId(R.id.fixture_api_launch);
        selected.setText("Test selected text in Flow Vault");
        selected.setOnClickListener(v -> {
            Intent process = new Intent(Intent.ACTION_PROCESS_TEXT)
                .setType("text/plain").setPackage("media.semenov.flow.vault")
                .putExtra(Intent.EXTRA_PROCESS_TEXT, api.getText().toString())
                .putExtra(Intent.EXTRA_PROCESS_TEXT_READONLY, true);
            startActivityForResult(process, 37);
        });
        form.addView(selected);
        setContentView(form);
        login.requestFocus();
    }
}
