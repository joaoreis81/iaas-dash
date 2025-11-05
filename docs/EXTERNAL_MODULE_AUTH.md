# External Module Authentication Guide

**Purpose**: Complete guide for external modules to share authentication with the main dashboard

**Deployment Model**: Same-domain paths (e.g., `dash.intesys.io/`, `dash.intesys.io/email-logs`, `dash.intesys.io/domains`)

---

## Architecture Overview

External modules are deployed as **path-based routes on the same domain** as the main dashboard. This allows automatic cookie sharing and simple session-based authentication.

```
Main Dashboard:     https://dash.intesys.io/
Email Logs Module:  https://dash.intesys.io/email-logs
Domains Module:     https://dash.intesys.io/domains
VM Manager Module:  https://dash.intesys.io/vms
```

**Key Benefit**: All modules share cookies automatically because they're on the same domain.

---

## How Authentication Works

### 1. User Login Flow

```
User → Main Dashboard (dash.intesys.io)
  ↓ Login with email/password
  ↓ Dashboard authenticates with Keycloak
  ↓ Dashboard creates session in database
  ↓ Browser receives session cookie
  ✅ User is authenticated
```

### 2. External Module Access Flow

```
User → External Module (dash.intesys.io/email-logs)
  ↓ Browser automatically sends session cookie (same domain)
  ↓ Module reads session from cookie
  ↓ Module calls Dashboard API to validate session
  ↓ Dashboard returns user info (user_id, email, organization_id, is_admin)
  ✅ User is authenticated in module
```

### 3. Session Validation Flow

```
External Module → Dashboard Internal API
  GET http://intesys-dash-service.intesys-apps.svc.cluster.local/api/v1/authz/user-context
  Cookie: session=abc123...

Dashboard → Checks session in database
         → Validates session is not expired
         → Returns user context

Response:
{
  "user_id": "uuid",
  "email": "user@example.com",
  "organization_id": "uuid",
  "is_admin": true
}
```

---

## Why No Keycloak Cookies (And Why That's Fine)

### The Question

"Why don't I see `KEYCLOAK_SESSION` or `KEYCLOAK_IDENTITY` cookies on `sso.intesys.io`?"

### The Answer

**You won't have Keycloak cookies because your browser never visits `sso.intesys.io` during login.**

#### How Dashboard Login Works (Direct Password Grant)

```
1. User enters email/password on custom login page (dash.intesys.io/auth/login-page)
2. Browser sends credentials to dashboard backend (dash.intesys.io/auth/login-direct)
3. Dashboard backend calls Keycloak API (server-to-server, not in browser)
4. Keycloak validates credentials and returns tokens
5. Dashboard stores tokens in its own session database
6. Dashboard sets session cookie on dash.intesys.io
7. User is logged in ✅

Browser visited: dash.intesys.io only
Browser NEVER visited: sso.intesys.io
Result: No Keycloak cookies (and you don't need them!)
```

### Why This Is Fine for Same-Domain Setup

**External modules don't need Keycloak cookies.** They only need the dashboard's `session` cookie, which is automatically shared across all paths on `dash.intesys.io`.

**What you have**:
- ✅ `session` cookie on `dash.intesys.io` (shared with all modules)
- ✅ Session stored in dashboard database
- ✅ Valid Keycloak tokens stored in dashboard database
- ✅ Simple session validation API

**What you don't have** (and don't need):
- ❌ `KEYCLOAK_SESSION` cookie on `sso.intesys.io`
- ❌ `KEYCLOAK_IDENTITY` cookie on `sso.intesys.io`

**Why it works**:
- All modules on same domain can read `session` cookie
- Dashboard manages all Keycloak tokens internally
- Modules never interact with Keycloak directly
- Single source of truth for authentication state

---

## Implementation Guide

### Prerequisites

- External module runs in same Kubernetes cluster as dashboard
- Module is deployed on same domain (path-based routing)
- Module can make HTTP requests to internal Kubernetes services

---

### Step 1: Environment Configuration

Create `.env` file in your external module:

