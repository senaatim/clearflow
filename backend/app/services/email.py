import resend
from typing import Optional
from app.config import settings

resend.api_key = settings.resend_api_key


def _send_email(to_email: str, subject: str, html: str, context: str):
    if not settings.resend_api_key:
        print(f"resend_api_key is not set; skipping {context} email.")
        return None
    try:
        resend.api_key = settings.resend_api_key
        return resend.Emails.send({
            "from": settings.email_from,
            "to": [to_email],
            "subject": subject,
            "html": html,
        })
    except Exception as e:
        print(f"Error sending {context} email: {e}")
        return None


def _wrap_html(body: str) -> str:
    return f"""
        <div style="font-family: Arial, sans-serif; line-height: 1.6; color: #111; max-width: 560px; margin: 0 auto; padding: 22px; border: 1px solid #e5e7eb; border-radius: 8px;">
            {body}
            <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 24px 0 12px;" />
            <p style="font-size: 12px; color: #6b7280; margin: 0;">
                ClearFlow Analytics • Automated Notification
            </p>
        </div>
    """


def _cta_button(label: str, url: str) -> str:
    return f"""
        <p style="margin: 22px 0;">
            <a href="{url}"
               style="display: inline-block; padding: 12px 22px; background: #111; color: #fff; text-decoration: none; border-radius: 6px; font-weight: bold;">
                {label}
            </a>
        </p>
    """


# --- Onboarding & Account Status ---

def send_pending_review_email(user_email: str, user_name: str = "there"):
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Hi {user_name},</h2>
        <p>Thanks for registering with ClearFlow. Your account is currently <strong>under review</strong>.</p>
        <p>Please wait while our team verifies your registration. We will email you once a decision has been made.</p>
    """)
    return _send_email(user_email, "Account Under Review", html, "pending review")


def send_account_approved_email(user_email: str, user_name: str = "there"):
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Good news, {user_name}!</h2>
        <p>Your ClearFlow account has been reviewed and <strong>approved</strong>.</p>
        <p>You can now log in and access your dashboard:</p>
        {_cta_button("Log In to Your Account", settings.login_url)}
    """)
    return _send_email(user_email, "Account Approved – You Can Now Log In", html, "account approved")


def send_account_rejected_email(user_email: str, user_name: str = "there", reason: Optional[str] = None):
    reason_block = (
        f"<div style='background: #fef2f2; border-left: 4px solid #dc2626; padding: 12px; margin: 14px 0;'>"
        f"<strong>Reason / Notes:</strong> {reason}</div>"
        if reason
        else ""
    )
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Account Registration Update</h2>
        <p>Hi {user_name},</p>
        <p>Unfortunately, your ClearFlow account registration could not be approved at this time.</p>
        {reason_block}
        <p>If you believe this was in error or need further clarification, please reach out to our support team.</p>
    """)
    return _send_email(user_email, "Update on Your ClearFlow Account Registration", html, "account rejected")


def send_account_deactivated_email(user_email: str, user_name: str = "there", reason: Optional[str] = None):
    reason_block = (
        f"<div style='background: #fef2f2; border-left: 4px solid #dc2626; padding: 12px; margin: 14px 0;'>"
        f"<strong>Reason / Notes:</strong> {reason}</div>"
        if reason
        else ""
    )
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Account Deactivated</h2>
        <p>Hi {user_name},</p>
        <p>Your ClearFlow account has been <strong>deactivated</strong> by an administrator.</p>
        {reason_block}
        <p>If you believe this was done in error or need assistance restoring access, please contact our support team.</p>
    """)
    return _send_email(user_email, "Your ClearFlow Account Has Been Deactivated", html, "account deactivated")


