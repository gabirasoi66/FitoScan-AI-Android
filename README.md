# FitoScan–AI Android

Baza codului sursă: **V1.11.1 – Corectare interfață**, conform [commitului din 8 octombrie 2026](https://github.com/gabirasoi66/FitoScan-AI-Android/commit/7dcc0369f93f0d807efb3de027e2ae74908a1f93).
Versiunea proiectului și versiunea pachetului Android sunt distincte. În `app/build.gradle.kts`, pachetul are `versionName = "1.0"` și `versionCode = 1`.

## Scanarea pe telefon

În ecranul **Scanare plantă**, puteți adăuga până la patru fotografii în total. În candidatul din ramura `validare/galerie-multipla-v1.11.1`, selectorul din galerie permite selecția simultană și cumulativă a maximum patru fotografii; URI-urile deja adăugate sunt omise. Puteți verifica previzualizările și elimina fotografiile individual sau pe toate odată.

În candidatul separat `validare/camera-fileprovider-2026-11-30`, captura delegată folosește un FileProvider neexportat, cu acces temporar strict la subdirectorul privat `cache/camera/`. Capturile anulate sau fără fișier sunt respinse; limita cumulativă de patru fotografii rămâne aplicată. Permisiunea CAMERA nu este declarată, deoarece aplicația delegă capturarea unei aplicații de cameră externe. Compilarea și validarea efectivă a camerei, inclusiv testele de regresie ale galeriei pe acest candidat, rămân de confirmat.

## Validarea candidatului galerie multiplă

- Codul galeriei: [d154666](https://github.com/gabirasoi66/FitoScan-AI-Android/commit/d1546660919e9712195d3332f8142cd50ed3c986), [PR #1](https://github.com/gabirasoi66/FitoScan-AI-Android/pull/1).
- 6/6 teste Robolectric API 35, conform raportului din 28.11.2026.
- 11/11 verificări în selectorul Android real pe fiecare dintre [Android 15/API 35](https://github.com/gabirasoi66/FitoScan-AI-Android/actions/runs/46242052635) și [Android 16/API 36](https://github.com/gabirasoi66/FitoScan-AI-Android/actions/runs/46277102003), inclusiv miniaturi, limită cumulativă, duplicate, anulare, eliminare și mod avion.
- Testarea pe telefon fizic, API mai vechi, camera și analiza end-to-end rămân deschise. Rezultatele galeriei de mai sus aparțin candidatului d154666, nu noului patch de cameră. Compatibilitatea minimă declarată nu înseamnă validarea tuturor dispozitivelor.
- APK debug candidat, nu release public. APK-urile construite în CI nu au aceeași amprentă binară ca APK-ul candidat arhivat; sursa aplicației și configurația build au fost comparate în CI cu d154666.

## Analiza AI

Aplicația pregătește fotografiile pe dispozitiv cu `ImagePreprocessor`, construiește cererea prin `AnalysisContract` și o trimite prin `ApiTransport` către backend-ul FitoScan, configurat în `NetworkConfig`. Selectarea fișierelor locale, previzualizarea și eliminarea lor funcționează independent de serviciul de analiză. Diagnosticul AI necesită o conexiune la internet și un backend HTTPS funcțional. Cheia furnizorului AI și celelalte secrete de serviciu se păstrează exclusiv pe server.

## Compilarea și instalarea APK-ului

Proiectul configurează `minSdk = 26` și `compileSdk = 35`. Cu JDK 17, Gradle 9.6.0, Android SDK 35 și Build Tools 36.0.0, comanda de compilare din rădăcina proiectului este:

```sh
gradle :app:assembleDebug
```

Dacă buildul reușește, găsiți APK-ul de test în `app/build/outputs/apk/debug/app-debug.apk`. Instalați acest fișier pe un telefon sau emulator Android compatibil. Depozitul conține workflow-ul [Build FitoScan AI Android APK](.github/workflows/main.yml), declanșat la push pe `main` sau manual. Dacă acea rulare reușește, artefactul se numește `FitoScan-AI-debug-APK`. Workflow-ul folosește comanda `gradle` disponibilă pe runner. Depozitul nu include Gradle Wrapper (`gradlew`).
