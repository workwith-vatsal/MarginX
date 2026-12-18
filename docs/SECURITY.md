# MarginX access and recovery

## Sharing the site

Share [the recruiter demo](https://marginx-fmc6.onrender.com/demo/). It permits analysis, downloads and temporary scenarios on the built-in 2025 sample. The server checks the full sample digest, generator version, seed and synthetic flag. Uploaded datasets are excluded. If the original sample is absent, the demo has no data. An administrator can use the separate workspace at the site root. Keep the administrator password private. A guest page in an administrator's browser does not sign the administrator out.

The hosted app requires HTTPS. Keep the unauthenticated development servers on loopback. The application uses HTTP Basic authentication for one administrator. Use a unique, generated password stored in Render, use a private browser window for administration, and close the entire private session afterward. Rotate the secret in Render and redeploy if exposed. Enable MFA on the GitHub, Render and Neon accounts. The app itself does not issue individual accounts or MFA challenges.

## Operational limits

- The service allows ten failed administrator credentials in a rolling minute. Further credential submissions receive HTTP 429 with a retry interval until a slot expires. Empty login prompts do not consume the limit. This shared cooldown can temporarily delay the owner.
- A single process allows 180 demo API requests per rolling minute across all visitors, with at most two concurrent calculations. The demo caches one verified sample in memory. Restarts clear counters and cached data. These controls do not guarantee availability under sustained traffic.
- The browser policy restricts scripts to the site in the dashboard, blocks framing and disables camera, microphone, geolocation and payment access. FastAPI's administrator-only documentation has an exception for its generated scripts and jsDelivr.
- [Dependabot alerts](https://github.com/workwith-vatsal/MarginX/security/dependabot) are enabled for repository maintainers. Review alerts and test updates before deploying. Each maintainer controls their notification delivery. No automatic upgrades or paid monitoring are required.

## Backup before data changes

Backups are manual. Use a trusted workstation, an encrypted private folder outside Git, the project's Python environment and PostgreSQL client tools matching the server major version or newer. Use a direct, unpooled Neon connection with SSL. Never paste a database URL into a command line, issue, screenshot or chat. The following PowerShell commands run from the repository root. The script prompts for the URL without echoing it.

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