def send_account_reactivated_email(user_email: str, user_name: str = "there"):
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Account Reactivated</h2>
        <p>Hi {user_name},</p>
        <p>Your ClearFlow account has been <strong>reactivated</strong>. You can now sign in to your dashboard.</p>
        {_cta_button("Log In to Your Account", settings.login_url)}
    """)
    return _send_email(user_email, "Your ClearFlow Account Has Been Reactivated", html, "account reactivated")


# --- Subscriptions ---

def send_subscription_activated_email(
    user_email: str,
    user_name: str = "there",
    plan_name: str = "Pro",
    amount: str = "",
    next_billing_date: str = "",
):
    amount_row = f"<p style='margin: 4px 0;'><strong>Amount Paid:</strong> {amount}</p>" if amount else ""
    date_row = f"<p style='margin: 4px 0;'><strong>Next Renewal Date:</strong> {next_billing_date}</p>" if next_billing_date else ""

    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Subscription Activated</h2>
        <p>Hi {user_name},</p>
        <p>Your <strong>{plan_name}</strong> subscription is now active.</p>
        <div style="background: #f9fafb; padding: 14px; border-radius: 6px; margin: 16px 0;">
            <p style="margin: 4px 0;"><strong>Plan:</strong> {plan_name}</p>
            {amount_row}
            {date_row}
        </div>
        {_cta_button("Open Dashboard", settings.login_url)}
    """)
    return _send_email(user_email, f"ClearFlow {plan_name} Subscription Active", html, "subscription activated")


def send_subscription_due_reminder_email(
    user_email: str,
    user_name: str = "there",
    plan_name: str = "Pro",
    due_date: str = "",
    amount: str = "",
):
    amount_row = f"<p style='margin: 4px 0;'><strong>Amount Due:</strong> {amount}</p>" if amount else ""

    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Subscription Renewal Reminder</h2>
        <p>Hi {user_name},</p>
        <p>Your <strong>{plan_name}</strong> subscription is due soon.</p>
        <div style="background: #f9fafb; padding: 14px; border-radius: 6px; margin: 16px 0;">
            <p style="margin: 4px 0;"><strong>Plan:</strong> {plan_name}</p>
            <p style="margin: 4px 0;"><strong>Due Date:</strong> {due_date}</p>
            {amount_row}
        </div>
        <p>Please make sure your payment method or billing balance is ready so there is no interruption to your access.</p>
        {_cta_button("Manage Subscription", settings.login_url)}
    """)
    return _send_email(user_email, f"Reminder: Your ClearFlow {plan_name} Subscription is Due Soon", html, "subscription due reminder")


def send_subscription_renewed_email(
    user_email: str,
    user_name: str = "there",
    plan_name: str = "Pro",
    amount: str = "",
    next_billing_date: str = "",
):
    amount_row = f"<p style='margin: 4px 0;'><strong>Amount Paid:</strong> {amount}</p>" if amount else ""
    date_row = f"<p style='margin: 4px 0;'><strong>Next Renewal Date:</strong> {next_billing_date}</p>" if next_billing_date else ""

    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Subscription Renewed</h2>
        <p>Hi {user_name},</p>
        <p>Your <strong>{plan_name}</strong> subscription has been renewed successfully.</p>
        <div style="background: #f9fafb; padding: 14px; border-radius: 6px; margin: 16px 0;">
            <p style="margin: 4px 0;"><strong>Plan:</strong> {plan_name}</p>
            {amount_row}
            {date_row}
        </div>
        {_cta_button("Go to Dashboard", settings.login_url)}
    """)
    return _send_email(user_email, f"ClearFlow {plan_name} Subscription Renewed", html, "subscription renewed")


