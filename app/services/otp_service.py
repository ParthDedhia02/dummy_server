import random
import time
from typing import Dict, Optional
from app.config import settings

# In-memory storage for OTPs: {email: (otp, expiry_timestamp)}
otp_storage: Dict[str, tuple[str, float]] = {}

class OTPService:
    @staticmethod
    def generate_otp(email: str) -> str:
        """Generate a 6-digit OTP and store it with an expiry time."""
        otp = f"{random.randint(100000, 999999)}"
        expiry = time.time() + (settings.OTP_EXPIRE_MINUTES * 60)
        otp_storage[email] = (otp, expiry)
        print(f"DEBUG: OTP for {email} is {otp}") # For testing without real SMTP
        return otp

    @staticmethod
    def validate_otp(email: str, otp: str) -> bool:
        """Validate the provided OTP against the stored one."""
        if email not in otp_storage:
            return False
        
        stored_otp, expiry = otp_storage[email]
        
        # Check expiry
        if time.time() > expiry:
            del otp_storage[email]
            return False
            
        if stored_otp == otp:
            del otp_storage[email]
            return True
            
        return False