```bash
# Dashboard Internal Service URL (Kubernetes DNS)
DASHBOARD_SERVICE_URL=http://intesys-dash-service.intesys-apps.svc.cluster.local

# Session Cookie Name (must match dashboard)
SESSION_COOKIE_NAME=session

# Module Configuration (optional, for permission checks)
MODULE_KEY=email_logs_module
```

---

### Step 2: Session Validation Function

#### Python (FastAPI) Example

Create `app/core/auth.py`:

```python
"""Authentication module for external module"""
import httpx
from fastapi import Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from typing import Optional, Dict, Any

DASHBOARD_SERVICE_URL = "http://intesys-dash-service.intesys-apps.svc.cluster.local"

async def get_current_user(request: Request) -> Optional[Dict[str, Any]]:
    """
    Get current user from dashboard session

    Returns:
        User context dict or None if not authenticated
        {
            "user_id": "uuid",
            "email": "user@example.com",
            "organization_id": "uuid",
            "is_admin": bool
        }
    """
    session = request.cookies.get("session")

    if not session:
        return None

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{DASHBOARD_SERVICE_URL}/api/v1/authz/user-context",
                cookies={"session": session},
                timeout=5.0
            )

            if response.status_code == 200:
                return response.json()
            return None
    except Exception as e:
        print(f"Session validation error: {e}")
        return None


async def require_auth(request: Request) -> Dict[str, Any]:
    """
    Dependency: Require authentication
    Redirects to dashboard login if not authenticated

    Usage:
        @app.get("/protected")
        async def protected(user: dict = Depends(require_auth)):
            # user is guaranteed to exist here
            return {"message": f"Hello {user['email']}"}
    """
    user = await get_current_user(request)

    if not user:
        # Redirect to dashboard login
        return RedirectResponse(
            url="https://dash.intesys.io/auth/login",
            status_code=302
        )

    return user


async def require_admin(request: Request) -> Dict[str, Any]:
    """
    Dependency: Require admin privileges

    Usage:
        @app.get("/admin")
        async def admin_page(user: dict = Depends(require_admin)):
            # user is admin
            return {"message": "Admin panel"}
    """
    user = await require_auth(request)

    # If require_auth returned a redirect, pass it through
    if isinstance(user, RedirectResponse):
        return user

    if not user.get("is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required")

    return user
```

#### Node.js (Express) Example

Create `middleware/auth.js`:

```javascript
/**
 * Authentication middleware for external module
 */
const axios = require('axios');

const DASHBOARD_SERVICE_URL = process.env.DASHBOARD_SERVICE_URL ||
    "http://intesys-dash-service.intesys-apps.svc.cluster.local";

/**
 * Get current user from dashboard session
 */
async function getCurrentUser(req) {
    const sessionId = req.cookies.session;

    if (!sessionId) {
        return null;
    }

    try {
        const response = await axios.get(
            `${DASHBOARD_SERVICE_URL}/api/v1/authz/user-context`,
            {
                headers: {
                    Cookie: `session=${sessionId}`
                },
                timeout: 5000
            }
        );

        if (response.status === 200) {
            return response.data;
        }
        return null;
    } catch (error) {
        console.error('Session validation error:', error.message);
        return null;
    }
}

/**
 * Middleware: Require authentication
 */
async function requireAuth(req, res, next) {
    const user = await getCurrentUser(req);

    if (!user) {
        return res.redirect('https://dash.intesys.io/auth/login');
    }

    req.user = user;
    next();
}

/**
 * Middleware: Require admin privileges
 */
async function requireAdmin(req, res, next) {
    await requireAuth(req, res, () => {});

    if (!req.user.is_admin) {
        return res.status(403).json({ error: 'Admin access required' });
    }

    next();
}

module.exports = {
    getCurrentUser,
    requireAuth,
    requireAdmin
};
```

---

### Step 3: Protect Routes

#### Python (FastAPI)

