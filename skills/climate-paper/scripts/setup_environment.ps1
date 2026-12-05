param(
    [string]$Conda = 'conda',
    [string]$Environment = 'climate-paper',
    [string]$Font
)

$ErrorActionPreference = 'Stop'
if (-not (Get-Command -Name $Conda -ErrorAction SilentlyContinue)) {
    throw 'Conda could not be found. Install Miniforge and run this from an initialized PowerShell, or pass -Conda with the path to conda.exe.'
}

$config = Join-Path $PSScriptRoot 'environment.yml'
$envJson = & $Conda env list --json
if ($LASTEXITCODE) { throw 'Unable to list Conda environments.' }
$knownNames = ($envJson | Out-String | ConvertFrom-Json).envs |
    ForEach-Object { Split-Path -Leaf $_ }
if ($Environment -notin $knownNames) {
    & $Conda env create --name $Environment --file $config
    if ($LASTEXITCODE) { throw 'Environment creation failed. See Conda output above.' }
}

$probe = Join-Path $PSScriptRoot 'check_runtime.py'
$runtimeArgs = @('--stage', 'all')
if ($Font) { $runtimeArgs += @('--font', $Font) }
& $Conda run --name $Environment --no-capture-output python -B -X utf8 $probe @runtimeArgs
if ($LASTEXITCODE) { throw 'Runtime checks failed. See the errors in the probe output.' }
