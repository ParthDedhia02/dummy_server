import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import settings

class EmailService:
    @staticmethod
    async def send_otp_email(email: str, otp: str):
        """Send an OTP verification email using SMTP."""
        message = MIMEMultipart()
        message["From"] = settings.SMTP_FROM
        message["To"] = email
        message["Subject"] = f"Your Verification Code: {otp}"

        body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 10px;">
                    <h2 style="color: #4A90E2; text-align: center;">Verify Your Account</h2>
                    <p>Hello,</p>
                    <p>Thank you for signing up! Please use the following one-time password (OTP) to complete your registration:</p>
                    <div style="text-align: center; margin: 30px 0;">
                        <span style="font-size: 32px; font-weight: bold; letter-spacing: 5px; color: #4A90E2; background: #f0f7ff; padding: 10px 20px; border-radius: 5px;">{otp}</span>
                    </div>
                    <p>This code will expire in {settings.OTP_EXPIRE_MINUTES} minutes.</p>
                    <p>If you didn't request this, please ignore this email.</p>
                    <hr style="border: 0; border-top: 1px solid #eee; margin: 20px 0;">
                    <p style="font-size: 12px; color: #888; text-align: center;">&copy; {settings.PROJECT_NAME}. All rights reserved.</p>
                </div>
            </body>
        </html>
        """
        message.attach(MIMEText(body, "html"))

        try:
            await aiosmtplib.send(
                message,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER,
                password=settings.SMTP_PASSWORD,
                use_tls=settings.SMTP_PORT == 465,
                start_tls=settings.SMTP_PORT == 587,
            )
            print(f"Email sent successfully to {email}")
        except Exception as e:
            print(f"Failed to send email to {email}: {e}")
            # Fallback: Just log it for development
            print(f"FALLBACK: Verification code for {email} is {otp}")
