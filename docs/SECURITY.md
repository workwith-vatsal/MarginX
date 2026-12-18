# MarginX access and recovery

## Sharing the site

Share [the recruiter demo](https://marginx-fmc6.onrender.com/demo/). It permits analysis, downloads and temporary scenarios on the built-in 2025 sample. The server checks the full sample digest, generator version, seed and synthetic flag. Uploaded datasets are excluded. If the original sample is absent, the demo has no data. An administrator can use the separate workspace at the site root. Keep the administrator password private. A guest page in an administrator's browser does not sign the administrator out.

The hosted app requires HTTPS. Keep the unauthenticated development servers on loopback. Enroll the sole administrator immediately. Until setup, the first person with the Render-generated password can enroll. At the site root enter that password and leave the code blank. Scan the locally generated QR, store all five recovery codes offline and confirm within ten minutes with the current six-digit code. No workspace session is issued until confirmation. Later logins require both factors. Use Settings to sign out. Sessions expire after eight hours or a service restart.

The hosted startup creates a separate marginx_admin table. The server encrypts the authenticator seed with a key derived from the random Render password and stores recovery code hashes and the last accepted time step. Keep the generated password strong and unique. After password rotation or loss of the authenticator, enter the current password plus one recovery code. Confirming a replacement invalidates all previous codes and sessions. Without recovery codes, database owner intervention is required. After restoring an older backup, rotate the password and enroll again using a code valid at backup time before reopening access. Protect GitHub, Render and Neon accounts with MFA.

## Replace administrator recovery codes

Available in the hosted build that includes Milestone 8. If the authenticator still works, replace lost recovery codes before changing the Render password.

1. Sign in to the administrator workspace. Open **Settings → Recovery codes → Replace recovery codes**.
2. Enter the current administrator password and a fresh six-digit authenticator code. If you just signed in, wait for the next code. Choose **Generate five codes**. A recovery code cannot authorize this change.
3. Save all five codes privately in a password manager or on paper. The preview appears once for up to five minutes, bounded by the session lifetime. Never paste the codes into chat or share a screenshot.
4. Check **I have saved all five codes** and select **Activate new codes**. Wait for the success message before retiring old copies. Keep the existing authenticator entry.

The server stores only hashes of the proposed codes in memory and binds the preview to the session. Cancellation, expiration, logout or restarting the service before confirmation leaves the active set intact. Preparing a new preview in the same session supersedes the previous preview. Activation replaces all five hashes together and clears other pending previews and unfinished recovery setups. It preserves the enrolled authenticator.

If the connection drops during activation, keep both sets private. Repeat the replacement with a fresh authenticator code and keep the final confirmed set. If you have lost both your authenticator and all recovery codes, this feature cannot restore access.

## Operational limits

- The service allows ten failed credentials or pending enrollment submissions in a rolling minute, including failed recovery-code replacement checks. Further credential submissions receive HTTP 429 with a retry interval until a slot expires. Empty login prompts do not consume the limit. This shared cooldown can temporarily delay the owner.
- A single process allows 180 demo API requests per rolling minute across all visitors, with at most two concurrent calculations. The demo caches one verified sample in memory. Restarts clear counters and cached data. These controls do not guarantee availability under sustained traffic.
- The browser policy restricts scripts to the site in the dashboard, blocks framing and disables camera, microphone, geolocation and payment access. FastAPI's administrator-only documentation has an exception for its generated scripts and jsDelivr.
- [Dependabot alerts](https://github.com/workwith-vatsal/MarginX/security/dependabot) are enabled for repository maintainers. Review alerts and test updates before deploying. Each maintainer controls their notification delivery. No automatic upgrades or paid monitoring are required.

## Scheduled backups

The [Actions workflow](../.github/workflows/backup.yml) targets 21:17 UTC daily (02:47 India time the next day). It runs only on public main using a [standard runner](https://docs.github.com/en/billing/concepts/product-billing/github-actions). It streams a PostgreSQL 18 custom dump into age. Only encrypted files are uploaded. Anyone can download the ciphertext for seven days. Keep an independent offline copy and check Actions regularly. GitHub can delay schedules or [disable them after 60 days of repository inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

1. Generate an age X25519 key privately with age-keygen. Keep the identity file outside Git and copy it to secure offline storage. Set the Actions variable `MARGINX_BACKUP_RECIPIENT` to the public age1 recipient only.
2. Set the Actions secret `MARGINX_BACKUP_URL` to a direct Neon PostgreSQL SSL URL. Prefer a dedicated backup role with read access to all application tables and sequences. Restrict repository write access and review workflow changes. No private decryption key belongs on GitHub.
3. Run **Encrypted database backup** on main. Rehearsal uses a disposable database and does not back up Neon. Download the artifact from a successful production run and extract it into the private recovery directory. Check the run and commit before restoring. Encryption alone does not identify the sender.
4. Install the development requirements. From the project root, use the following commands with the private identity at `$HOME/MarginX-private/recovery/backup.key`. Decryption holds the archive in memory. Use an unused destination on encrypted storage.

```powershell
$folder = Join-Path $HOME "MarginX-private/recovery"
$archive = Join-Path $folder "recovered.dump"
.\.venv\Scripts\python.exe backend/decrypt_backup.py "$folder/marginx.dump.age" $archive
```

Follow the fresh database recovery steps below with PostgreSQL 18 client tools. Keep the key separate from downloads. Loss of the private key makes old backups unreadable.

## Backup before data changes

For an additional manual snapshot, follow these steps. Use a trusted workstation, an encrypted private folder outside Git, the project's Python environment and PostgreSQL client tools matching the server major version or newer. Use a direct, unpooled Neon connection with SSL. Never paste a database URL into a command line, issue, screenshot or chat. The following PowerShell commands run from the repository root. The script prompts for the URL without echoing it.

```powershell
$env:PG_BIN = "C:\Program Files\PostgreSQL\17\bin"
$archive = Join-Path $HOME ("MarginX-private\snapshot-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".dump")
.\.venv\Scripts\python.exe backend/maintenance.py backup $archive
```

Keep the dump and its SHA-256 file together. A dump contains all application data and is not encrypted by the script. Protect the files with encrypted storage. Back up after important imports and before deletions or migrations. Retain a known-good copy separately. The script never overwrites an existing archive. An interrupted backup without its checksum is incomplete.

## Recover to a fresh database

1. Provision an **empty** PostgreSQL database locally or within existing free allowances. Use a new database name. Keep the original untouched.
2. Use only your own trusted dump. A checksum detects accidental damage and does not establish who created a dump. Run the following command and enter the **target** URL at the hidden prompt.

   ```powershell
   .\.venv\Scripts\python.exe backend/maintenance.py restore $archive
   ```

3. The tool verifies the checksum, checks for existing user tables and views, then restores in one transaction without dropping objects or restoring server roles and grants. Review the target's permissions separately.
4. Check the restored dataset catalog, digest, order count and contribution against pre-backup records. For the 2025 demo, expect 12,000 orders, INR 19,874,152.00 net sales and INR 4,982,802.66 contribution.
5. Only after validation, switch Render's database setting to the recovered database if needed. Retain the previous URL securely for rollback. Redeploy and verify the demo, administrator login, reports and health endpoint. Test the procedure periodically.
