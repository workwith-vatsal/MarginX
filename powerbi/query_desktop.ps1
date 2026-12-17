# Windows PowerShell 5.1. Supply the port of the open MarginX Desktop model.
param([Parameter(Mandatory)][ValidateRange(1,65535)][int]$Port)
$folder = Join-Path $PSScriptRoot '..\data\PowerBI\checks'
New-Item -ItemType Directory -Path $folder -Force | Out-Null
$ErrorActionPreference = 'Stop'
$bin = Join-Path (Get-AppxPackage Microsoft.MicrosoftPowerBIDesktop).InstallLocation 'bin'
[void][Reflection.Assembly]::LoadFrom((Join-Path $bin 'Microsoft.PowerBI.AdomdClient.dll'))
$conn = [Microsoft.AnalysisServices.AdomdClient.AdomdConnection]::new("Data Source=localhost:$Port;Integrated Security=SSPI")
$conn.Open()
try {
    function Export-ModelQuery([string]$Name, [string]$Query) {
        $cmd = $conn.CreateCommand()
        $cmd.CommandText = $Query
        $reader = $cmd.ExecuteReader()
        $table = @(
            try {
                while ($reader.Read()) {
                    $record = [ordered]@{}
                    for ($i=0; $i -lt $reader.FieldCount; $i++) {
                        $record[$reader.GetName($i)] = $reader.GetValue($i)
                    }
                    [pscustomobject]$record
                }
            } finally { $reader.Close() }
        )
        $table | Export-Csv -LiteralPath (Join-Path $folder "$Name.csv") -NoTypeInformation -Encoding UTF8
        Write-Output "$Name rows = $($table.Count)"
    }
    $measures = Get-Content (Join-Path $PSScriptRoot 'Measures.dax') | ForEach-Object {
        if ($_ -match '^(?!VAR )([A-Za-z ]+) =') { $Matches[1] }
    }
    $fields = ($measures | ForEach-Object { '"'+$_+'", ['+$_+']' }) -join ', '
    Export-ModelQuery 'totals' ('EVALUATE ROW("Lines", COUNTROWS(FactLine), "Orders", COUNTROWS(FactOrder), '+$fields+')')
    Export-ModelQuery 'months' ('EVALUATE SUMMARIZECOLUMNS(DimDate[year_month], '+$fields+') ORDER BY DimDate[year_month]')
    Export-ModelQuery 'products' ('EVALUATE SUMMARIZECOLUMNS(DimProduct[product_id], '+$fields+')')
    Export-ModelQuery 'regions' ('EVALUATE SUMMARIZECOLUMNS(DimLocation[state], '+$fields+')')
    Export-ModelQuery 'failed' ('EVALUATE CALCULATETABLE(ROW('+$fields+'), FactLine[method]="cod", FactLine[status]="failed")')
    Export-ModelQuery 'relationships' 'SELECT * FROM $SYSTEM.TMSCHEMA_RELATIONSHIPS'
    Export-ModelQuery 'measures' 'SELECT [Name], [Expression] FROM $SYSTEM.TMSCHEMA_MEASURES'
} finally { $conn.Close() }
