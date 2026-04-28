# Assume you have these variables available:
# - user_id: The ID of the logged-in user
# - amount: The total amount to be paid (e.g., in Toman)
# - order_id: A unique identifier for this specific order or transaction
# - description: A brief description of the payment

# This is a hypothetical function representing your backend interaction with ZarinPal's API
# to initiate a payment and get a payment URL.
def create_zarinpal_payment_request(user_id: int, amount: int, order_id: str, description: str) -> dict:
    # --- Your backend logic to interact with ZarinPal API ---
    
    # 1. Prepare the data payload for ZarinPal's 'CreatePaymentRequest' API
    #    This is where you send the essential details.
    payment_data = {
        "api_key": "YOUR_ZARINPAL_API_KEY", # Replace with your actual API key
        "amount": amount,                   # The amount (e.g., in Toman)
        "callback_url": "http://yourdomain.com/verify", # Your verification endpoint URL
        "order_id": order_id,               # Your unique order/transaction ID
        "description": description,         # Description of the payment
        "metadata": {                       # Optional: data you want Zarinpal to return
            "user_id": str(user_id),        # Often passed here to help identify the transaction on callback
            # You might also pass a shortened reference to the pending payment record if needed
        }
        # Zarinpal's API might have other parameters like 'mobile', 'email', etc.
    }

    # 2. Make an HTTP POST request to ZarinPal's API endpoint for creating payments
    #    (e.g., 'https://api.zarinpal.com/pg/v4/payment/request.json')
    try:
        # response = requests.post('https://api.zarinpal.com/pg/v4/payment/request.json', json=payment_data)
        # response.raise_for_status() # Raise an exception for bad status codes
        # api_result = response.json()
        
        # --- Mocking the API response for demonstration ---
        api_result = {
            "data": {
                "authority": "0000000000000000000000000000000000000000", # Example authority
                "fee_type": "Merchant",
                "fee": 10000,
                "payable": amount - 10000 # Amount user needs to pay after Zarinpal's fee
            },
            "message": "Success",
            "errors": None
        }
        # --- End Mocking ---

        if api_result and api_result.get("errors") is None:
            # Successful response from ZarinPal
            authority = api_result["data"]["authority"]
            pay_url = f"https://www.zarinpal.com/pg/StartPay/{authority}"
            
            # 3. Save the 'authority' and related transaction details to your DB
            #    This is where you'd update the 'Payment' record created earlier.
            #    payment = db.query(Payment).filter(Payment.id == payment_record_id).first() # Hypothetical DB lookup
            #    payment.authority = authority
            #    payment.status = "pending" # It was already set to pending, but confirming
            #    db.commit()

            return {"success": True, "pay_url": pay_url, "authority": authority}
        else:
            # Handle ZarinPal API errors
            error_message = api_result.get("message", "Unknown ZarinPal API error")
            return {"success": False, "message": error_message}
            
    except Exception as e:
        # Handle network errors or other exceptions during the API call
        return {"success": False, "message": f"Error communicating with ZarinPal: {str(e)}"}

# --- How this function would be called in your backend route ---
# @app.route('/create-payment', methods=['POST'])
# def handle_create_payment():
#     data = request.json
#     user_id = data.get('user_id') # Assume this comes from authenticated session or token
#     amount = data.get('amount')
#     order_id = data.get('order_id') # Or generate a new one
#     description = data.get('description', 'Payment for order')

#     if not all([user_id, amount, order_id]):
#         return jsonify({"success": False, "message": "Missing required fields"}), 400

#     # First, create the 'Payment' record in your DB as 'pending'
#     # payment_record = Payment(user_id=user_id, amount=amount, order_id=order_id, status="pending")
#     # db.add(payment_record)
#     # db.commit()
#     # payment_id = payment_record.id # Get the ID of the newly created record

#     # Now, call the function to get the ZarinPal payment URL
#     result = create_zarinpal_payment_request(user_id, amount, order_id, description)

#     if result["success"]:
#         # You would typically store the authority in your DB *before* returning the pay_url
#         # For example, update the payment_record with the authority
#         # payment_record.authority = result['authority']
#         # db.commit()
#         
#         return jsonify({"success": True, "pay_url": result["pay_url"]})
#     else:
#         return jsonify({"success": False, "message": result["message"]}), 500
