import { Component, OnInit } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router } from '@angular/router';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-orders',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './orders.component.html'
})
export class OrdersComponent implements OnInit {
  orders: any[] = [];

  constructor(private http: HttpClient, private router: Router) {}

  ngOnInit(): void {
    this.http.get<any[]>('http://localhost:8088/api/orders').subscribe({
      next: orders => this.orders = orders,
      error: err => console.log(err)
    });
  }

  getOrderDetails(order: any): void {
    this.router.navigateByUrl('/order-details/' + order.id);
  }
}