def send_subscription_cancelled_email(
    user_email: str,
    user_name: str = "there",
    plan_name: str = "Pro",
    access_until: str = "",
):
    access_note = (
        f"You will retain access to your <strong>{plan_name}</strong> features until <strong>{access_until}</strong>."
        if access_until
        else "Your subscription has been cancelled and will not auto-renew."
    )

    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Subscription Cancelled</h2>
        <p>Hi {user_name},</p>
        <p>We have confirmed the cancellation of your <strong>{plan_name}</strong> subscription.</p>
        <p>{access_note}</p>
        <p>You can resubscribe anytime from your dashboard.</p>
        {_cta_button("View Plans", settings.login_url)}
    """)
    return _send_email(user_email, f"ClearFlow {plan_name} Subscription Cancelled", html, "subscription cancelled")


# --- Deposits & Trades ---

def send_deposit_status_email(
    user_email: str,
    user_name: str = "there",
    status_label: str = "approved",
    amount: str = "",
    notes: Optional[str] = None,
):
    approved = status_label.lower() == "approved"
    headline = "Deposit Approved" if approved else "Deposit Request Declined"
    summary = (
        f"Your deposit of <strong>{amount}</strong> has been approved and credited to your account."
        if approved
        else f"Your deposit request of <strong>{amount}</strong> was not approved."
    )
    notes_html = f"<p><strong>Notes:</strong> {notes}</p>" if notes else ""

    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">{headline}</h2>
        <p>Hi {user_name},</p>
        <p>{summary}</p>
        {notes_html}
        {_cta_button("View Wallet & Portfolio", settings.login_url)}
    """)
    return _send_email(user_email, f"ClearFlow {headline}", html, f"deposit {status_label}")


def send_trade_executed_email(
    user_email: str,
    user_name: str = "there",
    action: str = "buy",
    symbol: str = "",
    quantity: float = 0,
    executed_price: float = 0,
    fees: float = 0,
    notes: Optional[str] = None,
):
    notes_html = f"<p><strong>Broker Notes:</strong> {notes}</p>" if notes else ""
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Trade Executed</h2>
        <p>Hi {user_name},</p>
        <p>Your <strong>{action.upper()}</strong> order for <strong>{symbol}</strong> has been executed.</p>
        <div style="background: #f9fafb; padding: 14px; border-radius: 6px; margin: 16px 0;">
            <p style="margin: 4px 0;"><strong>Action:</strong> {action.upper()}</p>
            <p style="margin: 4px 0;"><strong>Symbol:</strong> {symbol}</p>
            <p style="margin: 4px 0;"><strong>Executed Quantity:</strong> {quantity}</p>
            <p style="margin: 4px 0;"><strong>Execution Price:</strong> {executed_price}</p>
            <p style="margin: 4px 0;"><strong>Fees:</strong> {fees}</p>
        </div>
        {notes_html}
        {_cta_button("View Portfolio", settings.login_url)}
    """)
    return _send_email(user_email, f"Trade Executed: {action.upper()} {symbol}", html, "trade executed")


def send_trade_rejected_email(
    user_email: str,
    user_name: str = "there",
    action: str = "buy",
    symbol: str = "",
    notes: Optional[str] = None,
):
    notes_html = f"<p><strong>Broker Notes:</strong> {notes}</p>" if notes else ""
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Trade Request Rejected</h2>
        <p>Hi {user_name},</p>
        <p>Your <strong>{action.upper()}</strong> trade request for <strong>{symbol}</strong> could not be executed.</p>
        {notes_html}
        {_cta_button("Review Orders", settings.login_url)}
    """)
    return _send_email(user_email, f"Trade Rejected: {action.upper()} {symbol}", html, "trade rejected")


# --- Security (Password Reset & Password Changed) ---

def send_password_reset_email(user_email: str, user_name: str = "there", reset_url: str = ""):
    link = reset_url or settings.login_url
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Reset Your Password</h2>
        <p>Hi {user_name},</p>
        <p>We received a request to reset the password for your ClearFlow account.</p>
        {_cta_button("Reset Password", link)}
        <p style="font-size: 13px; color: #6b7280;">If you did not request a password reset, you can safely ignore this email.</p>
    """)
    return _send_email(user_email, "Reset Your ClearFlow Password", html, "password reset")


def send_password_changed_email(user_email: str, user_name: str = "there"):
    html = _wrap_html(f"""
        <h2 style="margin-top: 0;">Password Changed</h2>
        <p>Hi {user_name},</p>
        <p>The password for your ClearFlow account was recently changed.</p>
        <p style="font-size: 13px; color: #6b7280;">If you did not make this change, please contact support immediately and secure your account.</p>
    """)
    return _send_email(user_email, "Your ClearFlow Password Was Changed", html, "password changed")