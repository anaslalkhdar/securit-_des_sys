import { Routes } from '@angular/router';
import { authGuard } from './auth.guard';
import { ProductsComponent } from './ui/products/products.component';
import { CustomersComponent } from './ui/customers/customers.component';
import { OrdersComponent } from './ui/orders/orders.component';
import { OrderDetailsComponent } from './ui/order-details/order-details.component';

export const routes: Routes = [
  { path: '', redirectTo: 'products', pathMatch: 'full' },
  { path: 'products', component: ProductsComponent, canActivate: [authGuard], data: { roles: ['ADMIN'] } },
  { path: 'customers', component: CustomersComponent, canActivate: [authGuard], data: { roles: ['USER'] } },
  { path: 'orders', component: OrdersComponent, canActivate: [authGuard], data: { roles: ['USER'] } },
  { path: 'order-details/:id', component: OrderDetailsComponent, canActivate: [authGuard], data: { roles: ['USER'] } }
];
