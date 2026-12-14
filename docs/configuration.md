# Configuration

Configure Employee Dialogue for your environment.

## Environment Variables

Create a `.env` file in the project root with the following variables:

```env
# Flask configuration
SECRET_KEY=your-secret-key-here
FLASK_ENV=development

# Microsoft Entra (Azure AD)
AZURE_AD_CLIENT_SECRET=your_client_secret

# SMTP for assessment summary emails
SMTP_HOST=localhost
SMTP_PORT=1587
SMTP_USERNAME=xxx@euro-fusion.org
SMTP_PASSWORD=yyy

# Program manager who approves submitted assessments (recommended)
PROGRAM_MANAGER=program.manager@example.org

# Database (optional)
DATABASE_URL=sqlite:///app.db
```

## Required Configuration

### SECRET_KEY

Used for Flask session encryption and CSRF protection.

**Development:**
```env
SECRET_KEY=dev-secret-key-unsafe-only-for-development
```

**Production:**
```bash
# Generate a secure key
python -c "import secrets; print(secrets.token_hex(32))"
```

Then set it in `.env`:
```env
SECRET_KEY=generated_value_from_above
```

### AZURE_AD_CLIENT_SECRET

The client secret from your Azure AD application registration.

1. Go to [Azure Portal](https://portal.azure.com)
2. Select **App registrations**
3. Choose your registered application
4. Navigate to **Certificates & secrets**
5. Copy the **client secret value**
6. Add to `.env`:
```env
AZURE_AD_CLIENT_SECRET=your_copied_secret
```

!!! warning
    Never commit secrets to version control. Use `.env` and add it to `.gitignore`.

## Optional Configuration

### Assessment Summary Email (SMTP)

When a manager submits a finalized assessment, the application sends a summary email to the employee.

- SMTP host: `SMTP_HOST` (use `localhost`)
- SMTP port: `SMTP_PORT` (use `1587`)
- Auth user: `SMTP_USERNAME`
- Auth password: `SMTP_PASSWORD`
- Transport: plain SMTP with authentication (no SSL/TLS)

### Program Manager (PROGRAM_MANAGER)

Designates the single person who sees and approves all assessments submitted to the program manager.
Accepted identifier formats (detected automatically):

| Format | Example | Notes |
|--------|---------|-------|
| E-mail / UPN (recommended) | `program.manager@example.org` | Matches the sign-in name or the `mail` attribute |
| Entra object ID | `1b2c3d4e-0000-1111-2222-333344445555` | Most stable; survives renames |
| LDAP distinguished name | `CN=Jane Doe,OU=Staff,DC=example,DC=org` | Only for users synced from on-prem AD (`onPremisesDistinguishedName`); changes when the account moves OU |
| Display name | `Jane Doe` | Not recommended: display names are not unique and can change |

When set:

- The program manager can sign in even without a manager in Microsoft Entra.
  All other users still need a manager.
- Only the configured person can approve. A matching display name on an entry is not sufficient.
- Finalized entries record the program manager's display name.

When not set, the app falls back to the top of each manager's reporting chain in Entra.
In that mode, the person at the top of the chain has no manager and therefore **cannot sign in**.

### Database Configuration

By default, SQLite database is stored at `app.db` in the project root.

To use a different location:
```env
DATABASE_URL=sqlite:///path/to/your/app.db
```

### Flask Debug Mode

```env
FLASK_ENV=development    # Enable debug mode
FLASK_ENV=production     # Disable debug mode
```

### Logging

The application uses Python's built-in logging. For production deployments, configure log levels:

```python
# In src/employee_dialogue/__init__.py
import logging
app.logger.setLevel(logging.INFO)
```

## Azure AD Configuration

### App Registration Settings

Required settings in Azure Portal:

| Setting             | Value                                 |
| ------------------- | ------------------------------------- |
| Redirect URI        | `http://127.0.0.1:5000/auth/redirect` |
| Token Configuration | Add groups claim                      |
| API Permissions     | `User.Read`, `Directory.Read.All`     |
| Admin Consent       | Required                              |

### API Permissions

1. Go to **App registrations** → Your app
2. Select **API permissions**
3. Add **Microsoft Graph** permissions:
   - `User.Read` (Delegated)
   - `Directory.Read.All` (Application)

4. Request **Admin consent**

## Deployment Configuration

### Environment-Specific Settings

**Staging:**
```env
FLASK_ENV=staging
SECRET_KEY=staging-secret-key
DEBUG=False
```

**Production:**
```env
FLASK_ENV=production
SECRET_KEY=very-long-cryptographically-secure-key
DEBUG=False
DATABASE_URL=postgresql://user:pass@db-host/dbname
```

### Docker Configuration

Use environment variables when running Docker:

```bash
docker run -e FLASK_ENV=production \
           -e SECRET_KEY=your-key \
           -e AZURE_AD_CLIENT_SECRET=your-secret \
           employee-dialogue
```

Or in `docker-compose.yml`:

```yaml
services:
  web:
    environment:
      - FLASK_ENV=production
      - SECRET_KEY=${SECRET_KEY}
      - AZURE_AD_CLIENT_SECRET=${AZURE_AD_CLIENT_SECRET}
```

## Verifying Configuration

Check that configuration is loaded correctly:

```bash
uv run python -c "from employee_dialogue import app; print(app.config)"
```

## Troubleshooting

### Configuration not loading

1. Verify `.env` file exists in project root
2. Check file permissions (should be readable)
3. Restart Flask application after changing `.env`

### Manager field not prefilling

- Ensure `Directory.Read.All` permission is granted
- Request **admin consent** in Azure Portal
- Check server logs: `app.logger.warning()`

### CSRF token errors

- Ensure `SECRET_KEY` is set
- Clear browser cookies
- Verify session configuration

## Next Steps

- [Getting Started](getting-started.md) - Run the application
- [Azure AD Setup](architecture/authentication.md) - Detailed auth configuration
- [Deployment](deployment.md) - Deploy to production
