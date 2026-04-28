
// wallet.component.ts
import { Component, OnInit } from '@angular/core';
import { PaymentService } from './payment.service'; // Adjust path as needed
import { Router } from '@angular/router'; // Import Router

@Component({
  selector: 'app-wallet',
  templateUrl: './wallet.component.html',
  styleUrls: ['./wallet.component.css'] // Adjust path as needed
})
export class WalletComponent implements OnInit {
  // Example: Use a hardcoded user ID for simplicity. In a real app, this would come from auth state.
  userId = 1; 
  amountToRecharge: number = 10000; // Default amount (e.g., 10,000 Rials)
  currentBalance: number = 0;
  isLoading: boolean = false;
  errorMessage: string | null = null;

  constructor(
    private paymentService: PaymentService,
    private router: Router // Inject Router
  ) { }

  ngOnInit(): void {
    this.loadWalletBalance();
  }

  loadWalletBalance(): void {
    this.isLoading = true;
    this.paymentService.getUserWalletBalance(this.userId).subscribe({
      next: (data) => {
        this.currentBalance = data.wallet_balance;
        this.isLoading = false;
        this.errorMessage = null;
      },
      error: (err) => {
        console.error('Error fetching wallet balance:', err);
        this.errorMessage = 'Could not load wallet balance. Please try again later.';
        this.isLoading = false;
      }
    });
  }

  requestPayment(): void {
    if (this.amountToRecharge <= 0) {
      this.errorMessage = 'Please enter a valid amount.';
      return;
    }

    this.isLoading = true;
    this.errorMessage = null;

    this.paymentService.createPayment(this.userId, this.amountToRecharge).subscribe({
      next: (payUrl) => {
        // Redirect the user to the payment gateway
        window.location.href = payUrl; 
        // Note: The user will navigate away. When they return via callback, 
        // the application will likely reload or navigate to a status page.
      },
      error: (err) => {
        console.error('Error creating payment:', err);
        // Extract error message from backend if available
        let detailedError = 'An error occurred during payment initiation.';
        if (err.error && err.error.detail) {
            detailedError = err.error.detail;
        } else if (err.message) {
            detailedError = err.message;
        }
        this.errorMessage = detailedError;
        this.isLoading = false;
      }
    });
  }

  // Optional: You might want a separate component or route to display payment status
  // after the redirect from ZarinPal. The backend handles verification, 
  // but the frontend needs to show the user the result.
  // This method could be called when navigating to a status page.
  checkPaymentStatus(transactionId: string | null): void {
      // Logic here would involve fetching status from backend or parsing URL params
      // For simplicity, we rely on the redirect from backend to a status page
  }
}