```python
from fastapi import FastAPI, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from app.core.auth import require_auth, require_admin

app = FastAPI()
templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse)
async def home(
    request: Request,
    user: dict = Depends(require_auth)
):
    """Home page - authentication required"""
    return templates.TemplateResponse("home.html", {
        "request": request,
        "user": user
    })

@app.get("/admin", response_class=HTMLResponse)
async def admin_panel(
    request: Request,
    user: dict = Depends(require_admin)
):
    """Admin panel - admin privileges required"""
    return templates.TemplateResponse("admin.html", {
        "request": request,
        "user": user
    })

@app.get("/api/data")
async def get_data(user: dict = Depends(require_auth)):
    """API endpoint - authentication required"""
    return {
        "data": "sensitive data",
        "user_email": user["email"],
        "organization_id": user["organization_id"]
    }
```

#### Node.js (Express)

```javascript
const express = require('express');
const { requireAuth, requireAdmin } = require('./middleware/auth');

const app = express();

app.get('/', requireAuth, (req, res) => {
    // req.user is populated by middleware
    res.render('home', { user: req.user });
});

app.get('/admin', requireAdmin, (req, res) => {
    // Only admins can access
    res.render('admin', { user: req.user });
});

app.get('/api/data', requireAuth, (req, res) => {
    res.json({
        data: 'sensitive data',
        user_email: req.user.email,
        organization_id: req.user.organization_id
    });
});

app.listen(8001, () => {
    console.log('External module running on port 8001');
});
```

---

### Step 4: Optional Permission Checking

If your module has granular permissions configured in the dashboard:

#### Python

```python
async def check_permission(
    request: Request,
    permission_key: str
) -> bool:
    """
    Check if user has specific permission for this module

    Args:
        request: FastAPI request
        permission_key: Permission to check (e.g., "view", "create", "admin")

    Returns:
        True if user has permission, False otherwise
    """
    session = request.cookies.get("session")

    if not session:
        return False

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{DASHBOARD_SERVICE_URL}/api/v1/authz/check",
                cookies={"session": session},
                json={
                    "module_key": "email_logs_module",  # Your module key
                    "permission_key": permission_key
                },
                timeout=5.0
            )

            if response.status_code == 200:
                return response.json().get("has_permission", False)
            return False
    except Exception as e:
        print(f"Permission check error: {e}")
        return False

# Usage in route
@app.get("/sensitive-data")
async def sensitive_data(
    request: Request,
    user: dict = Depends(require_auth)
):
    # Check specific permission
    has_access = await check_permission(request, "view_sensitive")

    if not has_access:
        raise HTTPException(status_code=403, detail="Access denied")

    return {"data": "sensitive information"}
```

---

### Step 5: Ingress Configuration

Add your module routes to the ingress:

```yaml
# k8s/ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: intesys-apps-ingress
  namespace: intesys-apps
spec:
  ingressClassName: nginx
  tls:
  - hosts:
    - dash.intesys.io
    secretName: intesys-dash-tls
  rules:
  - host: dash.intesys.io
    http:
      paths:
      # Main dashboard routes
      - path: /
        pathType: Exact
        backend:
          service:
            name: intesys-dash-service
            port:
              number: 80

      # ... other dashboard routes ...

      # External module routes
      - path: /email-logs
        pathType: Prefix
        backend:
          service:
            name: email-logs-service
            port:
              number: 80

      - path: /domains
        pathType: Prefix
        backend:
          service:
            name: domains-service
            port:
              number: 80
```

**Important**: All modules must be on the same host (`dash.intesys.io`) for cookie sharing.

---

## Testing

### 1. Test Session Validation

```bash
# 1. Login to dashboard and capture session cookie
curl -c cookies.txt -X POST https://dash.intesys.io/auth/login-direct \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password"}'

# 2. Test your module with the session cookie
curl -b cookies.txt https://dash.intesys.io/email-logs

# Should return your module's page (authenticated)
```

### 2. Test Internal API Call

```bash
# From inside Kubernetes cluster
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
  curl http://intesys-dash-service.intesys-apps.svc.cluster.local/api/v1/authz/user-context \
  -H "Cookie: session=YOUR_SESSION_ID"

# Should return:
# {
#   "user_id": "...",
#   "email": "...",
#   "organization_id": "...",
#   "is_admin": true/false
# }
```

### 3. Test Cookie Sharing

