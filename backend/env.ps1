foreach ($line in Get-Content -LiteralPath "$PSScriptRoot/../.env") {
    if ($line -match '^(DATABASE_URL|TEST_DATABASE_URL)=(.+)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
