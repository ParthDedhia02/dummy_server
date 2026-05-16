from fastapi import APIRouter, Depends, HTTPException, status, Form, Response
from fastapi.responses import RedirectResponse
from app.services.auth_service import AuthService
from app.services.otp_service import OTPService
from app.services.email_service import EmailService
from app.config import settings
from datetime import timedelta

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/signup")
async def signup(email: str = Form(...), password: str = Form(...)):
    # Check if user already exists
    if AuthService.get_user_by_email(email):
        # If exists but not verified, we can resend OTP
        user = AuthService.get_user_by_email(email)
        if user["is_verified"]:
            return RedirectResponse(url=f"/login?error=User already exists&email={email}", status_code=status.HTTP_303_SEE_OTHER)
    else:
        # Create unverified user
        # Note: In a real app, we'd hash the password here or store it temporarily
        # For this demo, we'll store it in user_storage (already hashed in create_user)
        AuthService.create_user(email, password)

    # Generate and send OTP
    otp = OTPService.generate_otp(email)
    await EmailService.send_otp_email(email, otp)
    
    return RedirectResponse(url=f"/signup?step=otp&email={email}", status_code=status.HTTP_303_SEE_OTHER)

@router.post("/verify-otp")
async def verify_otp(response: Response, email: str = Form(...), otp: str = Form(...)):
    if OTPService.validate_otp(email, otp):
        # Mark user as verified
        AuthService.verify_user(email)
        
        # Log them in automatically
        access_token = AuthService.create_access_token(data={"sub": email})
        
        response = RedirectResponse(url="/welcome", status_code=status.HTTP_303_SEE_OTHER)
        response.set_cookie(
            key="access_token", 
            value=f"Bearer {access_token}", 
            httponly=True,
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        return response
    
    return RedirectResponse(url=f"/signup?step=otp&email={email}&error=Invalid or expired OTP", status_code=status.HTTP_303_SEE_OTHER)

@router.post("/login")
async def login(response: Response, email: str = Form(...), password: str = Form(...)):
    user = AuthService.get_user_by_email(email)
    if not user or not AuthService.verify_password(password, user["hashed_password"]):
        return RedirectResponse(url=f"/login?error=Invalid email or password&email={email}", status_code=status.HTTP_303_SEE_OTHER)
    
    if not user["is_verified"]:
        # Resend OTP
        otp = OTPService.generate_otp(email)
        await EmailService.send_otp_email(email, otp)
        return RedirectResponse(url=f"/signup?step=otp&email={email}&error=Please verify your email", status_code=status.HTTP_303_SEE_OTHER)

    access_token = AuthService.create_access_token(data={"sub": email})
    
    response = RedirectResponse(url="/welcome", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key="access_token", 
        value=f"Bearer {access_token}", 
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )
    return response

@router.get("/logout")
async def logout(response: Response):
    response = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(key="access_token")
    return response
