import { Component, OnInit } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-order-details',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './order-details.component.html'
})
export class OrderDetailsComponent implements OnInit {
  orderId: string;
  orderDetails: any;

  constructor(private route: ActivatedRoute, private http: HttpClient) {
    this.orderId = this.route.snapshot.params['id'];
  }

  ngOnInit(): void {
    this.http.get('http://localhost:8088/api/orders/' + this.orderId).subscribe({
      next: order => this.orderDetails = order,
      error: err => console.log(err)
    });
  }

  getTotal(orderDetails: any): number {
    let total = 0;
    for (const pi of orderDetails.productItems) {
      total = total + (pi.price * pi.quantity);
    }
    return total;
  }
}
