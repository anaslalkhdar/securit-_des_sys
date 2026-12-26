$ErrorActionPreference = "Stop"
$base = "http://localhost:8080"
$realm = "bdcc-realm"

function Get-AdminToken {
    $body = @{
        grant_type = "password"
        client_id  = "admin-cli"
        username   = "admin"
        password   = "admin"
    }
    $token = Invoke-RestMethod -Method Post -Uri "$base/realms/master/protocol/openid-connect/token" -Body $body -ContentType "application/x-www-form-urlencoded"
    return $token.access_token
}

function Invoke-Kc {
    param(
        [string]$Method,
        [string]$Uri,
        [object]$Body = $null
    )
    $headers = @{ Authorization = "Bearer $(Get-AdminToken)" }
    if ($null -eq $Body) {
        return Invoke-RestMethod -Method $Method -Uri $Uri -Headers $headers
    }
    if ($Body -is [System.Array]) {
        $json = ConvertTo-Json -InputObject @($Body) -Depth 10
        if (-not $json.TrimStart().StartsWith("[")) {
            $json = "[$json]"
        }
    } else {
        $json = ConvertTo-Json -InputObject $Body -Depth 10
    }
    return Invoke-RestMethod -Method $Method -Uri $Uri -Headers $headers -Body $json -ContentType "application/json"
}

Write-Host "Configuring realm $realm ..."

$existing = $null
try {
    $existing = Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm"
} catch {
    $existing = $null
}

if (-not $existing) {
    Invoke-Kc -Method Post -Uri "$base/admin/realms" -Body @{
        realm   = $realm
        enabled = $true
        registrationAllowed = $false
    } | Out-Null
    Write-Host "Realm created"
} else {
    Write-Host "Realm already exists"
}

foreach ($roleName in @("USER", "ADMIN")) {
    try {
        Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm/roles/$roleName" | Out-Null
        Write-Host "Role $roleName already exists"
    } catch {
        Invoke-Kc -Method Post -Uri "$base/admin/realms/$realm/roles" -Body @{ name = $roleName } | Out-Null
        Write-Host "Role $roleName created"
    }
}

function Ensure-Client {
    param(
        [string]$ClientId,
        [bool]$PublicClient,
        [bool]$ServiceAccounts
    )
    $clients = Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm/clients?clientId=$ClientId"
    if ($clients.Count -gt 0) {
        Write-Host "Client $ClientId already exists"
        return $clients[0]
    }
    $payload = @{
        clientId                     = $ClientId
        name                         = $ClientId
        enabled                      = $true
        protocol                     = "openid-connect"
        publicClient                 = $PublicClient
        directAccessGrantsEnabled    = $true
        standardFlowEnabled          = $true
        implicitFlowEnabled          = $false
        serviceAccountsEnabled       = $ServiceAccounts
        redirectUris                 = @("http://localhost:4200", "http://localhost:4200/*")
        webOrigins                   = @("http://localhost:4200", "+")
        attributes                   = @{
            "pkce.code.challenge.method" = "S256"
            "post.logout.redirect.uris"  = "http://localhost:4200##http://localhost:4200/*"
        }
    }
    Invoke-Kc -Method Post -Uri "$base/admin/realms/$realm/clients" -Body $payload | Out-Null
    $created = Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm/clients?clientId=$ClientId"
    Write-Host "Client $ClientId created"
    return $created[0]
}

$backendClient = Ensure-Client -ClientId "ecom-client" -PublicClient $false -ServiceAccounts $true
$angularClient = Ensure-Client -ClientId "ecom-client-ang" -PublicClient $true -ServiceAccounts $false

$secret = Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm/clients/$($backendClient.id)/client-secret"
Write-Host "ecom-client secret generated"

function Ensure-User {
    param(
        [string]$Username,
        [string]$Email,
        [string]$FirstName,
        [string]$LastName,
        [string[]]$Roles
    )
    $users = Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm/users?username=$Username&exact=true"
    if ($users.Count -eq 0) {
        Invoke-Kc -Method Post -Uri "$base/admin/realms/$realm/users" -Body @{
            username      = $Username
            enabled       = $true
            email         = $Email
            firstName     = $FirstName
            lastName      = $LastName
            emailVerified = $true
        } | Out-Null
        $users = Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm/users?username=$Username&exact=true"
        Write-Host "User $Username created"
    } else {
        Write-Host "User $Username already exists"
    }
    $userId = $users[0].id
    Invoke-Kc -Method Put -Uri "$base/admin/realms/$realm/users/$userId/reset-password" -Body @{
        type      = "password"
        value     = "1234"
        temporary = $false
    } | Out-Null

    $roleReps = @()
    foreach ($roleName in $Roles) {
        $roleReps += Invoke-Kc -Method Get -Uri "$base/admin/realms/$realm/roles/$roleName"
    }
    Invoke-Kc -Method Post -Uri "$base/admin/realms/$realm/users/$userId/role-mappings/realm" -Body $roleReps | Out-Null
    Write-Host "Roles assigned to ${Username}: $($Roles -join ', ')"
}

Ensure-User -Username "user1" -Email "user1@gmail.com" -FirstName "Mohamed" -LastName "Youssfi" -Roles @("USER", "ADMIN")
Ensure-User -Username "user2" -Email "user2@gmail.com" -FirstName "Yassine" -LastName "Elyoussfi" -Roles @("USER")

$outDir = Join-Path $PSScriptRoot "..\docs\outputs"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$secretFile = Join-Path $outDir "client-secret.local.txt"
Set-Content -Path $secretFile -Value $secret.value -NoNewline
Write-Host "Setup completed. Secret stored in docs/outputs/client-secret.local.txt"
