import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { KeycloakAuthService } from './keycloak.service';

export const authGuard: CanActivateFn = async (route) => {
  const keycloak = inject(KeycloakAuthService);
  const router = inject(Router);

  if (!keycloak.authenticated) {
    await keycloak.login();
    return false;
  }

  const requiredRoles = (route.data['roles'] as string[] | undefined) ?? [];
  if (requiredRoles.length === 0) {
    return true;
  }

  const allowed = requiredRoles.every((role) => keycloak.hasRole(role));
  if (!allowed) {
    return router.parseUrl('/');
  }
  return true;
};
