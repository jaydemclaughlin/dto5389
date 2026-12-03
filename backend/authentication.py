
from database import get_connection
from pwdlib import PasswordHash
import secrets
from datetime import datetime, timedelta, timezone

# Configure secure password hashing
password_hasher = PasswordHash.recommended()

# Authentication session configuration
TOKEN_EXPIRY_MINUTES = 60

active_sessions = {}


# Valid user roles
VALID_ROLES = (
    "Inventory Employee",
    "Department Manager",
    "Inventory Receiver"
)


def hash_password(password):
    """Convert a password into a secure hash."""

    return password_hasher.hash(password)


def verify_password(password, password_hash):
    """Verify a password against its stored hash."""

    return password_hasher.verify(
        password, password_hash
    )


def create_user(username, password, role):
    """Create a user in the existing users table."""

    if not username.strip():
        raise ValueError("Username cannot be empty.")

    if len(password) < 8:
        raise ValueError(
            "Password must contain at least 8 characters."
        )

    if role not in VALID_ROLES:
        raise ValueError("Invalid user role.")

    connection = get_connection()

    try:
        existing_user = connection.execute("""
            SELECT user_id
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if existing_user is not None:
            raise ValueError("Username already exists.")

        hashed_password = hash_password(password)

        cursor = connection.execute("""
            INSERT INTO users
            (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (username, hashed_password, role))

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()

def authenticate_user(username, password):
    """Verify a user's login credentials."""

    connection = get_connection()

    try:
        user = connection.execute("""
            SELECT
                user_id,
                username,
                password_hash,
                role
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        if user is None:
            return None

        if not verify_password(
            password, user["password_hash"]
        ):
            return None

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "role": user["role"]
        }

    finally:
        connection.close()

def create_demo_users():
    """Create fictional accounts for prototype testing."""

    demo_users = [
        ("employee", "Employee123!", "Inventory Employee"),
        ("manager", "Manager123!", "Department Manager"),
        ("receiver", "Receiver123!", "Inventory Receiver")
    ]

    for username, password, role in demo_users:

        try:
            user_id = create_user(
                username, password, role
            )

            print(
                f"Created {username} "
                f"(User ID: {user_id})"
            )

        except ValueError as error:

            if str(error) == "Username already exists.":
                print(f"{username} already exists.")
            else:
                raise

def create_access_token(user_id):
    """Generate a secure authentication token."""

    token = secrets.token_urlsafe(32)

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(minutes=TOKEN_EXPIRY_MINUTES)
    )

    active_sessions[token] = {
        "user_id": user_id,
        "expires_at": expires_at
    }

    return token

def login_user(username, password):
    """Authenticate a user and create a session."""

    user = authenticate_user(username, password)

    if user is None:
        raise ValueError("Invalid username or password.")

    token = create_access_token(user["user_id"])

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_EXPIRY_MINUTES * 60,
        "user": user
    }

def get_current_user(token):
    """Validate a token and retrieve the authenticated user."""

    session = active_sessions.get(token)

    if session is None:
        return None

    if datetime.now(timezone.utc) >= session["expires_at"]:

        active_sessions.pop(token, None)

        return None

    connection = get_connection()

    try:
        user = connection.execute("""
            SELECT user_id, username, role
            FROM users
            WHERE user_id = ?
        """, (session["user_id"],)).fetchone()

        if user is None:
            active_sessions.pop(token, None)
            return None

        return dict(user)

    finally:
        connection.close()

def require_role(token, allowed_roles):
    """Ensure that the authenticated user has permission."""

    user = get_current_user(token)

    if user is None:
        raise PermissionError(
            "Invalid or expired authentication token."
        )

    if user["role"] not in allowed_roles:
        raise PermissionError(
            "You do not have permission to perform this action."
        )

    return user

def logout_user(token):
    """Invalidate an authentication session."""

    active_sessions.pop(token, None)

    return {
        "message": "Logged out successfully."
    }

if __name__ == "__main__":

    print("\nCREATE DEMO USERS")
    print("-----------------")

    create_demo_users()

    print("\nTEST 1: CORRECT EMPLOYEE LOGIN")
    print(authenticate_user(
        "employee", "Employee123!"
    ))

    print("\nTEST 2: CORRECT MANAGER LOGIN")
    print(authenticate_user(
        "manager", "Manager123!"
    ))

    print("\nTEST 3: CORRECT RECEIVER LOGIN")
    print(authenticate_user(
        "receiver", "Receiver123!"
    ))

    print("\nTEST 4: INCORRECT PASSWORD")
    print(authenticate_user(
        "employee", "WrongPassword"
    ))

    print("\nTEST 5: NONEXISTENT USER")
    print(authenticate_user(
        "unknown", "Password123!"
    ))

    print("\nTEST 6: LOGIN WITH TOKEN")
    print("------------------------")

    login_result = login_user(
        "employee", "Employee123!"
    )

    employee_token = login_result["access_token"]

    print("Token generated:", bool(employee_token))
    print("User:", login_result["user"])
    print("Expires in:", login_result["expires_in"], "seconds")


    print("\nTEST 7: VALID TOKEN")
    print("-------------------")

    print(get_current_user(employee_token))


    print("\nTEST 8: INVALID TOKEN")
    print("---------------------")

    print(get_current_user("invalid-token"))


    print("\nTEST 9: AUTHORIZED ROLE")
    print("-----------------------")

    print(require_role(
        employee_token,
        ["Inventory Employee"]
    ))


    print("\nTEST 10: UNAUTHORIZED ROLE")
    print("---------------------------")

    try:
        require_role(
            employee_token,
            ["Department Manager"]
        )

    except PermissionError as error:
        print("Access denied:", error)


    print("\nTEST 11: LOGOUT")
    print("----------------")

    print(logout_user(employee_token))

    print(
        "Token after logout:",
        get_current_user(employee_token)
    )


    print("\nTEST 12: EXPIRED TOKEN")
    print("----------------------")

    expired_token = login_user(
        "employee", "Employee123!"
    )["access_token"]

    active_sessions[expired_token]["expires_at"] = (
        datetime.now(timezone.utc)
        - timedelta(seconds=1)
    )

    print(
        "Expired token:",
        get_current_user(expired_token)
    )