```bash
# Check cookies in browser DevTools
# Application → Cookies → https://dash.intesys.io

# You should see:
# - session (HttpOnly, Secure, SameSite=Lax, Path=/)

# Navigate to your module URL (dash.intesys.io/email-logs)
# Same session cookie should be automatically sent
```

---

## Troubleshooting

### Problem: Session validation returns 401

**Possible causes**:
- Session cookie not being sent
- Session expired in dashboard database
- Incorrect DASHBOARD_SERVICE_URL

**Solutions**:
```python
# Debug: Print session
session = request.cookies.get("session")
print(f"Session ID: {session}")

# Test dashboard API directly
curl http://intesys-dash-service.intesys-apps.svc.cluster.local/health

# Check dashboard logs
kubectl logs -n intesys-apps deployment/intesys-dash -f
```

### Problem: Redirect loop (keeps redirecting to login)

**Possible causes**:
- Dashboard login not working
- Session cookie not being set
- Cookie domain mismatch

**Solutions**:
```python
# Check if cookie is actually set after login
# Browser DevTools → Application → Cookies

# Verify cookie settings in dashboard
# Cookie should have:
# - Domain: dash.intesys.io
# - Path: /
# - SameSite: Lax
# - Secure: true (in production)
```

### Problem: CORS errors

**Solution**: You shouldn't have CORS issues with same-domain setup. If you do:
```yaml
# All modules must be on same domain
# ✅ https://dash.intesys.io/
# ✅ https://dash.intesys.io/email-logs
# ❌ https://email-logs.intesys.io/ (different domain = CORS issues)
```

### Problem: Module can't reach dashboard API

**Possible causes**:
- Wrong Kubernetes service DNS
- Network policy blocking traffic
- Service not running

**Solutions**:
```bash
# Test from module pod
kubectl exec -it deployment/email-logs-service -n intesys-apps -- \
  curl http://intesys-dash-service.intesys-apps.svc.cluster.local/health

# Check if service exists
kubectl get svc -n intesys-apps intesys-dash-service

# Check network policies
kubectl get networkpolicies -n intesys-apps
```

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                      User Browser                                │
│  Domain: dash.intesys.io                                        │
│  Cookie: session=abc123... (shared across all paths)        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTPS
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    Kubernetes Ingress                            │
│  Host: dash.intesys.io                                          │
└─────────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         │                    │                    │
         ↓                    ↓                    ↓
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│  Dashboard   │    │ Email Logs   │    │   Domains    │
│   Service    │    │   Service    │    │   Service    │
│              │    │              │    │              │
│ Port 80      │    │ Port 80      │    │ Port 80      │
│ Path: /      │    │ Path: /email-│    │ Path: /      │
│              │    │       logs   │    │     domains  │
└──────────────┘    └──────────────┘    └──────────────┘
       │                    │                    │
       │                    └────────┬───────────┘
       │                             │
       │        Internal API Call    │
       │    ←────────────────────────┘
       │    GET /api/v1/authz/user-context
       │    Cookie: session=abc123...
       │
       ↓
┌──────────────┐         ┌──────────────┐
│  PostgreSQL  │         │  Keycloak    │
│  (Sessions)  │         │  (Tokens)    │
└──────────────┘         └──────────────┘
```

---

## Summary Checklist

**What you need**:
- ✅ Same domain deployment (path-based routing)
- ✅ Session validation function (10 lines of code)
- ✅ Environment variable for dashboard service URL
- ✅ Cookie parser in your module
- ✅ Ingress configuration for your module path

**What you DON'T need**:
- ❌ Separate Keycloak client
- ❌ OAuth configuration
- ❌ Token management
- ❌ Keycloak cookies (KEYCLOAK_SESSION, KEYCLOAK_IDENTITY)
- ❌ User database in your module

**How authentication works**:
1. Dashboard handles all Keycloak interaction
2. Dashboard sets `session` cookie on `dash.intesys.io`
3. All modules on `dash.intesys.io/*` receive this cookie automatically
4. Modules validate session by calling dashboard API
5. Dashboard returns user context
6. Done! ✨

---

**Last Updated**: 2025-10-30
