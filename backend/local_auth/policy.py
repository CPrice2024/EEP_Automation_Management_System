"""Deny-by-default policy for the isolated authentication prototype.

Callers must obtain the role from a verified server-side session. This module
does not authenticate users and is not wired into operational endpoints.
"""
from typing import Literal

Role = Literal['ADMIN', 'IT_SUPPORT']

# Operational actions remain unavailable until EEP approves scope and review
# policy and the relevant endpoints enforce those rules with verified actors.
_ALLOWED = {
    'accounts.read': frozenset({'ADMIN'}),
    'audit.read': frozenset({'ADMIN'}),
}


def allowed(role: str, action: str) -> bool:
    """Unknown roles and actions, including engineering approval, are denied."""
    return role in _ALLOWED.get(action, frozenset())
