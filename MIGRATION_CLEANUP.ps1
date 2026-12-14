# Optional one-time cleanup after extracting this edition over an earlier Atlas project.
# Keeps: .env, .venv, backend/data, stored PDFs, SQLite conversations, Chroma vectors.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$oldTests = @(
  'backend\tests\test_no_thinking_payload.py',
  'backend\tests\test_structured_ollama.py',
  'backend\tests\test_thinking_cleanup.py'
)
foreach ($relative in $oldTests) {
  $target = Join-Path $PSScriptRoot $relative
  if (Test-Path -LiteralPath $target) {
    Remove-Item -LiteralPath $target -Force
    Write-Host "Removed obsolete test: $relative"
  }
}
Write-Host 'Cleanup complete. Local data and environment were left unchanged.'
