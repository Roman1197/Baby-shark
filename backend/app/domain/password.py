"""Password policy: the one place the server decides whether a password is strong enough.

The app mirrors these rules (PasswordPolicy.kt) to show a live checklist. The server always decides.
"""

from __future__ import annotations

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128

# Passwords that pass the length and mix rules but appear in every breach list.
COMMON_PASSWORDS = frozenset({
    "password", "password1", "password123", "passw0rd", "qwerty123", "letmein123", "iloveyou1",
    "welcome123", "admin12345", "abc123456", "12345678910", "1234567890", "11111111111", "baby12345",
    "babyshark1", "123123123a", "qwertyuiop1", "monkey12345",
})


def password_problems(password: str, email: str) -> list[str]:
    """Return the rule codes the password breaks; an empty list means it is acceptable."""
    problems: list[str] = []
    if len(password) < PASSWORD_MIN_LENGTH:
        problems.append("too_short")
    if not (any(c.isalpha() for c in password) and any(c.isdigit() for c in password)):
        problems.append("needs_letter_and_digit")
    lowered = password.lower()
    if lowered in COMMON_PASSWORDS:
        problems.append("too_common")
    local_part = email.split("@", 1)[0].lower()
    if len(local_part) >= 4 and local_part in lowered:
        problems.append("contains_email")
    return problems
