# Sécurité des systèmes distribués — OAuth2, OIDC, Keycloak

Travail pratique : prise en main de Keycloak 19, puis sécurisation d'une architecture micro-services Spring Boot + Angular.

Vidéos de référence :
- Partie 1 : https://www.youtube.com/watch?v=GkdfhMiok3c
- Partie 2 : https://www.youtube.com/watch?v=33B_nQgQaSs
- Partie 2 (suite) : https://www.youtube.com/watch?v=YQRYMKbfJTA

## Architecture

```
Navigateur
   │
   ▼
Angular :4200  ── Authorization Code + PKCE ──►  Keycloak 19 :8080  (realm bdcc-realm)
   │                                              ▲
   │ Bearer JWT                                   │ JWKS / issuer
   ├──────────────► inventory-service :8087 ──────┘
   └──────────────► order-service :8088 ──────────┘
                         │
                         └── OpenFeign + même JWT ──► inventory-service
```

## Prérequis

- Java 17 pour Keycloak 19 (Java 21 n'est pas supporté par Keycloak 19)
- Java 21 pour les micro-services Spring Boot
- Maven 3.9+
- Node.js 18+ et npm
- Keycloak 19.0.3

## Comptes de démonstration

| Compte | Mot de passe | Rôles |
|---|---|---|
| `admin` (console Keycloak) | `admin` | administrateur Keycloak |
| `user1` | `1234` | `USER` et `ADMIN` |
| `user2` | `1234` | `USER` |

Clients :
- `ecom-client` : client confidentiel pour Postman (`password`, `refresh_token`, `client_credentials`)
- `ecom-client-ang` : client public Angular (Authorization Code + PKCE)

Le secret de `ecom-client` se lit dans Keycloak : realm `bdcc-realm` → Clients → `ecom-client` → Credentials.

## Démarrage

1. Télécharger Keycloak 19.0.3 et l'extraire dans `keycloak-19.0.3/` :
   https://github.com/keycloak/keycloak/releases/download/19.0.3/keycloak-19.0.3.zip

2. Démarrer Keycloak avec Java 17 :

```powershell
$env:JAVA_HOME = "C:\Program Files\Microsoft\jdk-17.0.19.10-hotspot"
$env:KEYCLOAK_ADMIN = "admin"
$env:KEYCLOAK_ADMIN_PASSWORD = "admin"
cd keycloak-19.0.3\bin
.\kc.bat start-dev --http-port=8080
```

3. Créer le realm, les clients, les rôles et les utilisateurs :

```powershell
powershell -ExecutionPolicy Bypass -File .\keycloak\setup-realm.ps1
```

4. Démarrer les micro-services (Java 21) :

```powershell
cd inventory-service
mvn spring-boot:run
```

```powershell
cd order-service
mvn spring-boot:run
```

5. Démarrer Angular :

```powershell
cd ecom-app-angular
npm install
npx ng serve --port 4200
```

Ouvrir http://localhost:4200

## Partie 1 — Checklist

| N° | Demande | Réalisation |
|---|---|---|
| 1 | Télécharger Keycloak 19 | `keycloak-19.0.3` |
| 2 | Démarrer Keycloak | `kc.bat start-dev --http-port=8080` |
| 3 | Créer un compte Admin | `admin` / `admin` |
| 4 | Créer une Realm | `bdcc-realm` |
| 5 | Créer un client à sécuriser | `ecom-client` et `ecom-client-ang` |
| 6 | Créer des utilisateurs | `user1`, `user2` |
| 7 | Créer des rôles | `USER`, `ADMIN` |
| 8 | Affecter les rôles | `user1` = USER+ADMIN, `user2` = USER |
| 9.1 | Auth mot de passe | `grant_type=password` |
| 9.2 | Analyser Access Token et Refresh Token | `docs/outputs/02-*.json` |
| 9.3 | Auth Refresh Token | `grant_type=refresh_token` |
| 9.4 | Auth Client ID + Client Secret | `grant_type=client_credentials` |
| 9.5 | Changer les durées des tokens | Access 120s, Refresh/SSO 900s, Revoke Refresh Token |

Les preuves d'exécution sont dans `docs/outputs/`. Les JWT bruts ont été masqués.

### Analyse des JWT

Access Token :
- algorithme `RS256` (signature asymétrique, vérifiable avec la clé publique JWKS)
- contient `preferred_username`, `realm_access.roles`, `exp`, `iss`
- durée initiale : 300 secondes

Refresh Token :
- algorithme `HS256`
- `typ` = `Refresh`
- ne contient pas les rôles
- durée initiale : 1800 secondes
- sert uniquement à obtenir un nouvel Access Token

Après modification :
- Access Token : 120 secondes
- session / refresh : 900 secondes
- un Refresh Token déjà utilisé est rejeté (`Maximum allowed refresh token reuse exceeded`)

## Partie 2 — Sécurisation Spring + Angular

- `inventory-service` et `order-service` sont des Resource Servers OAuth2.
- `JwtAuthConverter` transforme les rôles Keycloak en autorités Spring.
- Sans token : HTTP 401.
- Avec token `user1` : produits, commandes et détail de commande.
- `order-service` appelle `inventory-service` via OpenFeign et propage le JWT avec `FeignInterceptor`.
- Angular redirige vers Keycloak, puis envoie `Authorization: Bearer <access_token>`.
- La route `/products` exige le rôle `ADMIN`.
- Les routes `/orders`, `/order-details/:id` et `/customers` exigent le rôle `USER`.

## Tests Postman

Importer `postman/TP-Keycloak.postman_collection.json`.
Renseigner `client_secret` avec le secret de `ecom-client`.

Endpoint token :

```
POST http://localhost:8080/realms/bdcc-realm/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded
```

Relancer les tests automatisés :

```powershell
python .\scripts\run-postman-equivalent-tests.py
```
