# Making a release

1. Merge what goes in, and see that the **Amiga disks**, **Arcade version**, **Web build** and **Android APK** runs on main are green.
2. Play it: at least the first region on an A1200 or THEA1200 with a real Kickstart 3.1, and a boss in the browser and
   on a phone.
3. Update [release-notes.md](release-notes.md), and `version/code` (one higher each time) and `version/name` in
   `godot/export_presets.cfg`.
4. In GitHub, **Actions > Release > Run workflow**, with the version, such as `1.0.0`. It builds everything, checks that
   no Kickstart ROM or key slipped in, and makes a **draft** release with the Amiga 1200 and 500 disks and a zip of the
   web version. The arcade version is in unless you untick it. The Android
   app is left out until there is a private signing key (below): then tick its box, and put it back in the README's table.
5. Look the draft over and press **Publish**. Until then only the repository's own people can see it,
   and the links in it don't work. The README's download links go to the newest published release by themselves, as long
   as its files keep their names.
6. Put the same web version online: [cloudflare-pages.md](cloudflare-pages.md).

## The Android signing key

`godot/keys/debug.keystore` is a debug key and its password is public, so anyone can sign an app that replaces one
signed with it. It is fine for test builds, not for a release. Make a private key once, and keep a copy somewhere
safe, because updates must be signed with the same one:

```sh
keytool -genkeypair -v -keystore fireblade-release.keystore -alias fireblade -keyalg RSA -keysize 4096 -validity 10000
base64 -w0 fireblade-release.keystore      # the text for ANDROID_KEYSTORE_B64
```

Then add three secrets in the repository's **Settings > Secrets and variables > Actions**: `ANDROID_KEYSTORE_B64`,
`ANDROID_KEYSTORE_PASSWORD` and `ANDROID_KEY_ALIAS` (`fireblade`). The Release workflow uses them when they are there,
and the debug key when they aren't. A phone that has a debug-signed build must uninstall it first.

## When the engine version changes

Change `GODOT_VERSION` in the three workflows that have it (`amiga.yml`, `android.yml`, `web.yml`), then write the engine's notices again:

```sh
godot --headless --path godot -s "$PWD/tools/assets/godot_licences.gd" -- shared/licences.txt
```

## The first time: the public repository

The game was developed in a private repository. The public one starts from the finished game with one clean commit:

1. Finish the playtest and merge what it turns up.
2. `tools/release/public_snapshot.sh ../fireblade-public` makes the new repository on disk, from `origin/main`, and checks it.
3. Create the repository on GitHub, still private, and push `main` to it. The web and Android builds then make their
   "latest main" releases by themselves, if the account has Actions minutes left for private repositories.
4. If there is an `android-latest` release, delete it and its tag: it is signed with the public debug key. (Once the
   repository is public, the build doesn't make it again.) Look everything over, and make the repository public in
   **Settings > General > Danger Zone**. Actions is free from then on.
5. Run each workflow once (**Actions >** its name **> Run workflow**), then the Release workflow, and publish its draft.
