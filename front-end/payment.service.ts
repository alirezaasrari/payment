// payment.service.ts
import { Injectable } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';

// Define interfaces for better type safety
interface PaymentCreateResponse {
  pay_url: string;
}

interface WalletStatusResponse {
  status: string;
  message?: string;
  ref_id?: string;
  new_wallet_balance?: number;
}

@Injectable({
  providedIn: 'root'
})
export class PaymentService {
  // IMPORTANT: Match this URL to your running FastAPI backend
  private backendUrl = 'http://localhost:8000'; 

  constructor(private http: HttpClient) { }

  /**
   * Initiates a payment request to the backend.
   * @param userId The ID of the user making the payment.
   * @param amount The amount to be recharged (in smallest currency unit, e.g., Rials).
   * @returns An Observable containing the payment URL.
   */
  createPayment(userId: number, amount: number): Observable<string> {
    const body = {
      user_id: userId,
      amount: amount
    };
    
    // Set headers if your backend requires them (e.g., for authentication)
    // const headers = new HttpHeaders({ 'Content-Type': 'application/json' });

    return this.http.post<PaymentCreateResponse>(
      `${this.backendUrl}/create-payment`, 
      body
      // { headers: headers } // Uncomment if headers are needed
    ).pipe(
      map(response => response.pay_url) // Extract only the pay_url
    );
  }

  /**
   * Fetches the current wallet balance for a user.
   * @param userId The ID of the user.
   * @returns An Observable with the wallet balance.
   */
  getUserWalletBalance(userId: number): Observable<{ wallet_balance: number }> {
    return this.http.get<{ wallet_balance: number }>(
      `${this.backendUrl}/users/${userId}/balance`
    );
  }
}
