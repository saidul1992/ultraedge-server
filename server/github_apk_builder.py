#!/usr/bin/env python3
"""
GitHub Actions Cloud Android APK Builder for My Agent.
Uses GitHub's free ubuntu-latest runners (Java 17 + Android SDK 34 pre-installed)
so My Agent can compile & sign real Android .apk files with ZERO RAM load on the 512MB VPS!
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

GH_API = "https://api.github.com"


def _gh_req(method: str, path: str, token: str, payload: dict[str, Any] | None = None, timeout: int = 25) -> Any:
    url = path if path.startswith("http") else f"{GH_API}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "MyAgent-APK-Builder/1.0",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return raw


def _put_file(owner: str, repo: str, path: str, content_str: str, token: str, message: str) -> None:
    sha = None
    try:
        existing = _gh_req("GET", f"/repos/{owner}/{repo}/contents/{path}", token)
        if isinstance(existing, dict):
            sha = existing.get("sha")
    except urllib.error.HTTPError as he:
        if he.code != 404:
            raise
    body: dict[str, Any] = {
        "message": message,
        "content": base64.b64encode(content_str.encode("utf-8")).decode("ascii"),
    }
    if sha:
        body["sha"] = sha
    _gh_req("PUT", f"/repos/{owner}/{repo}/contents/{path}", token, body)


def _make_manifest(app_name: str, pkg: str) -> str:
    safe_name = app_name.replace("&", "&amp;").replace('"', "").replace("<", "").replace(">", "")
    return f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{pkg}"
    android:versionCode="1"
    android:versionName="1.0.0">

    <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="34" />
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />

    <application
        android:allowBackup="true"
        android:hardwareAccelerated="true"
        android:icon="@mipmap/ic_launcher"
        android:label="{safe_name}"
        android:theme="@style/AppTheme"
        android:usesCleartextTraffic="true">
        <activity
            android:name=".MainActivity"
            android:configChanges="orientation|screenSize|keyboardHidden|smallestScreenSize|screenLayout"
            android:exported="true"
            android:windowSoftInputMode="adjustResize">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
"""


def _make_styles(bg_hex: str) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="AppTheme" parent="@android:style/Theme.DeviceDefault.NoActionBar">
        <item name="android:windowBackground">{bg_hex}</item>
        <item name="android:statusBarColor">{bg_hex}</item>
        <item name="android:navigationBarColor">{bg_hex}</item>
    </style>
