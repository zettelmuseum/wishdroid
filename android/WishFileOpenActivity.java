package tk.tcl.wish;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.OpenableColumns;
import android.provider.Settings;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;

/**
 * Receives .tcl/.wish files from Android file managers and forwards a real
 * filesystem path to the existing AndroWish interpreter activity.
 */
public final class WishFileOpenActivity extends Activity {
    private static final int REQUEST_ALL_FILES = 731;
    private static final String INTERPRETER = "tk.tcl.wish.AndroWish";

    private Uri pendingUri;
    private boolean waitingForPermission;
    private boolean interpreterStarted;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        pendingUri = extractUri(getIntent());
        if (pendingUri == null) {
            Toast.makeText(this, "No Tcl file was supplied", Toast.LENGTH_LONG).show();
            finish();
            return;
        }
        openPending();
    }

    private Uri extractUri(Intent intent) {
        Uri uri = intent.getData();
        if (uri != null) return uri;

        try {
            Object stream = intent.getParcelableExtra(Intent.EXTRA_STREAM);
            if (stream instanceof Uri) return (Uri) stream;
        } catch (RuntimeException ignored) {
        }

        ClipData clip = intent.getClipData();
        if (clip != null && clip.getItemCount() > 0) {
            Uri itemUri = clip.getItemAt(0).getUri();
            if (itemUri != null) return itemUri;
        }

        String arg = intent.getStringExtra("arg");
        if (arg != null && !arg.isEmpty()) {
            if (arg.startsWith("content://") || arg.startsWith("file://")) {
                return Uri.parse(arg);
            }
            return Uri.fromFile(new File(arg));
        }
        return null;
    }

    private void openPending() {
        if (interpreterStarted || pendingUri == null) return;
        String scheme = pendingUri.getScheme();

        if ("file".equalsIgnoreCase(scheme)) {
            File file = new File(pendingUri.getPath());
            if (file.isFile() && file.canRead()) {
                launchInterpreter(file.getAbsolutePath());
                return;
            }

            if (Build.VERSION.SDK_INT >= 30 && !Environment.isExternalStorageManager()) {
                waitingForPermission = true;
                try {
                    Intent settings = new Intent(
                        Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                        Uri.parse("package:" + getPackageName())
                    );
                    startActivityForResult(settings, REQUEST_ALL_FILES);
                } catch (Exception firstFailure) {
                    try {
                        Intent settings = new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION);
                        startActivityForResult(settings, REQUEST_ALL_FILES);
                    } catch (Exception secondFailure) {
                        waitingForPermission = false;
                        showFailure("Android could not open the all-files access settings");
                    }
                }
                return;
            }

            if (file.isFile() && file.canRead()) {
                launchInterpreter(file.getAbsolutePath());
            } else {
                showFailure("WishDroid cannot read this file path");
            }
            return;
        }

        if ("content".equalsIgnoreCase(scheme)) {
            copyContentUri();
            return;
        }

        showFailure("Unsupported file URI: " + String.valueOf(scheme));
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_ALL_FILES && waitingForPermission) {
            waitingForPermission = false;
            if (Build.VERSION.SDK_INT >= 30 && Environment.isExternalStorageManager()) {
                File file = new File(pendingUri.getPath());
                if (file.isFile() && file.canRead()) {
                    launchInterpreter(file.getAbsolutePath());
                    return;
                }
            }
            showFailure("All-files access was not enabled; the Tcl file was not opened");
        }
    }

    private void copyContentUri() {
        InputStream input = null;
        FileOutputStream output = null;
        try {
            String name = displayName(pendingUri);
            String suffix = ".tcl";
            if (name != null && name.toLowerCase(java.util.Locale.ROOT).endsWith(".wish")) {
                suffix = ".wish";
            }
            File dir = new File(getCacheDir(), "opened-scripts");
            if (!dir.exists() && !dir.mkdirs()) {
                throw new Exception("Cannot create script cache directory");
            }
            File target = File.createTempFile("script-", suffix, dir);
            input = getContentResolver().openInputStream(pendingUri);
            if (input == null) throw new Exception("Content provider returned no stream");
            output = new FileOutputStream(target);
            byte[] buffer = new byte[32768];
            int count;
            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
            }
            output.flush();
            launchInterpreter(target.getAbsolutePath());
        } catch (Exception e) {
            showFailure("Could not read Tcl file: " + e.getMessage());
        } finally {
            try { if (input != null) input.close(); } catch (Exception ignored) {}
            try { if (output != null) output.close(); } catch (Exception ignored) {}
        }
    }

    private String displayName(Uri uri) {
        Cursor cursor = null;
        try {
            cursor = getContentResolver().query(uri, null, null, null, null);
            if (cursor != null && cursor.moveToFirst()) {
                int index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0) return cursor.getString(index);
            }
        } catch (Exception ignored) {
        } finally {
            if (cursor != null) cursor.close();
        }
        return null;
    }

    private void launchInterpreter(String path) {
        if (interpreterStarted) return;
        interpreterStarted = true;
        // Use the upstream intent dispatcher. AndroWishLauncher is the
        // component that translates ACTION_VIEW + data URI into the startup
        // file passed to the native interpreter. Starting AndroWish directly
        // with an "arg" extra bypasses that contract and opens no script.
        Intent launch = new Intent(Intent.ACTION_VIEW);
        launch.setClassName(getPackageName(), "tk.tcl.wish.AndroWishLauncher");
        launch.setDataAndType(Uri.fromFile(new File(path)), "application/x-tcl");
        launch.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP);
        try {
            startActivity(launch);
            finish();
        } catch (Exception e) {
            interpreterStarted = false;
            showFailure("Could not start the Tcl interpreter: " + e.getMessage());
        }
    }

    private void showFailure(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
        finish();
    }
}
