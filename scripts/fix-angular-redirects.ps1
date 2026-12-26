$ErrorActionPreference = "Stop"
$base = "http://localhost:8080"
$realm = "bdcc-realm"
$body = @{ grant_type="password"; client_id="admin-cli"; username="admin"; password="admin" }
$token = (Invoke-RestMethod -Method Post -Uri "$base/realms/master/protocol/openid-connect/token" -Body $body -ContentType "application/x-www-form-urlencoded").access_token
$headers = @{ Authorization = "Bearer $token" }
$clients = Invoke-RestMethod -Method Get -Uri "$base/admin/realms/$realm/clients?clientId=ecom-client-ang" -Headers $headers
$client = Invoke-RestMethod -Method Get -Uri "$base/admin/realms/$realm/clients/$($clients[0].id)" -Headers $headers

$attrs = @{}
if ($client.attributes) {
    $client.attributes.PSObject.Properties | ForEach-Object { $attrs[$_.Name] = $_.Value }
}
$attrs["pkce.code.challenge.method"] = "S256"
$attrs["post.logout.redirect.uris"] = "http://localhost:4200##http://localhost:4200/*##+"

$payload = @{
    id = $client.id
    clientId = $client.clientId
    name = $client.name
    enabled = $true
    protocol = "openid-connect"
    publicClient = $true
    directAccessGrantsEnabled = $true
    standardFlowEnabled = $true
    implicitFlowEnabled = $false
    serviceAccountsEnabled = $false
    redirectUris = @("http://localhost:4200", "http://localhost:4200/*")
    webOrigins = @("http://localhost:4200", "+")
    attributes = $attrs
}
$json = $payload | ConvertTo-Json -Depth 10
Invoke-RestMethod -Method Put -Uri "$base/admin/realms/$realm/clients/$($client.id)" -Headers $headers -Body $json -ContentType "application/json" | Out-Null
Write-Host "Updated ecom-client-ang redirect URIs"
