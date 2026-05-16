from fastapi import APIRouter, Request, Depends, Cookie
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from typing import Optional
from app.services.auth_service import AuthService
import os

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(directory=os.path.join("app", "templates"))

def get_current_user_from_cookie(access_token: Optional[str] = Cookie(None)):
    if not access_token or not access_token.startswith("Bearer "):
        return None
    
    token = access_token.split(" ")[1]
    payload = AuthService.decode_token(token)
    if not payload:
        return None
    
    email = payload.get("sub")
    if not email:
        return None
        
    return AuthService.get_user_by_email(email)

@router.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request, step: str = "form", email: Optional[str] = None, error: Optional[str] = None):
    return templates.TemplateResponse(
        request=request,
        name="signup.html", 
        context={"title": "Sign Up", "step": step, "email": email, "error": error}
    )

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, email: Optional[str] = None, error: Optional[str] = None, success: Optional[str] = None):
    return templates.TemplateResponse(
        request=request,
        name="login.html", 
        context={"title": "Log In", "email": email, "error": error, "success": success}
    )

@router.get("/welcome", response_class=HTMLResponse)
async def welcome_page(request: Request, user: dict = Depends(get_current_user_from_cookie)):
    if not user:
        return RedirectResponse(url="/login?error=Please log in to access this page")
    
    return templates.TemplateResponse(
        request=request,
        name="welcome.html", 
        context={"title": "Welcome", "user": user}
    )

@router.get("/")
async def root_redirect():
    return RedirectResponse(url="/login")