</resources>
"""


def _make_main_activity(pkg: str, start_url: str, bg_hex: str) -> str:
    return f"""package {pkg};

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class MainActivity extends Activity {{
    private static final String START_URL = "{start_url}";
    private static final int FILE_REQ = 1001;
    private WebView webView;
    private ValueCallback<Uri[]> fileCb;

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
        w.setStatusBarColor(Color.parseColor("{bg_hex}"));
        w.setNavigationBarColor(Color.parseColor("{bg_hex}"));

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("{bg_hex}"));
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        setContentView(webView);

        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowFileAccessFromFileURLs(true);
        s.setAllowUniversalAccessFromFileURLs(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {{
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }}

        webView.setWebViewClient(new WebViewClient() {{
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {{
                Uri uri = request.getUrl();
                String u = uri != null ? uri.toString() : "";
                if (u.startsWith("file://") || u.startsWith(START_URL)) return false;
                if (u.startsWith("http://") || u.startsWith("https://")) {{
                    try {{ startActivity(new Intent(Intent.ACTION_VIEW, uri)); return true; }} catch (Exception ignored) {{}}
                }}
                return false;
            }}
        }});

        webView.setWebChromeClient(new WebChromeClient() {{
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> cb, FileChooserParams params) {{
                if (fileCb != null) fileCb.onReceiveValue(null);
                fileCb = cb;
                Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("*/*");
                try {{ startActivityForResult(Intent.createChooser(i, "Select File"), FILE_REQ); return true; }}
                catch (Exception e) {{ fileCb = null; return false; }}
            }}
        }});
        webView.loadUrl(START_URL);
    }}

    @Override
    protected void onActivityResult(int req, int res, Intent data) {{
        super.onActivityResult(req, res, data);
        if (req == FILE_REQ && fileCb != null) {{
            Uri[] out = (res == RESULT_OK && data != null && data.getData() != null) ? new Uri[]{{data.getData()}} : null;
            fileCb.onReceiveValue(out);
            fileCb = null;
        }}
    }}

    @Override
    public void onBackPressed() {{
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }}
}}
"""


ICON_GEN_PY = """#!/usr/bin/env python3
import math, os, struct, zlib
SIZES = {"mipmap-mdpi": 48, "mipmap-hdpi": 72, "mipmap-xhdpi": 96, "mipmap-xxhdpi": 144, "mipmap-xxxhdpi": 192}
def write_png(p, w, h, rgba):
    def ch(t, d): return struct.pack("!I", len(d)) + t + d + struct.pack("!I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = bytearray()
    for y in range(h): raw.append(0); raw.extend(rgba[y*w*4:(y+1)*w*4])
    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(b"\\x89PNG\\r\\n\\x1a\\n" + ch(b"IHDR", ihdr) + ch(b"IDAT", zlib.compress(bytes(raw), 9)) + ch(b"IEND", b""))
def make_icon(sz):
    buf = bytearray(sz * sz * 4); cx = cy = (sz - 1) / 2.0; r_max = sz * 0.48; corner = sz * 0.24
    for y in range(sz):
        for x in range(sz):
            nx, ny = (x - cx) / (sz * 0.5), (y - cy) / (sz * 0.5)
            dx, dy = abs(x - cx) - (r_max - corner), abs(y - cy) - (r_max - corner)
            sdf = math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - corner
            if sdf > 1.0: continue
            a = 1.0 if sdf < -1.0 else max(0.0, min(1.0, (1.0 - sdf) * 0.5))
            t = max(0.0, min(1.0, (nx + ny + 1.4) / 2.8))
            rad = math.hypot(nx, ny); glow = math.exp(-(rad**2)/0.3); sd = abs(nx)**0.58 + abs(ny)**0.58
            star = 1.0 if sd < 0.6 else max(0.0, 1.0 - (sd - 0.6) * 14.0)
            i = (y * sz + x) * 4
            buf[i] = min(255, int(18 + 38*(1-t) + glow*70 + star*220))
            buf[i+1] = min(255, int(24 + 48*t + glow*100 + star*235))
            buf[i+2] = min(255, int(44 + 95 + glow*140 + star*255))
            buf[i+3] = int(a * 255)
    return bytes(buf)
for f, s in SIZES.items(): write_png(f"app/res/{f}/ic_launcher.png", s, s, make_icon(s))
"""


def _make_workflow(apk_slug: str, pkg_path: str, tag: str) -> str:
    return f"""name: Build Android APK

on:
  push:
    branches: [ main ]
  workflow_dispatch:

permissions:
  contents: write

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Compile & Sign APK
        run: |
          set -euo pipefail
          python3 gen_icon.py
          SDK="$ANDROID_HOME"
          BT=$(ls -d "$SDK"/build-tools/34.* "$SDK"/build-tools/35.* "$SDK"/build-tools/* 2>/dev/null | tail -n 1)
          PLAT=$(ls -d "$SDK"/platforms/android-34/android.jar "$SDK"/platforms/android-*/android.jar 2>/dev/null | tail -n 1)
          mkdir -p build/gen build/obj build/dex build/res_flat
          "$BT/aapt2" compile --dir app/res -o build/res_flat/res.zip
          "$BT/aapt2" link -I "$PLAT" --manifest app/AndroidManifest.xml -A app/assets --java build/gen -o build/unaligned.apk build/res_flat/res.zip
          javac -source 11 -target 11 -classpath "$PLAT" -d build/obj app/src/{pkg_path}/MainActivity.java build/gen/{pkg_path}/R.java
          "$BT/d8" --lib "$PLAT" --output build/dex $(find build/obj -name "*.class")
          (cd build/dex && zip -u ../unaligned.apk classes.dex)
          "$BT/zipalign" -f -p 4 build/unaligned.apk build/aligned.apk
          keytool -genkeypair -v -keystore release.keystore -alias appkey -keyalg RSA -keysize 2048 -validity 10000 -storepass myagent2026 -keypass myagent2026 -dname "CN={apk_slug}, O=MyAgent"
          "$BT/apksigner" sign --ks release.keystore --ks-key-alias appkey --ks-pass pass:myagent2026 --key-pass pass:myagent2026 --out "{apk_slug}.apk" build/aligned.apk
          "$BT/apksigner" verify "{apk_slug}.apk"
      - name: Publish APK Release
        uses: softprops/action-gh-release@v2
        with:
          tag_name: {tag}
          name: "{apk_slug} ({tag})"
          files: "{apk_slug}.apk"
"""


def trigger_cloud_apk_build(
    token: str,
    app_name: str,
    html_content: str,
    package_id: str = "",
    url_override: str = "",
    bg_hex: str = "#131418",
    repo_name: str = "my-agent-apk-builder",
) -> dict[str, Any]:
    if not token:
        return {"error": "GITHUB_TOKEN not configured yet. Ask user to add their GitHub Personal Access Token (repo + workflow scope)."}

    # 1) Identify GitHub username
    me = _gh_req("GET", "/user", token)
    owner = me.get("login")
    if not owner:
        return {"error": "Could not authenticate GitHub token."}

    # 2) Ensure builder repo exists (private so user's apps stay private!)
    try:
        _gh_req("GET", f"/repos/{owner}/{repo_name}", token)
    except urllib.error.HTTPError as he:
        if he.code == 404:
            _gh_req("POST", "/user/repos", token, {
                "name": repo_name,
                "private": True,
                "auto_init": True,
                "description": "Cloud Android APK Builder powered by My Agent + GitHub Actions",
            })
            time.sleep(2.0)
        else:
            return {"error": f"GitHub repo error: HTTP {he.code}"}

    slug = re.sub(r"[^a-zA-Z0-9]+", "", app_name) or "CustomApp"
    pkg = package_id.strip() or f"com.myagent.{slug.lower()[:18]}"
    pkg = re.sub(r"[^a-z0-9._]", "", pkg.lower())
    if pkg.count(".") < 2:
        pkg = f"com.myagent.{slug.lower()[:18]}"
    pkg_path = pkg.replace(".", "/")
    tag = f"v-{slug.lower()[:14]}-{int(time.time())}"
    start_url = url_override.strip() if url_override.strip().startswith(("http://", "https://")) else "file:///android_asset/index.html"

    # 3) Push project files cleanly via GitHub Contents API
    files = [
        ("app/AndroidManifest.xml", _make_manifest(app_name, pkg)),
        ("app/res/values/styles.xml", _make_styles(bg_hex)),
        (f"app/src/{pkg_path}/MainActivity.java", _make_main_activity(pkg, start_url, bg_hex)),
        ("app/assets/index.html", html_content or f"<html><body style='background:{bg_hex};color:#fff;font-family:sans-serif;padding:24px;'><h2>{app_name}</h2></body></html>"),
        ("gen_icon.py", ICON_GEN_PY),
        (".github/workflows/build-apk.yml", _make_workflow(slug, pkg_path, tag)),
    ]
    for fpath, content in files:
        _put_file(owner, repo_name, fpath, content, token, f"Build {app_name} ({tag})")

    return {
        "ok": True,
        "owner": owner,
        "repo": repo_name,
        "tag": tag,
        "apk_filename": f"{slug}.apk",
        "actions_url": f"https://github.com/{owner}/{repo_name}/actions",
        "message": f"GitHub Actions cloud build started for {app_name} ({slug}.apk)! Usually finishes in 45–90 seconds. Call check_apk_build(tag='{tag}') to fetch the direct download link.",
    }


def check_cloud_apk_build(token: str, tag: str, apks_dir: Path, repo_name: str = "my-agent-apk-builder") -> dict[str, Any]:
    if not token:
        return {"error": "GITHUB_TOKEN not configured."}
    me = _gh_req("GET", "/user", token)
    owner = me.get("login")

    # Check if release for tag is already published!
    try:
        rel = _gh_req("GET", f"/repos/{owner}/{repo_name}/releases/tags/{tag}", token)
        assets = rel.get("assets") or []
        for a in assets:
            if str(a.get("name", "")).endswith(".apk"):
                apk_name = a["name"]
                asset_api_url = a["url"]
                # Download signed APK from private GitHub release to VPS static/apks for 1-tap phone download!
                req = urllib.request.Request(
                    asset_api_url,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/octet-stream",
                        "User-Agent": "MyAgent-APK-Builder/1.0",
                    },
                )
                apks_dir.mkdir(parents=True, exist_ok=True)
                dest = apks_dir / apk_name
                with urllib.request.urlopen(req, timeout=40) as r:
                    dest.write_bytes(r.read())
                return {
                    "ok": True,
                    "status": "completed",
                    "apk_name": apk_name,
                    "size_kb": round(dest.stat().st_size / 1024, 1),
                    "download_url": f"http://cloud-server:8088/download/apks/{apk_name}",
                    "github_release_url": rel.get("html_url", ""),
                }
    except urllib.error.HTTPError as he:
        if he.code != 404:
            return {"error": f"GitHub release check failed: HTTP {he.code}"}

    # Otherwise check latest workflow run status
    try:
        runs = _gh_req("GET", f"/repos/{owner}/{repo_name}/actions/runs?per_page=3", token).get("workflow_runs") or []
        if runs:
            r0 = runs[0]
            return {
                "ok": True,
                "status": r0.get("status"),
                "conclusion": r0.get("conclusion"),
                "run_url": r0.get("html_url"),
                "note": "Build is still running on GitHub Actions (~45-90s total). Check again in 20 seconds.",
            }
    except Exception as exc:
        return {"error": str(exc)}
    return {"ok": True, "status": "queued"}
