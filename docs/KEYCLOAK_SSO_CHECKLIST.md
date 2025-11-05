# Keycloak SSO Configuration Checklist

## Problem
Silent SSO not working - user must login again even when already authenticated in Main Dashboard.

## Root Cause Analysis

The issue is likely one of these:

1. **Consent Required** - The `maillog` client requires user consent, blocking silent auth
2. **Different Client Scopes** - Maillog client requests scopes not granted to main dashboard client
3. **Client Configuration Mismatch** - Settings preventing cross-client SSO

## Fix in Keycloak Admin Console

### Step 1: Login to Keycloak Admin
```
https://sso.intesys.io/admin
Realm: systems
```

### Step 2: Check Main Dashboard Client Settings

1. Go to **Clients** → Find the Main Dashboard client (likely `site` or `intesys-dash`)
2. Note the following settings:
   - **Consent Required**: Should be OFF
   - **Client Scopes**: Note which scopes are enabled

### Step 3: Configure `maillog` Client for SSO

1. Go to **Clients** → **maillog**

2. **Settings Tab**:
   - ✅ **Consent Required**: Set to **OFF** (critical for silent SSO)
   - ✅ **Standard Flow Enabled**: ON
   - ✅ **Direct Access Grants Enabled**: ON (optional)
   - ✅ **Valid Redirect URIs**:
     - `https://dash.intesys.io/maillog-dash/*`
     - `https://dash.intesys.io/maillog-dash/callback`
   - ✅ **Valid Post Logout Redirect URIs**: `https://dash.intesys.io/maillog-dash/*`
   - ✅ **Web Origins**: `https://dash.intesys.io`

3. **Client Scopes Tab**:
   - Ensure `maillog` has the **same scopes** as Main Dashboard client
   - Default scopes should include:
     - `openid`
     - `email`
     - `profile`
   - Optional scopes can be empty

4. **Advanced Tab**:
   - ✅ **Access Token Lifespan**: Match Main Dashboard (e.g., 30 minutes)
   - ✅ **SSO Session Idle**: Match Main Dashboard (e.g., 30 minutes)
   - ✅ **SSO Session Max**: Match Main Dashboard (e.g., 10 hours)

### Step 4: Check Realm SSO Settings

1. Go to **Realm Settings** → **Sessions** tab
2. Check:
   - **SSO Session Idle**: 30 minutes (default)
   - **SSO Session Max**: 10 hours (default)
   - **Offline Session Idle**: 30 days (default)

### Step 5: Test SSO Flow

After making changes:

1. **Logout completely** from all applications
2. **Clear browser cookies** for `*.intesys.io` and `sso.intesys.io`
3. **Login to Main Dashboard** (`https://dash.intesys.io`)
4. **Access maillog-dash** (`https://dash.intesys.io/maillog-dash`)
5. **Expected**: Automatic silent login ✅

## Debugging

### Check Application Logs

Deploy maillog-dash and watch logs:
```bash
kubectl logs -f -n maillog-apps -l app=maillog-dashboard
```

Look for these log messages when accessing maillog-dash:
```
LOGIN: Attempting silent SSO authentication (prompt=none)
CALLBACK: ❌ OAuth error: <error_type>
CALLBACK: Error description: <description>
```

### Common Error Messages

| Error | Cause | Fix |
|-------|-------|-----|
| `login_required` | No SSO session exists | User isn't logged into Keycloak at all |
| `consent_required` | Client needs user consent | Set "Consent Required" to OFF in client settings |
| `interaction_required` | User action needed | Check for MFA, terms of service, or other requirements |

### Verify SSO Session Exists

After logging into Main Dashboard:

1. Open browser DevTools → Application → Cookies
2. Check for `sso.intesys.io` cookies:
   - `KEYCLOAK_SESSION` - Keycloak SSO session
   - `KEYCLOAK_SESSION_LEGACY` - Legacy session cookie
   - `AUTH_SESSION_ID` - Auth session ID

If these cookies exist, Keycloak has an SSO session.

### Test Silent Auth Manually

You can test if silent auth works by accessing:
```
https://sso.intesys.io/realms/systems/protocol/openid-connect/auth?client_id=maillog&redirect_uri=https://dash.intesys.io/maillog-dash/callback&response_type=code&scope=openid%20email%20profile&prompt=none
```

**Expected Results:**
- **If SSO works**: Immediate redirect to callback with `code` parameter
- **If SSO fails**: Redirect to callback with `error=login_required`

## Most Likely Solution

The most common cause is **Consent Required = ON** for the `maillog` client.

**Quick Fix:**
1. Keycloak Admin → Clients → maillog → Settings
2. Set **Consent Required** to **OFF**
3. Click **Save**
4. Test again

This allows `prompt=none` silent authentication to work without requiring user interaction.

## Alternative: Use Same Client for Both Applications

If you can't get cross-client SSO working:

1. Use the same Keycloak client ID for both Main Dashboard and maillog-dash
2. Update `k8s/configmap.yaml`:
   ```yaml
   KEYCLOAK_CLIENT_ID: "site"  # Use same client as Main Dashboard
   ```
3. Update `k8s/secret.yaml` with the same client secret
4. Add maillog-dash redirect URI to the shared client's Valid Redirect URIs

**Note**: This is less clean architecturally but guarantees SSO works.
