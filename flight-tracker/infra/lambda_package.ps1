$ErrorActionPreference = "Stop"

$LambdaDir = Resolve-Path "$PSScriptRoot\..\lambda"
$PackageDir = "$LambdaDir\package"

Write-Host "Cleaning package dir..."
if (Test-Path $PackageDir) { Remove-Item -Recurse -Force $PackageDir }
New-Item -ItemType Directory -Force $PackageDir | Out-Null

Write-Host "Installing dependencies..."
pip install -r "$LambdaDir\requirements.txt" -t $PackageDir --quiet

Write-Host "Copying source files..."
Copy-Item "$LambdaDir\*.py" $PackageDir
Copy-Item -Recurse "$LambdaDir\provider" $PackageDir

Write-Host "Done. Package ready at $PackageDir"
Write-Host "Now run: cd infra && terraform apply"
