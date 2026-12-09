# AERS Android app (Samsung S23 FE)

This project is prepared to package the existing React/Vite citizen SOS portal as an Android app using Capacitor. Build the APK on your Windows laptop with Android SDK installed.

## One-time setup (PowerShell)

1. Open VS Code terminal in `aers\frontend`.
2. Install Java/Android prerequisites only if missing: Android Studio SDK Platform + Build Tools, and JDK 17.
3. Run:

```powershell
npm install
npx cap add android
npm run build
npx cap sync android
npx cap open android
```

4. In Android Studio, select Build > Build Bundle(s) / APK(s) > Build APK(s). The debug APK is normally at `android\app\build\outputs\apk\debug\app-debug.apk`.
5. Install it by USB: from the AERS project root run `& "C:\Android\Sdk\platform-tools\adb.exe" install -r ".\frontend\android\app\build\outputs\apk\debug\app-debug.apk"`.

## Test with laptop-hosted backend

Keep FastAPI running on the laptop at port 8000. Then run:

```powershell
& "C:\Android\Sdk\platform-tools\adb.exe" reverse tcp:8000 tcp:8000
```

The Android build uses `http://127.0.0.1:8000` for the API. ADB reverse makes that address on the phone reach the laptop. GPS is requested by the native Capacitor Geolocation plugin. Grant location permission to AERS when Android asks.

## Notes

- This packages the existing AERS web UI as an installed Android app; it is not a native Kotlin rewrite.
- Admin and responder portals remain in the app bundle, while the People portal is the citizen SOS workflow.
- During this test the backend, SQLite database and Gemini key remain on the laptop. Do not expose the backend publicly.
- This is a simulation only. It does not call emergency services or dispatch real responders.
- If `npm install` fails, share the terminal output. Do not paste API keys into chat.
