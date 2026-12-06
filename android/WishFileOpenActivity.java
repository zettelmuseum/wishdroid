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

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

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
                processFile(file);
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
                    processFile(file);
                    return;
                }
            }
            showFailure("All-files access was not enabled; the Tcl file was not opened");
        }
    }

    /**
     * Open ordinary files in place. If their bytes are not valid UTF-8 (for
     * example a Windows-1252 script containing German umlauts), stage a
     * UTF-8 copy so Tcl/Tk receives consistent source text.
     */
    private void processFile(File file) {
        InputStream input = null;
        try {
            input = new FileInputStream(file);
            byte[] raw = readAll(input);
            byte[] normalized = normalizeScriptEncoding(raw);
            byte[] script = normalized != null ? normalized : raw;
            byte[] aspectFixed = patchTicTacToeAspectRatio(script);
            if (aspectFixed != null) {
                Toast.makeText(this, "WishDroid: Tic-Tac-Toe quadratisch angepasst",
                        Toast.LENGTH_SHORT).show();
                File staged = writeScriptToCache(aspectFixed, file.getName());
                launchInterpreter(staged.getAbsolutePath());
            } else if (normalized == null) {
                // Keep the original path for ordinary UTF-8 scripts, so relative
                // file access and [info script] continue to work as expected.
                launchInterpreter(file.getAbsolutePath());
            } else {
                File staged = writeScriptToCache(normalized, file.getName());
                launchInterpreter(staged.getAbsolutePath());
            }
        } catch (Exception e) {
            showFailure("Could not read Tcl file: " + e.getMessage());
        } finally {
            try { if (input != null) input.close(); } catch (Exception ignored) {}
        }
    }

    private void copyContentUri() {
        InputStream input = null;
        try {
            String name = displayName(pendingUri);
            input = getContentResolver().openInputStream(pendingUri);
            if (input == null) throw new Exception("Content provider returned no stream");
            byte[] raw = readAll(input);
            byte[] normalized = normalizeScriptEncoding(raw);
            byte[] script = normalized != null ? normalized : raw;
            byte[] aspectFixed = patchTicTacToeAspectRatio(script);
            if (aspectFixed != null) {
                Toast.makeText(this, "WishDroid: Tic-Tac-Toe quadratisch angepasst",
                        Toast.LENGTH_SHORT).show();
            }
            File target = writeScriptToCache(aspectFixed != null ? aspectFixed : script, name);
            launchInterpreter(target.getAbsolutePath());
        } catch (Exception e) {
            showFailure("Could not read Tcl file: " + e.getMessage());
        } finally {
            try { if (input != null) input.close(); } catch (Exception ignored) {}
        }
    }

    private byte[] readAll(InputStream input) throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[32768];
        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
        return output.toByteArray();
    }

    /**
     * Returns null when the input is already plain UTF-8. Otherwise returns
     * UTF-8 bytes, decoding legacy non-UTF-8 Tcl files as Windows-1252.
     * A UTF-8 BOM is removed because it is not part of a Tcl command.
     */
    private byte[] normalizeScriptEncoding(byte[] raw) throws Exception {
        int offset = raw.length >= 3
                && (raw[0] & 0xff) == 0xef
                && (raw[1] & 0xff) == 0xbb
                && (raw[2] & 0xff) == 0xbf ? 3 : 0;

        try {
            StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(raw, offset, raw.length - offset));

            if (offset == 0) return null;
            return Arrays.copyOfRange(raw, offset, raw.length);
        } catch (CharacterCodingException invalidUtf8) {
            String legacy = new String(raw, offset, raw.length - offset,
                    Charset.forName("windows-1252"));
            return legacy.getBytes(StandardCharsets.UTF_8);
        }
    }

    /**
     * The Tcl Wiki Tic-Tac-Toe example scales its board independently to the
     * canvas width and height. On a wide or tall Android display this stretches
     * the 3x3 board. Stage a corrected copy that keeps the board square while
     * retaining the full canvas scroll region. The user's original file is
     * never modified. Only the exact known ReCenter code pattern is adjusted.
     */
    private byte[] patchTicTacToeAspectRatio(byte[] scriptBytes) {
        String script = new String(scriptBytes, StandardCharsets.UTF_8);
        if (!script.contains("proc ReCenter {W h w}") || !script.contains("DrawBoard 1")) {
            return null;
        }

        String patternText =
                "(?m)^([ \\t]*)set ::B\\(h2\\) \\[expr \\{\\$h / 2\\}\\]\\r?\\n"
              + "\\1set ::B\\(w2\\) \\[expr \\{\\$w / 2\\}\\]\\r?\\n"
              + "\\1\\$W config -scrollregion \\[list -\\$::B\\(w2\\) -\\$::B\\(h2\\) \\$::B\\(w2\\) \\$::B\\(h2\\)\\]\\r?\\n";
        java.util.regex.Pattern pattern = java.util.regex.Pattern.compile(patternText);
        java.util.regex.Matcher matcher = pattern.matcher(script);
        if (!matcher.find()) return null;

        int start = matcher.start();
        int end = matcher.end();
        String indent = matcher.group(1);
        if (matcher.find()) return null;

        String eol = script.contains("\\r\\n") ? "\\r\\n" : "\\n";
        String replacement =
                indent + "# Keep the 3x3 playing field square on any display." + eol
              + indent + "set side [expr {min($h, $w) / 2}]" + eol
              + indent + "set ::B(h2) $side" + eol
              + indent + "set ::B(w2) $side" + eol
              + indent + "set viewW2 [expr {$w / 2.0}]" + eol
              + indent + "set viewH2 [expr {$h / 2.0}]" + eol
              + indent + "$W config -scrollregion [list [expr {-$viewW2}] [expr {-$viewH2}] $viewW2 $viewH2]" + eol;

        String patched = script.substring(0, start) + replacement + script.substring(end);
        return patched.equals(script) ? null : patched.getBytes(StandardCharsets.UTF_8);
    }

    private File writeScriptToCache(byte[] data, String sourceName) throws Exception {
        String suffix = ".tcl";
        if (sourceName != null
                && sourceName.toLowerCase(java.util.Locale.ROOT).endsWith(".wish")) {
            suffix = ".wish";
        }
        File dir = new File(getCacheDir(), "opened-scripts");
        if (!dir.exists() && !dir.mkdirs()) {
            throw new Exception("Cannot create script cache directory");
        }
        File target = File.createTempFile("script-", suffix, dir);
        FileOutputStream output = null;
        try {
            output = new FileOutputStream(target);
            output.write(data);
            output.flush();
        } finally {
            if (output != null) output.close();
        }
        return target;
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
