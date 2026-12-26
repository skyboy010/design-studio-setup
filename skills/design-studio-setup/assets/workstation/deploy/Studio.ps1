[CmdletBinding()]
param(
 [ValidateSet('Check','Install','Remove','Skills','Status','Example','Inspect','Run','Result','Render')]
 [string] $Action='Check',
 [ValidateSet('blender','max','sketchup','ae','autocad','vray','corona')][string] $App='blender',
 [string] $Name,
 [string] $Sha256
)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$studio=Join-Path (Split-Path $PSScriptRoot -Parent) 'studio\studio.py'
$setup=Join-Path $PSScriptRoot 'setup.py'

function Resolve-StudioPython {
 $cfg=Join-Path $PSScriptRoot 'config.toml'
 if (Test-Path -LiteralPath $cfg) {
  $m=[regex]::Match((Get-Content -LiteralPath $cfg -Raw -Encoding UTF8), '(?m)^command\s*=\s*"([^"]+)"')
  if ($m.Success) {
   $cand=$m.Groups[1].Value -replace '/','\'
   if (Test-Path -LiteralPath $cand) { return @{ Exe=$cand; Prefix=@() } }
  }
 }
 $pyCmd=Get-Command py.exe -ErrorAction SilentlyContinue
 if ($pyCmd) {
  foreach ($ver in @('-3.12','-3')) {
   $null=& $pyCmd.Source $ver -I -B -c "import sys; raise SystemExit(0 if sys.version_info>=(3,12) and sys.maxsize>2**32 else 1)" 2>$null
   if ($LASTEXITCODE -eq 0) { return @{ Exe=$pyCmd.Source; Prefix=@($ver) } }
  }
 }
 $pythonCmd=Get-Command python.exe -ErrorAction SilentlyContinue
 if ($pythonCmd) {
  $null=& $pythonCmd.Source -I -B -c "import sys; raise SystemExit(0 if sys.version_info>=(3,12) and sys.maxsize>2**32 else 1)" 2>$null
  if ($LASTEXITCODE -eq 0) { return @{ Exe=$pythonCmd.Source; Prefix=@() } }
 }
 throw '64-bit Python 3.12 or later is required.'
}

$rt=Resolve-StudioPython
$pyArgs=@($rt.Prefix) + @('-I','-B','-X','utf8')
switch ($Action) {
 'Render' { & $rt.Exe @pyArgs $studio render_check $App }
 'Status' { & $rt.Exe @pyArgs $studio studio_status }
 'Example' { & $rt.Exe @pyArgs $studio run_example $App }
 'Inspect' { & $rt.Exe @pyArgs $studio inspect_script $App $Name }
 'Run' {
   if ($Sha256 -notmatch '^[a-f0-9]{64}$') { throw 'Review the exact local script first. Pass its SHA-256.' }
   & $rt.Exe @pyArgs $studio run_batch $App $Name $Sha256
 }
 'Result' { & $rt.Exe @pyArgs $studio job_result $App $Name }
 default { & $rt.Exe @pyArgs $setup $Action }
}
if ($LASTEXITCODE -ne 0) { throw "Studio task did not complete ($LASTEXITCODE)." }
