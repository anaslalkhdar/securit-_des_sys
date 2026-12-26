$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$java17 = "C:\Program Files\Microsoft\jdk-17.0.19.10-hotspot"
if (Test-Path $java17) {
    $env:JAVA_HOME = $java17
    $env:Path = "$env:JAVA_HOME\bin;" + $env:Path
}
$env:KEYCLOAK_ADMIN = "admin"
$env:KEYCLOAK_ADMIN_PASSWORD = "admin"
Set-Location "$root\keycloak-19.0.3\bin"
.\kc.bat start-dev --http-port=8080
